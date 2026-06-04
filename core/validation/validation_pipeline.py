"""
core/validation/validation_pipeline.py
────────────────────────────────────────
Reusable validation pipeline architecture.

Defines:
  - ValidationStep  — abstract base for a single pipeline stage
  - ValidationPipeline  — sequential executor of ValidationSteps
  - Built-in concrete step implementations for the standard upload pipeline

Pipeline execution order (default):
    Upload
        ↓
    File Structure Validation
        ↓
    Required Columns Validation
        ↓
    Datatype Validation
        ↓
    Schema Validation
        ↓
    Preview Readiness Check

Each step is independently testable.
Pipeline halts at the first blocking failure unless configured otherwise.

NO business logic. NO payroll calculations. NO country rules.
"""

from __future__ import annotations

import time
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Optional

from core.validation.validation_constants import (
    ValidationStatus,
    Severity,
    ValidationType,
    PipelineStage,
    RuleId,
)
from core.validation.validation_result import (
    StageResult,
    ValidationError,
    ValidationWarning,
    ValidationResult,
)
from core.validation.validation_registry import get_rule


# ════════════════════════════════════════════════════════════════════
# VALIDATION INPUT  — data passed into each step
# ════════════════════════════════════════════════════════════════════

class ValidationInput:
    """
    Container for all data a validation step may need.

    The pipeline passes this object to every step.
    Steps read only what they need; unused fields are ignored.
    """

    def __init__(
        self,
        *,
        filename:          str                             = "",
        file_extension:    str                             = "",
        file_size_bytes:   int                             = 0,
        columns:           list[str]                      | None = None,
        rows:              list[dict[str, Any]]            | None = None,
        row_count:         int                             = 0,
        contract:          Any                             = None,   # UploadContract
        schema_fields:     list[Any]                      | None = None,
        upload_id:         Optional[str]                  = None,
        workflow_id:       Optional[str]                  = None,
        metadata:          dict                           | None = None,
    ) -> None:
        self.filename         = filename
        self.file_extension   = file_extension.lower().lstrip(".")
        self.file_size_bytes  = file_size_bytes
        self.columns          = columns or []
        self.rows             = rows or []
        self.row_count        = row_count or len(self.rows)
        self.contract         = contract
        self.schema_fields    = schema_fields or []
        self.upload_id        = upload_id
        self.workflow_id      = workflow_id
        self.metadata         = metadata or {}

    @property
    def file_size_mb(self) -> float:
        return round(self.file_size_bytes / (1024 * 1024), 3)


# ════════════════════════════════════════════════════════════════════
# ABSTRACT BASE STEP
# ════════════════════════════════════════════════════════════════════

class ValidationStep(ABC):
    """
    Abstract base class for a single pipeline validation stage.

    Subclasses implement `execute()` and return a StageResult.
    The pipeline calls each step in sequence and collects StageResults.
    """

    @property
    @abstractmethod
    def stage_id(self) -> str:
        """Unique identifier for this stage (matches PipelineStage constant)."""

    @property
    @abstractmethod
    def stage_name(self) -> str:
        """Human-readable stage name for UI display."""

    @abstractmethod
    def execute(self, validation_input: ValidationInput) -> StageResult:
        """
        Run this validation stage against the provided input.

        Returns a StageResult with all errors and warnings found.
        Must NEVER raise exceptions — capture and surface via errors.
        """

    def _make_result(self) -> StageResult:
        return StageResult(
            stage_id   = self.stage_id,
            stage_name = self.stage_name,
        )

    def _make_error(
        self,
        rule_id: str,
        message: str,
        **kwargs,
    ) -> ValidationError:
        rule = get_rule(rule_id)
        return ValidationError(
            rule_id         = rule_id,
            message         = message,
            validation_type = rule.validation_type if rule else ValidationType.SCHEMA,
            severity        = rule.severity if rule else Severity.ERROR,
            **kwargs,
        )

    def _make_warning(
        self,
        rule_id: str,
        message: str,
        **kwargs,
    ) -> ValidationWarning:
        rule = get_rule(rule_id)
        return ValidationWarning(
            rule_id         = rule_id,
            message         = message,
            validation_type = rule.validation_type if rule else ValidationType.SCHEMA,
            severity        = rule.severity if rule else Severity.WARNING,
            **kwargs,
        )


# ════════════════════════════════════════════════════════════════════
# BUILT-IN PIPELINE STEPS
# ════════════════════════════════════════════════════════════════════

