"""
core/validation/validation_engine.py
──────────────────────────────────────
Central validation orchestration engine.

The ValidationEngine is the single entry point for all validation operations.
It connects:
  - ValidationPipeline   (execution)
  - ValidationRegistry   (rule definitions)
  - ValidationContext    (Streamlit session persistence)
  - ValidationResult     (result structures)
  - UploadContract       (structural constraints)

Usage from a page renderer
──────────────────────────
    from core.validation.validation_engine import ValidationEngine

    # Run standard upload validation
    engine = ValidationEngine()
    result = engine.validate_upload(
        filename       = "payroll_july.csv",
        file_extension = "csv",
        file_size_bytes= 204800,
        columns        = ["employee_id", "basic_salary", ...],
        rows           = [...],
        contract       = get_upload_contract("SG_PAYROLL_INPUT"),
        upload_id      = upload_record.upload_id,
        workflow_id    = "payroll_input_creation",
    )

    summary = engine.get_summary(result.validation_id)
    if summary.workflow_may_proceed:
        engine_workflow.next_step()
"""

from __future__ import annotations

import uuid
from typing import Any, Optional

from core.validation.validation_constants import (
    ValidationStatus,
    PipelineStage,
)
from core.validation.validation_pipeline import (
    ValidationPipeline,
    ValidationInput,
)
from core.validation.validation_result import (
    ValidationResult,
    ValidationSummary,
)
from core.validation.validation_context import (
    start_validation_session,
    end_validation_session,
    save_validation_result,
    load_validation_result_dict,
    get_validation_status,
    get_validation_summary_dict,
    get_latest_validation_id_for_workflow,
)
from core.validation.validation_registry import get_rules_for_stage


class ValidationEngine:
    """
    Orchestrates validation pipeline runs.

    Instantiate once per page render cycle (stateless between calls).
    All state persistence is delegated to ValidationContext.
    """

    def __init__(
        self,
        pipeline: ValidationPipeline | None = None,
        halt_on_failure: bool = True,
    ) -> None:
        """
        Parameters
        ----------
        pipeline         : Custom pipeline instance. Defaults to the standard pipeline.
        halt_on_failure  : Stop after the first blocking failure stage.
        """
        self._pipeline = pipeline or ValidationPipeline.standard(
            halt_on_failure=halt_on_failure
        )

    # ════════════════════════════════════════════════════════════════
    # PRIMARY VALIDATION ENTRY POINTS
    # ════════════════════════════════════════════════════════════════

    def validate_upload(
        self,
        *,
        filename:          str,
        file_extension:    str,
        file_size_bytes:   int,
        columns:           list[str],
        rows:              list[dict[str, Any]],
        contract:          Any                     = None,
        schema_fields:     list[Any] | None        = None,
        upload_id:         Optional[str]           = None,
        workflow_id:       Optional[str]           = None,
        pipeline_id:       str                     = "standard",
        metadata:          dict | None             = None,
    ) -> ValidationResult:
        """
        Run the full upload validation pipeline.

        This is the primary method called by upload workflow steps.
        Persists the result to session state automatically.

        Parameters
        ----------
        filename          : Original filename (for display / logging).
        file_extension    : Extension without dot (e.g. "csv", "xlsx").
        file_size_bytes   : Raw file size in bytes.
        columns           : List of column header strings from the file.
        rows              : List of row dicts (column → raw value).
        contract          : UploadContract instance for this file type.
        schema_fields     : Optional list of FieldDefinition from schema registry.
        upload_id         : ID of the UploadRecord in session.
        workflow_id       : ID of the active workflow (for gating).
        pipeline_id       : Label for this pipeline run (for tracking).
        metadata          : Extra metadata attached to the result.
        """
        validation_id = str(uuid.uuid4())

        vi = ValidationInput(
            filename        = filename,
            file_extension  = file_extension,
            file_size_bytes = file_size_bytes,
            columns         = columns,
            rows            = rows,
            contract        = contract,
            schema_fields   = schema_fields,
            upload_id       = upload_id,
            workflow_id     = workflow_id,
            metadata        = metadata or {},
        )

        # Register the session before running
        start_validation_session(
            validation_id = validation_id,
            upload_id     = upload_id,
            workflow_id   = workflow_id,
        )

        result = self._pipeline.run(
            vi,
            validation_id = validation_id,
            pipeline_id   = pipeline_id,
        )

        if contract:
            result.contract_id = getattr(contract, "contract_id", None)

        # Persist and deactivate
        save_validation_result(result)
        end_validation_session()

        return result

    def validate_structural(
        self,
        *,
        filename:        str,
        file_extension:  str,
        file_size_bytes: int,
        columns:         list[str],
        rows:            list[dict[str, Any]],
        contract:        Any            = None,
        upload_id:       Optional[str]  = None,
        workflow_id:     Optional[str]  = None,
    ) -> ValidationResult:
        """
        Run structural-only validation (upload + file structure + required columns).

        Faster than the full pipeline. Useful for pre-flight checks before
        full processing.
        """
        structural_pipeline = ValidationPipeline.structural_only()
        engine = ValidationEngine(pipeline=structural_pipeline)
        return engine.validate_upload(
            filename        = filename,
            file_extension  = file_extension,
            file_size_bytes = file_size_bytes,
            columns         = columns,
            rows            = rows,
            contract        = contract,
            upload_id       = upload_id,
            workflow_id     = workflow_id,
            pipeline_id     = "structural",
        )

    # ════════════════════════════════════════════════════════════════
    # RESULT ACCESSORS
    # ════════════════════════════════════════════════════════════════

    def get_result_dict(self, validation_id: str) -> Optional[dict]:
        """Return the raw stored dict for a validation run."""
        return load_validation_result_dict(validation_id)

    def get_summary(self, validation_id: str) -> Optional[ValidationSummary]:
        """
        Return a display-ready ValidationSummary for a completed run.

        Returns None if the validation_id is not found in session.
        """
        raw = load_validation_result_dict(validation_id)
        if not raw:
            return None
        # Reconstruct a lightweight ValidationResult for the summary factory
        result = _dict_to_result(raw)
        return ValidationSummary.from_result(result)

    def get_status(self, validation_id: str) -> str:
        """Return the status string for a stored validation run."""
        return get_validation_status(validation_id)

    def passed(self, validation_id: str) -> bool:
        """Return True if the stored validation run has a passing status."""
        return ValidationStatus.is_passing(self.get_status(validation_id))

    def get_latest_for_workflow(self, workflow_id: str) -> Optional[dict]:
        """
        Return the summary dict of the most recent validation run
        associated with the given workflow_id, or None.
        """
        vid = get_latest_validation_id_for_workflow(workflow_id)
        return get_validation_summary_dict(vid) if vid else None

    # ════════════════════════════════════════════════════════════════
    # WORKFLOW GATING
    # ════════════════════════════════════════════════════════════════

    def build_step_validator(self, workflow_id: str):
        """
        Return a WorkflowController-compatible validator callable for
        the given workflow.

        Delegates to ValidationContext.build_workflow_validator().
        """
        from core.validation.validation_context import build_workflow_validator
        return build_workflow_validator(workflow_id)

    # ════════════════════════════════════════════════════════════════
    # RULE INTROSPECTION
    # ════════════════════════════════════════════════════════════════

    def get_rules_for_stage(self, stage_id: str) -> list[dict]:
        """Return rule definitions for a pipeline stage (for UI display)."""
        return [r.to_dict() for r in get_rules_for_stage(stage_id)]

    def get_pipeline_stages(self) -> list[str]:
        """Return the ordered list of pipeline stage IDs."""
        return PipelineStage.ordered()

    # ════════════════════════════════════════════════════════════════
    # FACTORY CLASSMETHOD
    # ════════════════════════════════════════════════════════════════

    @classmethod
    def with_custom_pipeline(
        cls,
        pipeline: ValidationPipeline,
    ) -> "ValidationEngine":
        """Instantiate the engine with a fully custom pipeline."""
        return cls(pipeline=pipeline)


