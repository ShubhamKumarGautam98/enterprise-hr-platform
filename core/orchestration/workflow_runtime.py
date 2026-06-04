"""
core/orchestration/workflow_runtime.py
──────────────────────────────────────
Workflow runtime execution layer.

Manages workflow progression, step transitions, and runtime state
across the full operational pipeline. Acts as the orchestration
bridge between pipeline milestones and WorkflowEngine navigation.

State transitions managed here:

    UPLOAD_COMPLETE
        ↓
    VALIDATION_COMPLETE
        ↓
    STAGING_READY
        ↓
    PREVIEW_READY
        ↓
    REVIEW_COMPLETE

Each milestone maps to a WorkflowEngine step advancement.
Validators from ValidationRuntime, StagingEngine, and PreviewRuntime
are registered on the relevant steps to gate advancement.

Integration points
──────────────────
- WorkflowEngine        : step navigation and state persistence
- ValidationRuntime     : provides validation-step validator
- StagingEngine         : provides staging-step validator
- PreviewRuntime        : provides preview-step validator
- WorkflowContext       : session-level state persistence

Design rules
────────────
- NO business calculations.
- NO payroll logic.
- Orchestration routing only.
- WorkflowEngine owns all state mutation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from core.workflow.workflow_engine import WorkflowEngine
from core.workflow.workflow_constants import WorkflowStatus, StepStatus


# ════════════════════════════════════════════════════════════════════
# PIPELINE MILESTONE CONSTANTS
# ════════════════════════════════════════════════════════════════════

class PipelineMilestone:
    """Named orchestration checkpoints within a workflow run."""
    UPLOAD_COMPLETE     = "upload_complete"
    VALIDATION_COMPLETE = "validation_complete"
    STAGING_READY       = "staging_ready"
    PREVIEW_READY       = "preview_ready"
    REVIEW_COMPLETE     = "review_complete"


# ════════════════════════════════════════════════════════════════════
# VARIANCE RUNTIME MILESTONE CONSTANTS
# ════════════════════════════════════════════════════════════════════

class VarianceMilestone:
    """
    Named orchestration checkpoints for the Variance Runtime pipeline.

    The Variance Runtime is an independent operational module — its
    milestones are tracked separately from the upload/validate pipeline.
    Each milestone corresponds to one lifecycle phase of the variance
    execution: upload → parse → calculate → classify → analytics → export.

    These constants are consumed by the VarianceWorkflowTracker and by
    the audit timeline renderer in variance_runtime.py.
    """
    UPLOAD    = "variance_upload"
    PARSE     = "variance_parse"
    CALCULATE = "variance_calculate"
    CLASSIFY  = "variance_classify"
    ANALYTICS = "variance_analytics"
    EXPORT    = "variance_export"

    # Ordered sequence used for progress calculation and stepper rendering
    ORDERED: list[str] = [
        UPLOAD,
        PARSE,
        CALCULATE,
        CLASSIFY,
        ANALYTICS,
        EXPORT,
    ]

    # Human-readable labels for audit timeline and stepper UI
    LABELS: dict[str, str] = {
        UPLOAD:    "Upload",
        PARSE:     "Parse",
        CALCULATE: "Calculate",
        CLASSIFY:  "Classify",
        ANALYTICS: "Analytics",
        EXPORT:    "Export",
    }


# ════════════════════════════════════════════════════════════════════
# WORKFLOW RUNTIME RESULT
# ════════════════════════════════════════════════════════════════════

@dataclass
class WorkflowRuntimeResult:
    """
    Result returned by WorkflowRuntime milestone advancement methods.
    """
    success:         bool
    workflow_id:     str
    milestone:       str
    current_step_id: Optional[str]  = None
    previous_step_id:Optional[str]  = None
    workflow_status: str            = WorkflowStatus.IN_PROGRESS
    is_complete:     bool           = False
    message:         str            = ""

    def to_dict(self) -> dict:
        return {
            "success":          self.success,
            "workflow_id":      self.workflow_id,
            "milestone":        self.milestone,
            "current_step_id":  self.current_step_id,
            "previous_step_id": self.previous_step_id,
            "workflow_status":  self.workflow_status,
            "is_complete":      self.is_complete,
            "message":          self.message,
        }


# ════════════════════════════════════════════════════════════════════
# VARIANCE WORKFLOW TRACKER
# ════════════════════════════════════════════════════════════════════

class VarianceWorkflowTracker:
    """
    Lightweight session-scoped tracker for the Variance Runtime lifecycle.

    The Variance Runtime is a single-user, independent operational module.
    It does NOT use the upload/validate/stage/preview pipeline, and it does
    NOT require multi-user approval workflows. This tracker records which
    milestones have been reached within the current session, providing:

      - Runtime state tracking   (which phases have completed)
      - Workflow milestone tracking  (ordered progress)
      - Audit lifecycle tracking     (timestamped event log)
      - Operational runtime orchestration (current phase resolution)

    Stored in st.session_state under key:
        ``variance_workflow_tracker::{workflow_id}``

    Usage
    -----
        tracker = VarianceWorkflowTracker.for_workflow("variance_runtime")
        tracker.record(VarianceMilestone.UPLOAD)
        tracker.record(VarianceMilestone.PARSE)
        print(tracker.completed_milestones)
        # → ["variance_upload", "variance_parse"]
    """

    def __init__(self, workflow_id: str) -> None:
        self._workflow_id        = workflow_id
        self._completed:  list[str]            = []
        self._audit_log:  list[dict]           = []
        self._metrics:    dict[str, object]    = {}

    # ── Factory ──────────────────────────────────────────────────────

    @classmethod
    def for_workflow(cls, workflow_id: str) -> "VarianceWorkflowTracker":
        """
        Retrieve or create a session-scoped VarianceWorkflowTracker.

        Mirrors the persistence pattern used by all other runtime subsystems
        so the tracker survives Streamlit reruns within the same session.
        """
        try:
            import streamlit as st
            key = f"variance_workflow_tracker::{workflow_id}"
            tracker = st.session_state.get(key)
            if tracker is None:
                tracker = cls(workflow_id)
                st.session_state[key] = tracker
            return tracker
        except Exception:
            return cls(workflow_id)

    # ── Milestone recording ──────────────────────────────────────────

    def record(
        self,
        milestone:  str,
        *,
        metrics:    dict | None = None,
    ) -> None:
        """
        Record a completed milestone and append an audit event.

        Parameters
        ----------
        milestone : VarianceMilestone constant, e.g. VarianceMilestone.UPLOAD.
        metrics   : Optional dict of runtime metrics to attach to the event.
        """
        import datetime

        if milestone not in self._completed:
            self._completed.append(milestone)

        label = VarianceMilestone.LABELS.get(milestone, milestone)
        event = {
            "milestone":    milestone,
            "label":        label,
            "timestamp":    datetime.datetime.utcnow().isoformat() + "Z",
            "workflow_id":  self._workflow_id,
            "metrics":      metrics or {},
        }
        self._audit_log.append(event)

        if metrics:
            self._metrics[milestone] = metrics

    # ── State accessors ──────────────────────────────────────────────

    @property
    def completed_milestones(self) -> list[str]:
        """Ordered list of completed milestone constants."""
        return list(self._completed)

    @property
    def audit_log(self) -> list[dict]:
        """Chronological list of audit event dicts."""
        return list(self._audit_log)

    def get_metrics(self, milestone: str) -> dict:
        """Return stored metrics for a milestone, or empty dict."""
        return dict(self._metrics.get(milestone, {}))

    def is_complete(self, milestone: str) -> bool:
        """Return True if the given milestone has been recorded."""
        return milestone in self._completed

    def get_current_phase(self) -> str | None:
        """
        Return the most recently completed milestone, or None if no
        milestones have been recorded yet.
        """
        return self._completed[-1] if self._completed else None

    def get_progress(self) -> float:
        """
        Return completion percentage (0.0–100.0) across the full
        ordered milestone sequence.
        """
        total = len(VarianceMilestone.ORDERED)
        if total == 0:
            return 0.0
        done = sum(
            1 for m in VarianceMilestone.ORDERED
            if m in self._completed
        )
        return round((done / total) * 100.0, 1)

    def reset(self) -> None:
        """Clear all recorded milestones, audit log, and metrics."""
        self._completed.clear()
        self._audit_log.clear()
        self._metrics.clear()

    @property
    def workflow_id(self) -> str:
        return self._workflow_id


# ════════════════════════════════════════════════════════════════════
# WORKFLOW RUNTIME RESULT
# ════════════════════════════════════════════════════════════════════

# (WorkflowRuntimeResult defined above — no duplication)


# ════════════════════════════════════════════════════════════════════
# WORKFLOW RUNTIME
# ════════════════════════════════════════════════════════════════════

class WorkflowRuntime:
    """
    Manages workflow lifecycle transitions within the operational pipeline.

    Instantiated by RuntimeController. Holds a WorkflowEngine reference
    for a single active workflow instance.

    Exposes milestone-driven advancement:
      - on_upload_complete()     — marks upload step done, advances to validate
      - on_validation_complete() — marks validate step done, advances to staging
      - on_staging_ready()       — marks staging step done, advances to preview
      - on_preview_ready()       — marks preview step done, advances to review
      - on_review_complete()     — completes the workflow

    Step validators can be registered for any step to enforce gating.
    """

    def __init__(self, engine: WorkflowEngine) -> None:
        self._engine = engine

    # ════════════════════════════════════════════════════════════════
    # FACTORY
    # ════════════════════════════════════════════════════════════════

    @classmethod
    def for_workflow(cls, workflow_id: str) -> "WorkflowRuntime":
        """
        Start or resume a workflow and return a WorkflowRuntime instance.

        Delegates to WorkflowEngine.for_workflow().
        """
        engine = WorkflowEngine.for_workflow(workflow_id)
        return cls(engine)

    @classmethod
    def load(cls, workflow_id: str) -> Optional["WorkflowRuntime"]:
        """
        Load an existing workflow without creating it.

        Returns None if no state exists.
        """
        engine = WorkflowEngine.load(workflow_id)
        return cls(engine) if engine else None

    # ════════════════════════════════════════════════════════════════
    # VALIDATOR REGISTRATION
    # ════════════════════════════════════════════════════════════════

    def register_validation_gate(
        self,
        step_id:    str,
        validator,              # ValidationRuntime.build_step_validator() output
    ) -> None:
        """
        Register a validator callable on a workflow step.

        Validators are called by WorkflowEngine.next_step() before
        advancing past the step. If validation fails, advancement is
        blocked and an error message is returned.

        Parameters
        ----------
        step_id   : Step ID to gate (must exist in the workflow definition).
        validator : Callable (WorkflowState) → (bool, str).
        """
        self._engine.register_step_validator(step_id, validator)

    def register_all_pipeline_validators(
        self,
        *,
        validation_runtime=None,
        staging_engine=None,
        preview_runtime=None,
    ) -> None:
        """
        Register all standard pipeline validators in one call.

        Convenience method for RuntimeController to wire all gates
        without calling register_validation_gate() three times.

        Parameters
        ----------
        validation_runtime : ValidationRuntime instance. If provided,
                             registers a gate on the "validate" step.
        staging_engine     : StagingEngine instance. If provided,
                             registers a gate on the "review" step.
        preview_runtime    : PreviewRuntime instance. If provided,
                             registers a gate on the "review" step
                             (stacked with staging gate).
        """
        wf_id = self._engine.workflow_id

        if validation_runtime is not None:
            validate_step = _resolve_step(self._engine, "validate")
            if validate_step:
                self._engine.register_step_validator(
                    validate_step,
                    validation_runtime.build_step_validator(wf_id),
                )

        if staging_engine is not None:
            staging_step = _resolve_step(self._engine, "review")
            if staging_step:
                self._engine.register_step_validator(
                    staging_step,
                    staging_engine.build_step_validator(wf_id),
                )

        if preview_runtime is not None:
            preview_step = _resolve_step(self._engine, "review")
            if preview_step and staging_engine is None:
                # Only register preview gate if staging gate wasn't already set
                self._engine.register_step_validator(
                    preview_step,
                    preview_runtime.build_step_validator(wf_id),
                )

    # ════════════════════════════════════════════════════════════════
    # PIPELINE MILESTONE ADVANCEMENT
    # ════════════════════════════════════════════════════════════════

    def on_upload_complete(self) -> WorkflowRuntimeResult:
        """
        Signal that the upload step is complete.

        Attempts to advance the workflow from the upload step.
        Called by RuntimeController after UploadRuntime.ingest() succeeds.
        """
        return self._advance_milestone(PipelineMilestone.UPLOAD_COMPLETE)

    def on_validation_complete(self) -> WorkflowRuntimeResult:
        """
        Signal that the validation step is complete.

        Attempts to advance from the validate step.
        Called by RuntimeController after ValidationRuntime.run() passes.
        """
        return self._advance_milestone(PipelineMilestone.VALIDATION_COMPLETE)

    def on_staging_ready(self) -> WorkflowRuntimeResult:
        """
        Signal that staging is complete and the batch is preview-ready.

        Attempts to advance from the staging/review step.
        Called by RuntimeController after StagingEngine.stage_validated_records().
        """
        return self._advance_milestone(PipelineMilestone.STAGING_READY)

    def on_preview_ready(self) -> WorkflowRuntimeResult:
        """
        Signal that a preview session has been built and is ready for review.

        Attempts to advance from the preview step.
        Called by RuntimeController after PreviewRuntime.build_from_batch() succeeds.
        """
        return self._advance_milestone(PipelineMilestone.PREVIEW_READY)

    def on_review_complete(self) -> WorkflowRuntimeResult:
        """
        Signal that the review/confirm step is complete.

        Attempts to complete the workflow.
        Called by RuntimeController when the user confirms the review.
        """
        return self._advance_milestone(PipelineMilestone.REVIEW_COMPLETE)

    def retreat(self) -> WorkflowRuntimeResult:
        """
        Move back one step (e.g. for re-upload or re-validation).

        Returns WorkflowRuntimeResult indicating success and new step.
        """
        prev_step = self._engine.get_current_step()
        prev_id   = prev_step["id"] if prev_step else None

        success, message = self._engine.previous_step()
        curr_step = self._engine.get_current_step()

        return WorkflowRuntimeResult(
            success          = success,
            workflow_id      = self._engine.workflow_id,
            milestone        = "retreat",
            current_step_id  = curr_step["id"] if curr_step else None,
            previous_step_id = prev_id,
            workflow_status  = self._engine.get_status(),
            is_complete      = self._engine.is_complete(),
            message          = message,
        )

    def reset(self) -> None:
        """Reset the workflow to its initial state."""
        self._engine.reset_workflow()

    # ════════════════════════════════════════════════════════════════
    # STATE ACCESSORS
    # ════════════════════════════════════════════════════════════════

    def get_current_step(self) -> Optional[dict]:
        """Return the current step definition dict."""
        return self._engine.get_current_step()

    def get_current_step_id(self) -> Optional[str]:
        step = self._engine.get_current_step()
        return step["id"] if step else None

    def get_status(self) -> str:
        """Return the workflow status string."""
        return self._engine.get_status()

    def get_progress(self) -> float:
        """Return completion percentage 0.0–100.0."""
        return self._engine.get_progress()

    def get_ui_steps(self) -> list[dict]:
        """Return step list ready for render_workflow_stepper()."""
        return self._engine.get_ui_steps()

    def get_status_badge(self) -> tuple[str, str]:
        """Return (badge_css_class, status_text)."""
        return self._engine.get_ui_status_badge()

    def can_advance(self) -> bool:
        return self._engine.can_advance()

    def can_retreat(self) -> bool:
        return self._engine.can_retreat()

    def is_complete(self) -> bool:
        return self._engine.is_complete()

    def is_blocked(self) -> bool:
        return self._engine.state.is_blocked

    @property
    def workflow_id(self) -> str:
        return self._engine.workflow_id

    @property
    def engine(self) -> WorkflowEngine:
        """Direct access to the underlying WorkflowEngine."""
        return self._engine

    # ════════════════════════════════════════════════════════════════
    # PERSISTENCE
    # ════════════════════════════════════════════════════════════════

    def save(self) -> None:
        """Explicitly persist current state to session."""
        self._engine.save()

    def stop(self) -> None:
        """Deactivate without clearing state (resume later)."""
        self._engine.stop()

    def clear(self) -> None:
        """Remove all state for this workflow from session."""
        self._engine.clear()

    # ════════════════════════════════════════════════════════════════
    # INTERNAL HELPERS
    # ════════════════════════════════════════════════════════════════

    def _advance_milestone(self, milestone: str) -> WorkflowRuntimeResult:
        """
        Attempt to advance the workflow and return a structured result.

        Captures the step IDs before and after advancement.
        """
        prev_step = self._engine.get_current_step()
        prev_id   = prev_step["id"] if prev_step else None

        success, message = self._engine.next_step()

        curr_step = self._engine.get_current_step()
        curr_id   = curr_step["id"] if curr_step else None

        return WorkflowRuntimeResult(
            success          = success,
            workflow_id      = self._engine.workflow_id,
            milestone        = milestone,
            current_step_id  = curr_id,
            previous_step_id = prev_id,
            workflow_status  = self._engine.get_status(),
            is_complete      = self._engine.is_complete()
                               or message == "completed",
            message          = message,
        )


# ════════════════════════════════════════════════════════════════════
# INTERNAL UTILITIES
# ════════════════════════════════════════════════════════════════════

def _resolve_step(engine: WorkflowEngine, partial_id: str) -> Optional[str]:
    """
    Find the first step whose ID contains partial_id (case-insensitive).

    Used to map generic milestone names ("validate", "review") to
    workflow-specific step IDs without hard-coding every workflow.

    Returns the step ID string, or None if not found.
    """
    from core.workflow.workflow_registry import get_step_ids
    step_ids = get_step_ids(engine.workflow_id)
    partial  = partial_id.lower()
    for sid in step_ids:
        if partial in sid.lower():
            return sid
    return None