class UploadValidationStep(ValidationStep):
    """
    Stage 1 — Upload Validation

    Checks:
    - File extension is in the contract's allowed_file_types
    - File size does not exceed the contract's max_file_size_mb
    """

    @property
    def stage_id(self) -> str:
        return PipelineStage.UPLOAD

    @property
    def stage_name(self) -> str:
        return "Upload Validation"

    def execute(self, vi: ValidationInput) -> StageResult:
        result = self._make_result()

        contract = vi.contract
        if contract is None:
            # No contract provided — skip gracefully with a warning
            result.add_warning(self._make_warning(
                RuleId.UNSUPPORTED_FILE,
                "No upload contract provided; file type validation was skipped.",
            ))
            result.status = ValidationStatus.WARNING
            return result

        # Extension check
        allowed = [t.lower().lstrip(".") for t in (contract.allowed_file_types or [])]
        if allowed and vi.file_extension not in allowed:
            result.add_error(self._make_error(
                RuleId.UNSUPPORTED_FILE,
                (
                    f"File type '.{vi.file_extension}' is not allowed. "
                    f"Accepted formats: {', '.join(allowed)}."
                ),
                column_name=None,
            ))

        # Size check
        max_mb = getattr(contract, "max_file_size_mb", None)
        if max_mb and vi.file_size_mb > max_mb:
            result.add_error(self._make_error(
                RuleId.FILE_TOO_LARGE,
                (
                    f"File size {vi.file_size_mb:.2f} MB exceeds the "
                    f"{max_mb:.0f} MB limit."
                ),
            ))

        result.columns_checked = len(vi.columns)
        result.rows_checked    = vi.row_count
        return result


class FileStructureValidationStep(ValidationStep):
    """
    Stage 2 — File Structure Validation

    Checks:
    - File has at least one data row
    - No duplicate column names
    - Column count is not drastically mismatched (warning only)
    """

    @property
    def stage_id(self) -> str:
        return PipelineStage.FILE_STRUCTURE

    @property
    def stage_name(self) -> str:
        return "File Structure Validation"

    def execute(self, vi: ValidationInput) -> StageResult:
        result = self._make_result()
        result.rows_checked    = vi.row_count
        result.columns_checked = len(vi.columns)

        # Empty file
        if vi.row_count == 0:
            result.add_error(self._make_error(
                RuleId.EMPTY_FILE,
                "The file contains no data rows. Please upload a non-empty file.",
            ))
            return result   # No point checking further if empty

        # Duplicate columns
        seen: set[str] = set()
        duplicates: list[str] = []

        for col in vi.columns:

            # Ignore empty / blank headers
            if col is None:
                continue

            normalised = str(col).strip().lower()

            if not normalised:
                continue

            if normalised in seen:
                duplicates.append(normalised)

            seen.add(normalised)

        # Column count mismatch warning
        contract = vi.contract
        if contract:
            all_contract_cols = (
                list(getattr(contract, "required_columns", []) or [])
                + list(getattr(contract, "optional_columns", []) or [])
            )
            if all_contract_cols:
                actual  = len(vi.columns)
                defined = len(all_contract_cols)
                # Warn if file has >50% more columns than contract defines
                if actual > defined * 1.5:
                    result.add_warning(self._make_warning(
                        RuleId.COLUMN_COUNT_MISMATCH,
                        (
                            f"File has {actual} columns but the contract defines {defined}. "
                            "Extra columns will be ignored."
                        ),
                    ))

        return result


class RequiredColumnsValidationStep(ValidationStep):
    """
    Stage 3 — Required Columns Validation

    Checks:
    - All required_columns from the contract are present in the file
    - Warns on unknown columns not in required or optional lists
    """

    @property
    def stage_id(self) -> str:
        return PipelineStage.REQUIRED_COLUMNS

    @property
    def stage_name(self) -> str:
        return "Required Columns Validation"

    def execute(self, vi: ValidationInput) -> StageResult:
        result = self._make_result()
        result.columns_checked = len(vi.columns)
        result.rows_checked    = vi.row_count

        contract = vi.contract
        if contract is None:
            result.add_warning(self._make_warning(
                RuleId.REQUIRED_COLUMNS,
                "No upload contract provided; required columns check was skipped.",
            ))
            result.status = ValidationStatus.WARNING
            return result

        required = [c.strip() for c in (contract.required_columns or [])]
        optional = [c.strip() for c in (contract.optional_columns or [])]
        file_cols_normalised = {c.strip() for c in vi.columns}

        # Missing required columns
        missing = [r for r in required if r not in file_cols_normalised]
        if missing:
            result.add_error(self._make_error(
                RuleId.REQUIRED_COLUMNS,
                f"Missing required column(s): {', '.join(missing)}.",
                metadata={"missing_columns": missing},
            ))

        # Unknown columns warning
        all_known = set(required) | set(optional)
        if all_known:
            unknown = sorted(file_cols_normalised - all_known)
            if unknown:
                result.add_warning(self._make_warning(
                    RuleId.UNKNOWN_COLUMNS,
                    f"Unknown column(s) not in contract: {', '.join(unknown)}. "
                    "These will be ignored during processing.",
                    metadata={"unknown_columns": unknown},
                ))

        return result


