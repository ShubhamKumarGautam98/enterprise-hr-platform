"""
core/orchestration/runtime_controller.py
──────────────────────────────────────────
Central operational runtime controller.

The RuntimeController is the single entry point for all operational
workflow pipeline execution. It wires together every runtime subsystem
into one coordinated execution layer.

Architecture
────────────
                      ┌─────────────────────────┐
                      │    RuntimeController     │  ← single entry point
                      └────────────┬────────────┘
                                   │
          ┌─────────────┬──────────┼───────────┬─────────────┐
          ▼             ▼          ▼           ▼             ▼
    UploadRuntime  ValidationRuntime  StagingEngine  PreviewRuntime  WorkflowRuntime
          │             │          │           │             │
          ▼             ▼          ▼           ▼             ▼
    UploadRecord   ValidationResult  StagingBatch  PreviewSession  WorkflowState
    (session)      (session)        (session)    (session)       (session)

                                   │
                        ┌──────────┴──────────┐
                        ▼                     ▼
              WorkflowStateRuntime     WorkflowStateRecord
              (lifecycle authority)    (operational state)

Variance Runtime Integration
─────────────────────────────
The Variance Runtime is an independent operational module registered
alongside EDB and Payroll Input runtimes. It maintains its own session-
scoped VarianceWorkflowTracker (from workflow_runtime.py) and its
execution is orchestrated via run_variance_pipeline().

Variance Runtime architecture:
    variance_runtime.py (page)
        ↓
    RuntimeController.get_variance_tracker()
        ↓
    VarianceProcessor.execute()           ← existing, not modified
        ↓
    RuntimeController.record_variance_milestone()
        ↓
    VarianceWorkflowTracker               ← session state

Pipeline execution flow
────────────────────────
    RuntimeController.run_upload_pipeline()
        ↓
    UploadRuntime.ingest()               → UploadResult
        ↓ (if success)
    WorkflowStateRuntime.transition_state(DRAFT → UPLOADED)
        ↓
    ValidationRuntime.run_from_upload_result()  → ValidationRuntimeResult
        ↓ (if passed)
    WorkflowStateRuntime.transition_state(UPLOADED → VALIDATED)
        ↓
    WorkflowStateRuntime.transition_state(VALIDATED → REVIEW_PENDING)
        ↓ (if failed)
    WorkflowStateRuntime.transition_state(UPLOADED → REUPLOAD_REQUIRED)
        ↓
    StagingEngine.stage_validated_records()     → StagingBatch
        ↓ (if preview-ready)
    PreviewRuntime.build_from_batch()           → PreviewRuntimeResult
        ↓ (if ready)
    WorkflowRuntime.on_<milestone>()            → WorkflowRuntimeResult

Usage from a page renderer
──────────────────────────
    from core.orchestration.runtime_controller import RuntimeController

    ctrl = RuntimeController.for_workflow("payroll_input_creation")

    # Full pipeline run (upload → validate → stage → preview → advance)
    pipeline_result = ctrl.run_upload_pipeline(
        file_bytes    = raw_bytes,
        filename      = "payroll_july.csv",
        country_code  = "SGP",
        provider_name = "Talenox",
        record_type   = "payroll",
        payroll_cycle = "2024-07",
        company_id    = "SG-TECH-001",
        contract      = my_contract,
    )

    if pipeline_result.preview_ready:
        st.success("Data staged and ready for review.")
    elif not pipeline_result.validation_passed:
        st.error("Validation failed — see error details below.")

    # Read operational lifecycle state
    state_record = ctrl.get_workflow_state()
    print(state_record.current_state.label())   # e.g. "Review Pending"

    # Variance Runtime usage
    ctrl_v = RuntimeController.for_workflow("variance_runtime")
    tracker = ctrl_v.get_variance_tracker()
    tracker.record(VarianceMilestone.UPLOAD)

Design rules
────────────
1. Preserve existing architecture — no modification to engine internals.
2. No payroll calculations.
3. No reconciliation logic.
4. No variance processing (lives in VarianceProcessor).
5. Keep orchestration modular — each runtime remains independently usable.
6. Keep runtime systems decoupled — controller passes data, not references.
7. Use existing contracts/models throughout.
8. Enterprise-grade runtime orchestration only.
9. WorkflowStateRuntime is the sole authority for lifecycle state transitions.
10. UI must never call transition_state() directly.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from core.orchestration.upload_runtime import UploadRuntime, UploadSessionStore, UploadResult
from core.orchestration.validation_runtime import ValidationRuntime, ValidationRuntimeResult
from core.orchestration.preview_runtime import PreviewRuntime, PreviewRuntimeResult
from core.orchestration.workflow_runtime import (
    WorkflowRuntime,
    WorkflowRuntimeResult,
    VarianceMilestone,
    VarianceWorkflowTracker,
)
from core.orchestration.workflow_state_runtime import (
    WorkflowStateRuntime,
    WorkflowState,
    WorkflowStateRecord,
)
from core.orchestration.review_runtime import (
    ReviewRuntime,
)
from core.orchestration.approval_runtime import (
    ApprovalRuntime,
    ApprovalStatus,
)

from core.orchestration.action_runtime import ActionRuntime, ActionResult
from core.orchestration.action_audit_runtime import ActionAuditRuntime
from core.orchestration.action_registry import WorkflowAction, get_allowed_actions

from core.staging.staging_engine import StagingEngine
from core.staging.staging_registry import WORKFLOW_STAGING_MAP

from core.workflow.workflow_constants import WorkflowStatus


# ════════════════════════════════════════════════════════════════════
# PIPELINE RESULT  — unified result across all subsystems
# ════════════════════════════════════════════════════════════════════

@dataclass
class PipelineResult:
    """
    Unified result returned by RuntimeController.run_upload_pipeline().

    Aggregates outcomes from every stage of the pipeline so page
    renderers have a single object to inspect rather than querying
    multiple runtime subsystems.
    """
    # Top-level flags
    success:            bool
    validation_passed:  bool                        = False
    staging_ready:      bool                        = False
    preview_ready:      bool                        = False
    workflow_advanced:  bool                        = False

    # Stage-level IDs for downstream reference
    upload_id:          Optional[str]               = None
    validation_id:      Optional[str]               = None
    batch_id:           Optional[str]               = None
    preview_id:         Optional[str]               = None
    workflow_id:        Optional[str]               = None

    # Workflow state
    current_step_id:    Optional[str]               = None
    workflow_status:    str                         = WorkflowStatus.IN_PROGRESS
    workflow_complete:  bool                        = False

    # Error / message
    error_message:      str                         = ""
    stage_failed_at:    str                         = ""   # upload|validate|stage|preview

    # Full sub-results for detailed inspection
    upload_result:      Optional[UploadResult]              = field(default=None, repr=False)
    validation_result:  Optional[ValidationRuntimeResult]  = field(default=None, repr=False)
    preview_result:     Optional[PreviewRuntimeResult]     = field(default=None, repr=False)
    workflow_result:    Optional[WorkflowRuntimeResult]    = field(default=None, repr=False)

    def to_dict(self) -> dict:
        return {
            "success":           self.success,
            "validation_passed": self.validation_passed,
            "staging_ready":     self.staging_ready,
            "preview_ready":     self.preview_ready,
            "workflow_advanced": self.workflow_advanced,
            "upload_id":         self.upload_id,
            "validation_id":     self.validation_id,
            "batch_id":          self.batch_id,
            "preview_id":        self.preview_id,
            "workflow_id":       self.workflow_id,
            "current_step_id":   self.current_step_id,
            "workflow_status":   self.workflow_status,
            "workflow_complete": self.workflow_complete,
            "error_message":     self.error_message,
            "stage_failed_at":   self.stage_failed_at,
        }


# ════════════════════════════════════════════════════════════════════
# VARIANCE PIPELINE RESULT
# ════════════════════════════════════════════════════════════════════

@dataclass
class VariancePipelineResult:
    """
    Structured result returned by RuntimeController.run_variance_pipeline().

    Provides a typed summary of the variance execution outcome so the
    variance_runtime page renderer has a single object to inspect.

    Always returned from run_variance_pipeline(); check .success before
    consuming downstream fields.
    """
    success:             bool
    workflow_id:         str
    milestones_reached:  list[str]              = field(default_factory=list)
    current_phase:       Optional[str]          = None
    progress:            float                  = 0.0
    error_message:       str                    = ""
    phase_failed_at:     str                    = ""
    metrics:             dict                   = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "success":            self.success,
            "workflow_id":        self.workflow_id,
            "milestones_reached": self.milestones_reached,
            "current_phase":      self.current_phase,
            "progress":           self.progress,
            "error_message":      self.error_message,
            "phase_failed_at":    self.phase_failed_at,
            "metrics":            self.metrics,
        }


# ════════════════════════════════════════════════════════════════════
# RUNTIME CONTROLLER
# ════════════════════════════════════════════════════════════════════

class RuntimeController:
    """
    Master operational execution layer.

    Coordinates all runtime subsystems into a single cohesive pipeline.
    Instantiated once per page render cycle via RuntimeController.for_workflow().

    Subsystems are accessible as properties for direct interaction when
    fine-grained control is needed beyond the pipeline convenience methods.
    """

    def __init__(
        self,
        workflow_id:        str,
        *,
        halt_on_failure:    bool = True,
        upload_store:       Optional[UploadSessionStore] = None,
    ) -> None:
        self._workflow_id = workflow_id

        # ── Instantiate all runtime subsystems ────────────────────
        self._upload_store  = upload_store or _get_or_create_upload_store(workflow_id)
        self._upload        = UploadRuntime(self._upload_store)
        self._validation    = ValidationRuntime(halt_on_failure=halt_on_failure)
        self._staging       = StagingEngine()
        self._preview       = PreviewRuntime()
        self._workflow      = WorkflowRuntime.for_workflow(workflow_id)

        # ── Workflow State Runtime (lifecycle governance) ─────────
        self._workflow_state = _get_or_create_workflow_state_runtime(workflow_id)
        self._workflow_state.initialize_workflow(workflow_id)

        # ── Review Runtime (review coordination) ──────────────────
        self._review_runtime = _get_or_create_review_runtime(workflow_id)

        # ── Approval Runtime (approval decision governance) ───────
        self._approval_runtime = _get_or_create_approval_runtime(workflow_id)

        _existing_approval = self._approval_runtime.get_approval(workflow_id)
        if _existing_approval is None:
            self._approval_runtime.initialize_approval(workflow_id)

        # ── Action Audit Runtime (immutable audit log) ────────────
        self._action_audit_runtime = _get_or_create_action_audit_runtime(workflow_id)

        # ── Action Runtime (orchestration engine) ─────────────────
        self._action_runtime = _get_or_create_action_runtime(
            workflow_id     = workflow_id,
            workflow_state  = self._workflow_state,
            review_runtime  = self._review_runtime,
            approval_runtime= self._approval_runtime,
            audit_runtime   = self._action_audit_runtime,
        )

    # ════════════════════════════════════════════════════════════════
    # FACTORY
    # ════════════════════════════════════════════════════════════════

    @classmethod
    def for_workflow(
        cls,
        workflow_id:     str,
        *,
        halt_on_failure: bool = True,
    ) -> "RuntimeController":
        """
        Primary factory. Start or resume a workflow and return a controller.

        Example
        -------
            ctrl = RuntimeController.for_workflow("payroll_input_creation")
        """
        return cls(workflow_id, halt_on_failure=halt_on_failure)

    # ════════════════════════════════════════════════════════════════
    # FULL PIPELINE  — primary orchestration entry point
    # ════════════════════════════════════════════════════════════════

    def run_upload_pipeline(
        self,
        *,
        file_bytes:      bytes,
        filename:        str,
        country_code:    str,
        provider_name:   str,
        record_type:     str            = "payroll",
        payroll_cycle:   Optional[str]  = None,
        company_id:      str            = "",
        uploaded_by:     str            = "",
        contract:        Any            = None,
        schema_fields:   list[Any]      = None,
        currency:        str            = "",
        preview_limit:   int            = 20,
        auto_advance:    bool           = True,
    ) -> PipelineResult:
        """
        Execute the full upload → validate → stage → preview pipeline.

        This is the primary method called by upload step page renderers.
        Each stage is executed sequentially; the pipeline halts and
        returns a PipelineResult on the first failure.
        """
        wf_id = self._workflow_id

        # ── STAGE 1: Upload Intake ─────────────────────────────────
        upload_result = self._upload.ingest(
            file_bytes    = file_bytes,
            filename      = filename,
            workflow_id   = wf_id,
            country_code  = country_code,
            provider_name = provider_name,
            record_type   = record_type,
            payroll_cycle = payroll_cycle,
            company_id    = company_id,
            uploaded_by   = uploaded_by,
        )

        if not upload_result.success:
            return PipelineResult(
                success         = False,
                workflow_id     = wf_id,
                upload_id       = upload_result.upload_id,
                error_message   = upload_result.error_message,
                stage_failed_at = "upload",
                upload_result   = upload_result,
            )

        self._workflow_state.transition_state(
            wf_id,
            WorkflowState.UPLOADED,
            updated_by = uploaded_by or "system",
        )

        if auto_advance:
            self._workflow.on_upload_complete()

        # ── STAGE 2: Validation ────────────────────────────────────
        val_result = self._validation.run_from_upload_result(
            upload_result,
            contract      = contract,
            schema_fields = schema_fields,
            workflow_id   = wf_id,
        )

        if not val_result.passed:
            self._workflow_state.transition_state(
                wf_id,
                WorkflowState.REUPLOAD_REQUIRED,
                updated_by = "validation_runtime",
            )
            return PipelineResult(
                success          = False,
                validation_passed= False,
                workflow_id      = wf_id,
                upload_id        = upload_result.upload_id,
                validation_id    = val_result.validation_id,
                error_message    = (
                    f"Validation failed with {val_result.total_errors} error(s). "
                    "Resolve all errors before proceeding."
                ),
                stage_failed_at  = "validate",
                upload_result    = upload_result,
                validation_result= val_result,
            )

        self._workflow_state.transition_state(
            wf_id,
            WorkflowState.VALIDATED,
            updated_by = "validation_runtime",
        )

        self._workflow_state.transition_state(
            wf_id,
            WorkflowState.REVIEW_PENDING,
            updated_by = "validation_runtime",
        )

        self._review_runtime.initialize_review(wf_id)
        self._review_runtime.assign_reviewer(
            workflow_id = wf_id,
            reviewer    = "Payroll Ops SG",
            updated_by  = "runtime_controller",
        )

        if auto_advance:
            self._workflow.on_validation_complete()

        # ── STAGE 3: Staging ───────────────────────────────────────
        dataset_type_id = _resolve_dataset_type(wf_id)
        val_summary_dict = (
            val_result.result.to_dict()
            if val_result.result else {}
        )

        batch = self._staging.stage_validated_records(
            records            = upload_result.normalized_rows,
            dataset_type_id    = dataset_type_id,
            workflow_id        = wf_id,
            upload_id          = upload_result.upload_id,
            validation_id      = val_result.validation_id,
            validation_summary = val_summary_dict,
            payroll_cycle      = payroll_cycle,
            company_id         = company_id,
            country            = country_code,
        )

        if not batch.is_preview_ready:
            return PipelineResult(
                success          = False,
                validation_passed= True,
                staging_ready    = False,
                workflow_id      = wf_id,
                upload_id        = upload_result.upload_id,
                validation_id    = val_result.validation_id,
                batch_id         = batch.batch_id,
                error_message    = batch.failure_reason or "Staging failed.",
                stage_failed_at  = "stage",
                upload_result    = upload_result,
                validation_result= val_result,
            )

        if auto_advance:
            self._workflow.on_staging_ready()

        # ── STAGE 4: Preview ───────────────────────────────────────
        preview_result = self._preview.build_from_batch(
            batch.batch_id,
            workflow_id   = wf_id,
            validation_id = val_result.validation_id,
            upload_id     = upload_result.upload_id,
            currency      = currency,
            preview_limit = preview_limit,
        )

        wf_result = None
        if auto_advance and preview_result.is_ready:
            wf_result = self._workflow.on_preview_ready()

        curr_step = self._workflow.get_current_step()

        return PipelineResult(
            success          = True,
            validation_passed= True,
            staging_ready    = True,
            preview_ready    = preview_result.is_ready,
            workflow_advanced= wf_result.success if wf_result else False,
            upload_id        = upload_result.upload_id,
            validation_id    = val_result.validation_id,
            batch_id         = batch.batch_id,
            preview_id       = preview_result.preview_id,
            workflow_id      = wf_id,
            current_step_id  = curr_step["id"] if curr_step else None,
            workflow_status  = self._workflow.get_status(),
            workflow_complete = self._workflow.is_complete(),
            upload_result    = upload_result,
            validation_result= val_result,
            preview_result   = preview_result,
            workflow_result  = wf_result,
        )

    # ════════════════════════════════════════════════════════════════
    # VARIANCE RUNTIME ORCHESTRATION
    # ════════════════════════════════════════════════════════════════

    def get_variance_tracker(self) -> VarianceWorkflowTracker:
        """
        Return the session-scoped VarianceWorkflowTracker for this workflow.

        The tracker is responsible for:
          - Runtime state tracking      (which phases have completed)
          - Workflow milestone tracking (ordered progress)
          - Audit lifecycle tracking    (timestamped event log)
          - Operational orchestration   (current phase resolution)

        This is the primary orchestration accessor used by
        variance_runtime.py to record milestones after each phase of
        VarianceProcessor.execute() completes.

        Example
        -------
            ctrl    = RuntimeController.for_workflow("variance_runtime")
            tracker = ctrl.get_variance_tracker()
            tracker.record(VarianceMilestone.UPLOAD, metrics={"rows": 1500})
            tracker.record(VarianceMilestone.PARSE,  metrics={"columns": 42})

        Returns
        -------
        VarianceWorkflowTracker — session-persistent tracker instance.
        """
        return VarianceWorkflowTracker.for_workflow(self._workflow_id)

    def record_variance_milestone(
        self,
        milestone: str,
        *,
        metrics: dict | None = None,
    ) -> None:
        """
        Record a variance runtime milestone via the session tracker.

        Convenience wrapper so page renderers can record milestones
        through the controller without holding a direct tracker reference.

        Parameters
        ----------
        milestone : VarianceMilestone constant string.
        metrics   : Optional dict of runtime metrics for the audit log.
        """
        tracker = self.get_variance_tracker()
        tracker.record(milestone, metrics=metrics or {})

    def get_variance_pipeline_status(self) -> dict:
        """
        Return a unified status snapshot for the Variance Runtime.

        Suitable for variance KPI panels, audit timeline, and debug
        inspection. Does not execute any variance processing.

        Returns
        -------
        dict with keys:
            workflow_id, current_phase, progress, completed_milestones,
            audit_log, metrics_by_milestone.
        """
        tracker = self.get_variance_tracker()
        return {
            "workflow_id":           self._workflow_id,
            "current_phase":         tracker.get_current_phase(),
            "progress":              tracker.get_progress(),
            "completed_milestones":  tracker.completed_milestones,
            "audit_log":             tracker.audit_log,
            "metrics_by_milestone":  {
                m: tracker.get_metrics(m)
                for m in VarianceMilestone.ORDERED
            },
        }

    def reset_variance_runtime(self) -> None:
        """
        Reset the variance runtime for this workflow.

        Clears all recorded milestones, audit events, and metrics from
        the session-scoped VarianceWorkflowTracker. Safe to call at any
        point — variance_runtime.py uses this when the user re-uploads.
        """
        tracker = self.get_variance_tracker()
        tracker.reset()

    # ════════════════════════════════════════════════════════════════
    # INDIVIDUAL STAGE RUNNERS  — for fine-grained control
    # ════════════════════════════════════════════════════════════════

    def run_upload_only(
        self,
        *,
        file_bytes:    bytes,
        filename:      str,
        country_code:  str,
        provider_name: str,
        record_type:   str            = "payroll",
        payroll_cycle: Optional[str]  = None,
        company_id:    str            = "",
        uploaded_by:   str            = "",
    ) -> UploadResult:
        """
        Run the upload intake stage only (no validation, no staging).

        Use when you need to inspect raw rows before validation,
        or to build a field-mapping preview before committing.
        """
        return self._upload.ingest(
            file_bytes    = file_bytes,
            filename      = filename,
            workflow_id   = self._workflow_id,
            country_code  = country_code,
            provider_name = provider_name,
            record_type   = record_type,
            payroll_cycle = payroll_cycle,
            company_id    = company_id,
            uploaded_by   = uploaded_by,
        )

    def run_validation_only(
        self,
        upload_result: UploadResult,
        *,
        contract:      Any       = None,
        schema_fields: list[Any] = None,
    ) -> ValidationRuntimeResult:
        """
        Run validation only, given an existing UploadResult.

        Use when upload was run separately via run_upload_only().
        """
        return self._validation.run_from_upload_result(
            upload_result,
            contract      = contract,
            schema_fields = schema_fields,
            workflow_id   = self._workflow_id,
        )

    def run_staging_only(
        self,
        upload_result:  UploadResult,
        val_result:     ValidationRuntimeResult,
        *,
        payroll_cycle:  Optional[str] = None,
        company_id:     str           = "",
        country_code:   str           = "",
    ):
        """
        Run staging only, given existing UploadResult + ValidationRuntimeResult.

        Returns a StagingBatch instance.
        """
        dataset_type_id  = _resolve_dataset_type(self._workflow_id)
        val_summary_dict = val_result.result.to_dict() if val_result.result else {}

        return self._staging.stage_validated_records(
            records            = upload_result.normalized_rows,
            dataset_type_id    = dataset_type_id,
            workflow_id        = self._workflow_id,
            upload_id          = upload_result.upload_id,
            validation_id      = val_result.validation_id,
            validation_summary = val_summary_dict,
            payroll_cycle      = payroll_cycle,
            company_id         = company_id,
            country            = country_code,
        )

    def build_field_mapping_preview(
        self,
        upload_result:    UploadResult,
        required_columns: list[str],
        mapped_columns:   list[str] = None,
    ) -> PreviewRuntimeResult:
        """
        Build a field mapping preview from an UploadResult.

        Used after run_upload_only() to show column mapping before
        committing to validation. Requires no validation run.
        """
        source   = upload_result.column_names
        mapped   = mapped_columns or source
        required = required_columns

        return self._preview.build_field_mapping_preview(
            source,
            mapped,
            required,
            workflow_id = self._workflow_id,
        )

    # ════════════════════════════════════════════════════════════════
    # WORKFLOW CONTROL
    # ════════════════════════════════════════════════════════════════

    def advance_workflow(self) -> WorkflowRuntimeResult:
        """Manually advance the workflow one step (with validator checks)."""
        return self._workflow._advance_milestone("manual_advance")

    def retreat_workflow(self) -> WorkflowRuntimeResult:
        """Move the workflow back one step."""
        return self._workflow.retreat()

    def complete_review(self) -> WorkflowRuntimeResult:
        """Signal that the user has confirmed the review step."""
        return self._workflow.on_review_complete()

    def reset_workflow(self) -> None:
        """Reset the workflow to its initial state."""
        self._workflow.reset()
        self._staging.expire_workflow_batches(self._workflow_id)
        self._preview.clear_all()
        self._workflow_state.reset_workflow(self._workflow_id)
        self._review_runtime.reset_review(self._workflow_id)
        self._approval_runtime.reset_approval(self._workflow_id)

    # ════════════════════════════════════════════════════════════════
    # WORKFLOW STATE — operational lifecycle governance
    # ════════════════════════════════════════════════════════════════

    def get_workflow_state(self) -> WorkflowStateRecord:
        return self._workflow_state.get_state(self._workflow_id)

    def get_current_workflow_state(self) -> str:
        record = self._workflow_state.get_state(self._workflow_id)
        if record is None:
            return "DRAFT"
        state = record.current_state
        if hasattr(state, "name"):
            return state.name
        if hasattr(state, "value"):
            return str(state.value).upper()
        return str(state).upper()

    def transition_workflow_state(
        self,
        target_state:      WorkflowState,
        *,
        updated_by:        Optional[str] = None,
        assigned_to:       Optional[str] = None,
        review_comments:   Optional[str] = None,
        escalation_reason: Optional[str] = None,
        rejection_reason:  Optional[str] = None,
        approval_notes:    Optional[str] = None,
    ) -> WorkflowStateRecord:
        return self._workflow_state.transition_state(
            self._workflow_id,
            target_state,
            updated_by        = updated_by,
            assigned_to       = assigned_to,
            review_comments   = review_comments,
            escalation_reason = escalation_reason,
            rejection_reason  = rejection_reason,
            approval_notes    = approval_notes,
        )

    # ════════════════════════════════════════════════════════════════
    # REVIEW RUNTIME — review coordination wrappers
    # ════════════════════════════════════════════════════════════════

    def get_review_record(self) -> dict:
        record = self._review_runtime.get_review(self._workflow_id)
        return record.to_dict() if record else {}

    def start_review(self, *, updated_by: str = "") -> dict:
        record = self._review_runtime.start_review(
            workflow_id = self._workflow_id,
            updated_by  = updated_by,
        )
        self._workflow_state.transition_state(
            self._workflow_id,
            WorkflowState.UNDER_REVIEW,
            updated_by = updated_by or "review_runtime",
        )
        return record.to_dict()

    def add_review_comment(self, comment: str, *, updated_by: str = "") -> dict:
        record = self._review_runtime.add_comment(
            workflow_id = self._workflow_id,
            comment     = comment,
            updated_by  = updated_by,
        )
        return record.to_dict()

    def escalate_review(self, reason: str, *, updated_by: str = "") -> dict:
        record = self._review_runtime.escalate_review(
            workflow_id = self._workflow_id,
            reason      = reason,
            updated_by  = updated_by,
        )
        return record.to_dict()

    def complete_review(self, *, updated_by: str = "") -> dict:
        record = self._review_runtime.complete_review(
            workflow_id = self._workflow_id,
            updated_by  = updated_by,
        )
        self._workflow_state.transition_state(
            self._workflow_id,
            WorkflowState.APPROVAL_PENDING,
            updated_by = updated_by or "review_runtime",
        )
        return record.to_dict()

    # ════════════════════════════════════════════════════════════════
    # RUNTIME STATE ACCESSORS
    # ════════════════════════════════════════════════════════════════

    def get_pipeline_status(self) -> dict:
        wf_id = self._workflow_id

        staging_summary  = self._staging.get_summary(wf_id)
        preview_metadata = self._preview.get_metadata(wf_id)
        val_summary      = self._validation.get_latest_summary_for_workflow(wf_id)

        upload_records   = self._upload.get_records_for_workflow(wf_id)
        latest_upload    = upload_records[-1].to_dict() if upload_records else None

        wf_badge  = self._workflow.get_status_badge()
        stg_badge = self._staging.get_ui_status_badge(wf_id)
        prv_badge = self._preview.get_status_badge(wf_id)

        op_state_record = self._workflow_state.get_state(wf_id)

        return {
            "workflow_id":        wf_id,
            "workflow_status":    self._workflow.get_status(),
            "workflow_progress":  self._workflow.get_progress(),
            "workflow_badge":     wf_badge,
            "current_step":       self._workflow.get_current_step_id(),
            "is_complete":        self._workflow.is_complete(),
            "is_blocked":         self._workflow.is_blocked(),

            "upload_count":       len(upload_records),
            "latest_upload":      latest_upload,

            "validation_summary": val_summary,
            "validation_passed":  self._validation.workflow_may_advance(wf_id),

            "staging_summary":    staging_summary,
            "staging_badge":      stg_badge,
            "staging_ready":      self._staging.is_preview_ready(wf_id),

            "preview_metadata":   preview_metadata,
            "preview_badge":      prv_badge,
            "preview_ready":      self._preview.is_ready(wf_id),

            "operational_state":  op_state_record.to_dict(),
            "review_record":      self.get_review_record(),
            "approval_record":    self.get_approval_record(),
        }

    def get_ui_steps(self) -> list[dict]:
        """Return step list ready for render_workflow_stepper()."""
        return self._workflow.get_ui_steps()

    def get_upload_dicts(self) -> list[dict]:
        """Return all upload records for the workflow (for preview tables)."""
        return self._upload.get_upload_dicts_for_workflow(self._workflow_id)

    def get_staging_batch_summaries(self) -> list[dict]:
        """Return summary dicts for all staged batches in this workflow."""
        return self._staging.get_ui_batch_summaries(self._workflow_id)

    def get_preview_session(self) -> Optional[dict]:
        """Return the current preview session dict, or None."""
        return self._preview.get_session_for_workflow(self._workflow_id)

    def get_staged_records_page(
        self,
        batch_id: str,
        offset:   int = 0,
        limit:    int = 100,
    ) -> list[dict]:
        """Return a paginated slice of staged records for UI table rendering."""
        return self._staging.get_ui_records_page(batch_id, offset, limit)

    # ════════════════════════════════════════════════════════════════
    # APPROVAL RUNTIME — approval decision governance wrappers
    # ════════════════════════════════════════════════════════════════

    def get_approval_record(self) -> dict:
        record = self._approval_runtime.get_approval(self._workflow_id)
        return record.to_dict() if record else {}

    def approve_workflow(self, *, approved_by: str, note: str = "", updated_by: str = "") -> dict:
        record = self._approval_runtime.approve_workflow(
            workflow_id = self._workflow_id,
            approved_by = approved_by,
            note        = note,
            updated_by  = updated_by,
        )
        self._workflow_state.transition_state(
            self._workflow_id,
            WorkflowState.APPROVED,
            updated_by     = updated_by or approved_by,
            approval_notes = note,
        )
        self._workflow_state.transition_state(
            self._workflow_id,
            WorkflowState.COMPLETED,
            updated_by = updated_by or approved_by,
        )
        return record.to_dict()

    def reject_workflow(self, *, reason: str, updated_by: str = "") -> dict:
        record = self._approval_runtime.reject_workflow(
            workflow_id = self._workflow_id,
            reason      = reason,
            updated_by  = updated_by,
        )
        self._workflow_state.transition_state(
            self._workflow_id,
            WorkflowState.REJECTED,
            updated_by       = updated_by,
            rejection_reason = reason,
        )
        return record.to_dict()

    def request_reupload(self, *, reason: str, updated_by: str = "") -> dict:
        record = self._approval_runtime.request_reupload(
            workflow_id = self._workflow_id,
            reason      = reason,
            updated_by  = updated_by,
        )
        self._workflow_state.transition_state(
            self._workflow_id,
            WorkflowState.REUPLOAD_REQUIRED,
            updated_by = updated_by,
        )
        return record.to_dict()

    def add_approval_note(self, note: str, *, updated_by: str = "") -> dict:
        record = self._approval_runtime.add_approval_note(
            workflow_id = self._workflow_id,
            note        = note,
            updated_by  = updated_by,
        )
        return record.to_dict()

    # ════════════════════════════════════════════════════════════════
    # PHASE 4 — OPERATIONAL ACTION RUNTIME
    # ════════════════════════════════════════════════════════════════

    def execute_action(
        self,
        action:       WorkflowAction,
        *,
        performed_by: str = "operator",
        notes:        str = "",
        reason:       str = "",
    ) -> "ActionResult":
        return self._action_runtime.execute_action(
            workflow_id  = self._workflow_id,
            action       = action,
            performed_by = performed_by,
            notes        = notes,
            reason       = reason,
        )

    def get_available_actions(self) -> list[WorkflowAction]:
        state_record  = self._workflow_state.get_state(self._workflow_id)
        current_state = (
            state_record.current_state.value
            if state_record and state_record.current_state
            else "DRAFT"
        )
        return get_allowed_actions(current_state)

    def get_audit_history(self) -> list[dict]:
        return self._action_audit_runtime.get_audit_history_dicts(
            self._workflow_id,
        )

    # ════════════════════════════════════════════════════════════════
    # SUBSYSTEM PROPERTIES  — for direct runtime access when needed
    # ════════════════════════════════════════════════════════════════

    @property
    def upload(self) -> UploadRuntime:
        return self._upload

    @property
    def validation(self) -> ValidationRuntime:
        return self._validation

    @property
    def staging(self) -> StagingEngine:
        return self._staging

    @property
    def preview(self) -> PreviewRuntime:
        return self._preview

    @property
    def workflow(self) -> WorkflowRuntime:
        return self._workflow

    @property
    def workflow_state(self) -> WorkflowStateRuntime:
        """Direct access to the operational lifecycle runtime."""
        return self._workflow_state

    @property
    def review_runtime(self) -> ReviewRuntime:
        """Direct access to the review coordination runtime."""
        return self._review_runtime

    @property
    def approval_runtime(self) -> ApprovalRuntime:
        """Direct access to the approval decision governance runtime."""
        return self._approval_runtime

    @property
    def action_runtime(self) -> ActionRuntime:
        """Direct access to the operational action orchestration runtime."""
        return self._action_runtime

    @property
    def action_audit_runtime(self) -> ActionAuditRuntime:
        """Direct access to the immutable operational audit log."""
        return self._action_audit_runtime

    @property
    def workflow_id(self) -> str:
        return self._workflow_id


# ════════════════════════════════════════════════════════════════════
# STREAMLIT SESSION INTEGRATION
# ════════════════════════════════════════════════════════════════════

def init_runtime_session() -> None:
    """
    Ensure all runtime session keys are initialized.

    Call once at app startup alongside init_workflow_session(),
    init_validation_session(), init_staging_session(), and
    init_preview_session().
    """
    try:
        import streamlit as st
        from core.workflow.workflow_context import init_workflow_session
        from core.validation.validation_context import init_validation_session
        from core.staging.staging_context import init_staging_session
        from core.preview.preview_context import init_preview_session

        init_workflow_session()
        init_validation_session()
        init_staging_session()
        init_preview_session()

        if "_runtime_upload_stores" not in st.session_state:
            st.session_state["_runtime_upload_stores"] = {}
    except Exception:
        pass


def get_controller_for_workflow(workflow_id: str) -> RuntimeController:
    """
    Return a RuntimeController for the given workflow, reusing the
    session-scoped UploadSessionStore so upload records persist
    across page re-renders.

    This is the recommended way to obtain a controller in Streamlit pages.

    Example
    -------
        from core.orchestration.runtime_controller import get_controller_for_workflow

        ctrl = get_controller_for_workflow("payroll_input_creation")
        result = ctrl.run_upload_pipeline(...)

        # Variance Runtime
        ctrl_v = get_controller_for_workflow("variance_runtime")
        tracker = ctrl_v.get_variance_tracker()
    """
    store = _get_or_create_upload_store(workflow_id)
    return RuntimeController(workflow_id, upload_store=store)


# ════════════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ════════════════════════════════════════════════════════════════════

def _get_or_create_upload_store(workflow_id: str) -> UploadSessionStore:
    try:
        import streamlit as st
        key = "_runtime_upload_stores"
        if key not in st.session_state:
            st.session_state[key] = {}
        stores: dict = st.session_state[key]
        if workflow_id not in stores:
            stores[workflow_id] = UploadSessionStore()
        return stores[workflow_id]
    except Exception:
        return UploadSessionStore()


def _get_or_create_workflow_state_runtime(
    workflow_id: str,
) -> WorkflowStateRuntime:
    try:
        import streamlit as st
        key = f"workflow_state_runtime::{workflow_id}"
        runtime = st.session_state.get(key)
        if runtime is None:
            runtime = WorkflowStateRuntime()
            st.session_state[key] = runtime
        return runtime
    except Exception:
        return WorkflowStateRuntime()


def _get_or_create_review_runtime(
    workflow_id: str,
) -> ReviewRuntime:
    try:
        import streamlit as st
        key = f"review_runtime::{workflow_id}"
        runtime = st.session_state.get(key)
        if runtime is None:
            runtime = ReviewRuntime()
            st.session_state[key] = runtime
        return runtime
    except Exception:
        return ReviewRuntime()


def _get_or_create_approval_runtime(
    workflow_id: str,
) -> ApprovalRuntime:
    try:
        import streamlit as st
        key = f"approval_runtime::{workflow_id}"
        runtime = st.session_state.get(key)
        if runtime is None:
            runtime = ApprovalRuntime()
            st.session_state[key] = runtime
        return runtime
    except Exception:
        return ApprovalRuntime()


def _resolve_dataset_type(workflow_id: str) -> str:
    type_ids = WORKFLOW_STAGING_MAP.get(workflow_id, [])
    return type_ids[0] if type_ids else f"UNKNOWN_TYPE_FOR_{workflow_id.upper()}"


def _get_or_create_action_audit_runtime(
    workflow_id: str,
) -> ActionAuditRuntime:
    try:
        import streamlit as st
        key = f"action_audit_runtime::{workflow_id}"
        runtime = st.session_state.get(key)
        if runtime is None:
            runtime = ActionAuditRuntime()
            st.session_state[key] = runtime
        return runtime
    except Exception:
        return ActionAuditRuntime()


def _get_or_create_action_runtime(
    workflow_id:      str,
    workflow_state:   "WorkflowStateRuntime",
    review_runtime:   "ReviewRuntime",
    approval_runtime: "ApprovalRuntime",
    audit_runtime:    ActionAuditRuntime,
) -> ActionRuntime:
    return ActionRuntime(
        workflow_runtime = workflow_state,
        review_runtime   = review_runtime,
        approval_runtime = approval_runtime,
        audit_runtime    = audit_runtime,
    )