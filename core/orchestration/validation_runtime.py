"""
core/orchestration/validation_runtime.py
──────────────────────────────────────────
Validation orchestration runtime.

Bridges the upload intake result with the ValidationEngine pipeline.
Owns the full validation execution lifecycle for a single upload event:

    UploadResult
        ↓
    ValidationRuntime.run()
        ↓
    ValidationEngine.validate_upload()
        ↓
    ValidationResult + ValidationSummary
        ↓
    Persisted via ValidationContext (session layer)
        ↓
    ValidationRuntime.result  →  StagingRuntime

Integration points
──────────────────
- ValidationEngine   : executes the pipeline
- ValidationContext  : session persistence layer
- WorkflowRuntime    : reads .passed flag to gate step advancement
- StagingRuntime     : receives result for staging gate check

Design rules
────────────
- NO business calculations.
- NO payroll logic.
- Orchestration only — wraps ValidationEngine without duplicating it.
- Returns ValidationRuntime.Result (plain dict-compatible structure).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from core.validation.validation_engine import ValidationEngine
from core.validation.validation_result import ValidationResult, ValidationSummary
from core.validation.validation_context import (
    get_validation_summary_dict,
    workflow_step_may_advance,
)
from core.validation.validation_constants import ValidationStatus


# ════════════════════════════════════════════════════════════════════
# VALIDATION RUNTIME RESULT
# ════════════════════════════════════════════════════════════════════

@dataclass
class ValidationRuntimeResult:
    """
    Structured result returned by ValidationRuntime.run().

    Always returned; check .passed before downstream consumption.
    """
    validation_id:  str
    passed:         bool
    status:         str
    total_errors:   int                        = 0
    total_warnings: int                        = 0
    stages_passed:  int                        = 0
    stages_failed:  int                        = 0
    total_rows:     int                        = 0
    total_columns:  int                        = 0
    duration_ms:    float                      = 0.0
    upload_id:      Optional[str]              = None
    workflow_id:    Optional[str]              = None

    # Full result and summary for downstream consumers
    result:         Optional[ValidationResult] = field(default=None, repr=False)
    summary:        Optional[ValidationSummary]= field(default=None, repr=False)

    def to_dict(self) -> dict:
        return {
            "validation_id":  self.validation_id,
            "passed":         self.passed,
            "status":         self.status,
            "total_errors":   self.total_errors,
            "total_warnings": self.total_warnings,
            "stages_passed":  self.stages_passed,
            "stages_failed":  self.stages_failed,
            "total_rows":     self.total_rows,
            "total_columns":  self.total_columns,
            "duration_ms":    self.duration_ms,
            "upload_id":      self.upload_id,
            "workflow_id":    self.workflow_id,
        }


# ════════════════════════════════════════════════════════════════════
# VALIDATION RUNTIME
# ════════════════════════════════════════════════════════════════════

class ValidationRuntime:
    """
    Orchestrates validation pipeline execution within the workflow runtime.

    Wraps ValidationEngine with orchestration-level concerns:
      - Receives UploadResult (from UploadRuntime)
      - Runs the full validation pipeline
      - Returns a ValidationRuntimeResult for RuntimeController routing
      - Exposes workflow-level gating helpers

    Instantiated by RuntimeController. Stateless between calls.
    """

    def __init__(self, halt_on_failure: bool = True) -> None:
        self._engine = ValidationEngine(halt_on_failure=halt_on_failure)

    # ════════════════════════════════════════════════════════════════
    # PRIMARY ENTRY POINT
    # ════════════════════════════════════════════════════════════════

    def run(
        self,
        *,
        filename:        str,
        file_extension:  str,
        file_size_bytes: int,
        columns:         list[str],
        rows:            list[dict[str, Any]],
        contract:        Any             = None,
        schema_fields:   list[Any]       = None,
        upload_id:       Optional[str]   = None,
        workflow_id:     Optional[str]   = None,
        metadata:        dict            = None,
    ) -> ValidationRuntimeResult:
        """
        Run the full validation pipeline and return a structured result.

        Parameters match ValidationEngine.validate_upload() exactly so
        RuntimeController can pass through without field remapping.

        Returns
        -------
        ValidationRuntimeResult — always returned; check .passed.
        """
        result: ValidationResult = self._engine.validate_upload(
            filename        = filename,
            file_extension  = file_extension,
            file_size_bytes = file_size_bytes,
            columns         = columns,
            rows            = rows,
            contract        = contract,
            schema_fields   = schema_fields,
            upload_id       = upload_id,
            workflow_id     = workflow_id,
            metadata        = metadata,
        )

        summary = self._engine.get_summary(result.validation_id)
        passed  = ValidationStatus.is_passing(result.status)

        return ValidationRuntimeResult(
            validation_id  = result.validation_id,
            passed         = passed,
            status         = result.status,
            total_errors   = result.total_errors,
            total_warnings = result.total_warnings,
            stages_passed  = sum(1 for s in result.stage_results if s.status == ValidationStatus.PASSED),
            stages_failed  = sum(1 for s in result.stage_results if s.status == ValidationStatus.FAILED),
            total_rows     = result.total_rows,
            total_columns  = result.total_columns,
            duration_ms    = result.duration_ms,
            upload_id      = upload_id,
            workflow_id    = workflow_id,
            result         = result,
            summary        = summary,
        )

    def run_from_upload_result(
        self,
        upload_result,                          # UploadResult from UploadRuntime
        *,
        contract:      Any           = None,
        schema_fields: list[Any]     = None,
        workflow_id:   Optional[str] = None,
    ) -> ValidationRuntimeResult:
        """
        Convenience method: run validation directly from an UploadResult.

        Extracts all required fields from the UploadResult so the caller
        does not need to unpack it manually.

        Parameters
        ----------
        upload_result : UploadResult returned by UploadRuntime.ingest().
        contract      : Optional UploadContract for column/schema checks.
        schema_fields : Optional schema field definitions.
        workflow_id   : Override workflow_id (defaults to upload_result value).
        """
        return self.run(
            filename        = upload_result.filename,
            file_extension  = upload_result.file_extension,
            file_size_bytes = upload_result.file_size_bytes,
            columns         = upload_result.column_names,
            rows            = (
                upload_result.normalized_rows
                if upload_result.normalized_rows
                else upload_result.raw_rows
            ),
            contract        = contract,
            schema_fields   = schema_fields,
            upload_id       = upload_result.upload_id,
            workflow_id     = workflow_id or (
                upload_result.upload_record.workflow_id
                if upload_result.upload_record else None
            ),
        )

    # ════════════════════════════════════════════════════════════════
    # WORKFLOW GATING
    # ════════════════════════════════════════════════════════════════

    def workflow_may_advance(self, workflow_id: str) -> bool:
        """
        Return True if the workflow's latest validation passed.

        Delegates to ValidationContext — no execution side effects.
        """
        return workflow_step_may_advance(workflow_id)

    def build_step_validator(self, workflow_id: str):
        """
        Return a WorkflowController-compatible validator for a step.

        Delegates to ValidationEngine which delegates to ValidationContext.
        """
        return self._engine.build_step_validator(workflow_id)

    # ════════════════════════════════════════════════════════════════
    # ACCESSORS
    # ════════════════════════════════════════════════════════════════

    def get_summary_dict(self, validation_id: str) -> Optional[dict]:
        """Return the stored validation summary dict, or None."""
        return get_validation_summary_dict(validation_id)

    def get_latest_summary_for_workflow(self, workflow_id: str) -> Optional[dict]:
        """Return the summary dict for the latest validation in a workflow."""
        return self._engine.get_latest_for_workflow(workflow_id)

    def get_pipeline_stages(self) -> list[str]:
        """Return ordered pipeline stage IDs."""
        return self._engine.get_pipeline_stages()

    def get_rules_for_stage(self, stage_id: str) -> list[dict]:
        """Return rule definitions for a stage (for UI display)."""
        return self._engine.get_rules_for_stage(stage_id)