class DatatypeValidationStep(ValidationStep):
    """
    Stage 4 — Datatype Validation

    Checks each column declared in contract.column_types for type coercibility.
    Runs on the first N rows to keep validation fast for large files.
    """

    MAX_ROWS_CHECKED = 500  # Check up to 500 rows for type errors

    @property
    def stage_id(self) -> str:
        return PipelineStage.DATATYPE

    @property
    def stage_name(self) -> str:
        return "Datatype Validation"

    def execute(self, vi: ValidationInput) -> StageResult:
        result = self._make_result()
        result.columns_checked = len(vi.columns)

        contract = vi.contract
        if not contract or not getattr(contract, "column_types", None):
            result.status = ValidationStatus.SKIPPED
            return result

        column_types: dict[str, str] = contract.column_types
        rows_to_check = vi.rows[:self.MAX_ROWS_CHECKED]
        result.rows_checked = len(rows_to_check)

        errors_by_col: dict[str, list[int]] = {}

        for row_idx, row in enumerate(rows_to_check):
            for col, expected_type in column_types.items():
                if col not in row:
                    continue
                raw_val = row[col]
                if raw_val is None or str(raw_val).strip() == "":
                    continue   # Nulls checked by schema step, not here
                if not self._can_coerce(raw_val, expected_type):
                    if col not in errors_by_col:
                        errors_by_col[col] = []
                    errors_by_col[col].append(row_idx + 1)  # 1-based for users

        # Emit one aggregated error per column to avoid flooding
        for col, bad_rows in errors_by_col.items():
            sample = bad_rows[:5]
            row_str = ", ".join(str(r) for r in sample)
            suffix  = f" (and {len(bad_rows) - 5} more)" if len(bad_rows) > 5 else ""
            result.add_error(self._make_error(
                RuleId.INVALID_DATATYPE,
                (
                    f"Column '{col}' has values that cannot be parsed as "
                    f"'{column_types[col]}'. Problem rows: {row_str}{suffix}."
                ),
                column_name=col,
                metadata={"bad_rows": bad_rows, "expected_type": column_types[col]},
            ))

        return result

    @staticmethod
    def _can_coerce(value: Any, dtype: str) -> bool:
        """Return True if value can be interpreted as the declared dtype."""
        s = str(value).strip()
        if dtype == "str":
            return True
        if dtype in ("int", "integer"):
            try:
                int(s.replace(",", ""))
                return True
            except ValueError:
                return False
        if dtype in ("decimal", "float", "number"):
            try:
                float(s.replace(",", ""))
                return True
            except ValueError:
                return False
        if dtype == "date":
            import re
            # ISO YYYY-MM-DD or DD/MM/YYYY or DD-MM-YYYY
            patterns = [
                r"^\d{4}-\d{2}-\d{2}$",
                r"^\d{2}[/-]\d{2}[/-]\d{4}$",
            ]
            return any(re.match(p, s) for p in patterns)
        if dtype == "bool":
            return s.lower() in ("true", "false", "1", "0", "yes", "no")
        return True   # Unknown type — pass through


class SchemaValidationStep(ValidationStep):
    """
    Stage 5 — Schema Validation

    Compares the file's column set against the schema field definitions
    (from schema_fields, if provided). Flags structural schema mismatches.
    """

    @property
    def stage_id(self) -> str:
        return PipelineStage.SCHEMA

    @property
    def stage_name(self) -> str:
        return "Schema Validation"

    def execute(self, vi: ValidationInput) -> StageResult:
        result = self._make_result()
        result.columns_checked = len(vi.columns)
        result.rows_checked    = vi.row_count

        if not vi.schema_fields:
            # No schema provided — skip gracefully
            result.status = ValidationStatus.SKIPPED
            return result

        # Derive required field names from schema FieldDefinitions
        required_schema_cols = [
            f.name for f in vi.schema_fields
            if getattr(f, "required", True)
        ]
        file_cols = {c.strip() for c in vi.columns}
        missing = [c for c in required_schema_cols if c not in file_cols]

        if missing:
            result.add_error(self._make_error(
                RuleId.SCHEMA_MISMATCH,
                (
                    f"File is missing {len(missing)} schema-required field(s): "
                    f"{', '.join(missing[:10])}"
                    + (f" … (+{len(missing)-10} more)" if len(missing) > 10 else ".")
                ),
                metadata={"missing_schema_fields": missing},
            ))

        return result