# ════════════════════════════════════════════════════════════════════
# MODULE-LEVEL CONVENIENCE FUNCTIONS
# ════════════════════════════════════════════════════════════════════

def run_upload_validation(
    filename:          str,
    file_extension:    str,
    file_size_bytes:   int,
    columns:           list[str],
    rows:              list[dict[str, Any]],
    contract:          Any            = None,
    schema_fields:     list[Any]      = None,
    upload_id:         str | None     = None,
    workflow_id:       str | None     = None,
) -> ValidationResult:
    """
    Module-level shortcut for running standard upload validation.

    Equivalent to: ValidationEngine().validate_upload(...)
    """
    engine = ValidationEngine()
    return engine.validate_upload(
        filename        = filename,
        file_extension  = file_extension,
        file_size_bytes = file_size_bytes,
        columns         = columns,
        rows            = rows,
        contract        = contract,
        schema_fields   = schema_fields,
        upload_id       = upload_id,
        workflow_id     = workflow_id,
    )


def get_validation_summary_for_workflow(workflow_id: str) -> Optional[dict]:
    """
    Module-level shortcut to retrieve the latest validation summary
    for a workflow, without instantiating the full engine.
    """
    vid = get_latest_validation_id_for_workflow(workflow_id)
    return get_validation_summary_dict(vid) if vid else None


# ════════════════════════════════════════════════════════════════════
# INTERNAL DESERIALIZER
# ════════════════════════════════════════════════════════════════════

def _dict_to_result(raw: dict) -> ValidationResult:
    """
    Reconstruct a ValidationResult from a stored dict snapshot.

    Used internally by get_summary() to build a ValidationSummary.
    Only the fields needed by ValidationSummary.from_result() are populated.
    """
    from core.validation.validation_result import StageResult, ValidationError, ValidationWarning

    result = ValidationResult(
        validation_id  = raw.get("validation_id", ""),
        pipeline_id    = raw.get("pipeline_id", ""),
        upload_id      = raw.get("upload_id"),
        workflow_id    = raw.get("workflow_id"),
        contract_id    = raw.get("contract_id"),
        status         = raw.get("status", ValidationStatus.FAILED),
        total_rows     = raw.get("total_rows", 0),
        total_columns  = raw.get("total_columns", 0),
        metadata       = raw.get("metadata", {}),
    )

    for sr_dict in raw.get("stage_results", []):
        sr = StageResult(
            stage_id   = sr_dict.get("stage_id", ""),
            stage_name = sr_dict.get("stage_name", ""),
            status     = sr_dict.get("status", ValidationStatus.SKIPPED),
        )
        for e_dict in sr_dict.get("errors", []):
            sr.errors.append(ValidationError(
                rule_id         = e_dict.get("rule_id", ""),
                message         = e_dict.get("message", ""),
                validation_type = e_dict.get("validation_type", ""),
                severity        = e_dict.get("severity", "error"),
                field_name      = e_dict.get("field_name"),
                column_name     = e_dict.get("column_name"),
            ))
        for w_dict in sr_dict.get("warnings", []):
            sr.warnings.append(ValidationWarning(
                rule_id         = w_dict.get("rule_id", ""),
                message         = w_dict.get("message", ""),
                validation_type = w_dict.get("validation_type", ""),
                severity        = w_dict.get("severity", "warning"),
                field_name      = w_dict.get("field_name"),
                column_name     = w_dict.get("column_name"),
            ))
        result.stage_results.append(sr)

    return result