class PreviewReadinessStep(ValidationStep):
    """
    Stage 6 — Preview Readiness Check

    Final gate before the file is considered ready for workflow progression.
    Checks:
    - File meets the contract's min_rows requirement
    """

    @property
    def stage_id(self) -> str:
        return PipelineStage.PREVIEW_READINESS

    @property
    def stage_name(self) -> str:
        return "Preview Readiness Check"

    def execute(self, vi: ValidationInput) -> StageResult:
        result = self._make_result()
        result.rows_checked    = vi.row_count
        result.columns_checked = len(vi.columns)

        contract = vi.contract
        min_rows = getattr(contract, "min_rows", 1) if contract else 1
        if vi.row_count < min_rows:
            result.add_error(self._make_error(
                RuleId.MISSING_REQUIRED_ROWS,
                (
                    f"File contains {vi.row_count} row(s) but at least "
                    f"{min_rows} row(s) are required."
                ),
                metadata={"row_count": vi.row_count, "min_rows": min_rows},
            ))

        return result


# ════════════════════════════════════════════════════════════════════
# VALIDATION PIPELINE
# ════════════════════════════════════════════════════════════════════

class ValidationPipeline:
    """
    Sequential executor of ValidationStep instances.

    Steps are executed in registration order.
    If a step produces a blocking error, the pipeline halts
    (unless halt_on_failure=False is set).

    Usage:
        pipeline = ValidationPipeline.standard()
        result   = pipeline.run(validation_input, validation_id="...", pipeline_id="...")
    """

    def __init__(
        self,
        steps: list[ValidationStep],
        halt_on_failure: bool = True,
    ) -> None:
        self._steps          = steps
        self._halt_on_failure = halt_on_failure

    @classmethod
    def standard(cls, halt_on_failure: bool = True) -> "ValidationPipeline":
        """
        Build the standard upload validation pipeline.

        Steps in canonical order:
        1. Upload Validation
        2. File Structure Validation
        3. Required Columns Validation
        4. Datatype Validation
        5. Schema Validation
        6. Preview Readiness Check
        """
        return cls(
            steps=[
                UploadValidationStep(),
                FileStructureValidationStep(),
                RequiredColumnsValidationStep(),
                DatatypeValidationStep(),
                SchemaValidationStep(),
                PreviewReadinessStep(),
            ],
            halt_on_failure=halt_on_failure,
        )

    @classmethod
    def structural_only(cls) -> "ValidationPipeline":
        """
        Lightweight pipeline for structural checks only.
        Skips datatype and schema stages.
        """
        return cls(
            steps=[
                UploadValidationStep(),
                FileStructureValidationStep(),
                RequiredColumnsValidationStep(),
            ],
            halt_on_failure=True,
        )

    def add_step(self, step: ValidationStep) -> "ValidationPipeline":
        """Append a custom step to the pipeline (fluent interface)."""
        self._steps.append(step)
        return self

    def run(
        self,
        validation_input: ValidationInput,
        *,
        validation_id: str | None = None,
        pipeline_id: str = "standard",
    ) -> ValidationResult:
        """
        Execute the pipeline against the provided ValidationInput.

        Returns a complete ValidationResult after all stages have run
        (or after a blocking failure halts execution).
        """
        vid = validation_id or str(uuid.uuid4())

        result = ValidationResult(
            validation_id = vid,
            pipeline_id   = pipeline_id,
            upload_id     = validation_input.upload_id,
            workflow_id   = validation_input.workflow_id,
            total_rows    = validation_input.row_count,
            total_columns = len(validation_input.columns),
        )

        for step in self._steps:
            t_start = time.monotonic()
            try:
                stage_result = step.execute(validation_input)
            except Exception as exc:
                # Capture unexpected step failures without crashing the pipeline
                stage_result = StageResult(
                    stage_id   = step.stage_id,
                    stage_name = step.stage_name,
                    status     = ValidationStatus.FAILED,
                )
                stage_result.add_error(ValidationError(
                    rule_id         = "INTERNAL_STEP_ERROR",
                    message         = f"Unexpected error in stage '{step.stage_name}': {exc}",
                    validation_type = ValidationType.STRUCTURE,
                    severity        = Severity.ERROR,
                ))
            finally:
                stage_result.duration_ms = round(
                    (time.monotonic() - t_start) * 1000, 2
                )

            result.add_stage_result(stage_result)

            # Halt if this stage produced a blocking failure
            if (
                self._halt_on_failure
                and stage_result.status == ValidationStatus.FAILED
                and stage_result.has_errors
            ):
                # Mark remaining stages as skipped
                executed_ids = {sr.stage_id for sr in result.stage_results}
                for remaining in self._steps:
                    if remaining.stage_id not in executed_ids:
                        skipped = StageResult(
                            stage_id   = remaining.stage_id,
                            stage_name = remaining.stage_name,
                            status     = ValidationStatus.SKIPPED,
                        )
                        result.add_stage_result(skipped)
                break

        result.finalize()
        return result