"""
core/orchestration/workflow_state_runtime.py
─────────────────────────────────────────────
Enterprise Workflow State Engine.

WorkflowStateRuntime is the single authority for all operational
state transitions across the HR Operations Platform.

Architecture
────────────
    UI Layer          → NEVER writes state directly
    RuntimeController → calls WorkflowStateRuntime exclusively
    WorkflowStateRuntime → sole owner of state transitions
    WorkflowStateRecord  → immutable snapshot of current state

State lifecycle
───────────────
    DRAFT
      ↓ upload ingested
    UPLOADED
      ↓ validation passed          ↓ validation failed
    VALIDATED               REUPLOAD_REQUIRED
      ↓                              ↓ re-uploaded
    REVIEW_PENDING          → UPLOADED (restart)
      ↓
    UNDER_REVIEW ←──── ESCALATED
      ↓           ↓
    APPROVED   REJECTED
      ↓              ↓
    COMPLETED  REUPLOAD_REQUIRED

Design rules
────────────
1. All state lives in WorkflowStateRecord — nothing is stored in the runtime itself.
2. transition_state() raises ValueError on illegal transitions — no silent degradation.
3. Runtime contains no UI, no rendering, no Streamlit imports.
4. WorkflowStateRuntime is instantiated once inside RuntimeController.__init__().
5. The controller exposes thin wrappers — all logic stays here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


# ════════════════════════════════════════════════════════════════════
# WORKFLOW STATE ENUM
# ════════════════════════════════════════════════════════════════════

class WorkflowState(str, Enum):
    """
    Exhaustive set of operational lifecycle states for enterprise workflows.

    Each state represents a discrete, auditable position in the workflow
    lifecycle. State values are lowercase strings for serialisation safety.
    """

    DRAFT              = "draft"
    UPLOADED           = "uploaded"
    VALIDATED          = "validated"
    REVIEW_PENDING     = "review_pending"
    UNDER_REVIEW       = "under_review"
    APPROVAL_PENDING   = "approval_pending"
    APPROVED           = "approved"
    REJECTED           = "rejected"
    REUPLOAD_REQUIRED  = "reupload_required"
    ESCALATED          = "escalated"
    COMPLETED          = "completed"

    def label(self) -> str:
        """Human-readable label for UI display."""
        return self.value.replace("_", " ").title()

    def badge_variant(self) -> str:
        """
        Returns the semantic badge variant for this state.

        Maps to the enterprise design system:
            neutral  → grey
            info     → blue
            success  → green
            warning  → amber
            danger   → red
            critical → deep red / orange
        """
        _map = {
            WorkflowState.DRAFT:             "neutral",
            WorkflowState.UPLOADED:          "info",
            WorkflowState.VALIDATED:         "success",
            WorkflowState.REVIEW_PENDING:    "warning",
            WorkflowState.UNDER_REVIEW:      "warning",
            WorkflowState.APPROVAL_PENDING:  "warning",
            WorkflowState.APPROVED:          "success",
            WorkflowState.REJECTED:          "danger",
            WorkflowState.REUPLOAD_REQUIRED: "danger",
            WorkflowState.ESCALATED:         "critical",
            WorkflowState.COMPLETED:         "success",
        }
        return _map[self]


# ════════════════════════════════════════════════════════════════════
# VALID STATE TRANSITIONS
# ════════════════════════════════════════════════════════════════════

VALID_STATE_TRANSITIONS: dict[WorkflowState, set[WorkflowState]] = {

    WorkflowState.DRAFT: {
        WorkflowState.UPLOADED,
    },

    WorkflowState.UPLOADED: {
        WorkflowState.VALIDATED,
        WorkflowState.REUPLOAD_REQUIRED,
    },

    WorkflowState.VALIDATED: {
        WorkflowState.REVIEW_PENDING,
    },

    WorkflowState.REVIEW_PENDING: {
        WorkflowState.UNDER_REVIEW,
        WorkflowState.ESCALATED,
    },

    WorkflowState.UNDER_REVIEW: {
        WorkflowState.APPROVAL_PENDING,
        WorkflowState.REJECTED,
        WorkflowState.REUPLOAD_REQUIRED,
        WorkflowState.ESCALATED,
    },
    
    WorkflowState.APPROVAL_PENDING: {
    WorkflowState.APPROVED,
    WorkflowState.REJECTED,
    WorkflowState.REUPLOAD_REQUIRED,
    },

    WorkflowState.REJECTED: {
        WorkflowState.REUPLOAD_REQUIRED,
    },

    WorkflowState.REUPLOAD_REQUIRED: {
        WorkflowState.UPLOADED,
    },

    WorkflowState.APPROVED: {
        WorkflowState.COMPLETED,
    },

    WorkflowState.ESCALATED: {
        WorkflowState.UNDER_REVIEW,
    },

    WorkflowState.COMPLETED: set(),   # terminal — no exits
}


# ════════════════════════════════════════════════════════════════════
# WORKFLOW STATE RECORD
# ════════════════════════════════════════════════════════════════════

@dataclass
class WorkflowStateRecord:
    """
    Immutable snapshot of the current operational state for one workflow.

    This record is the canonical source of truth returned to all callers.
    It is updated only by WorkflowStateRuntime.transition_state().

    Fields
    ──────
    workflow_id        : Unique identifier for the workflow instance.
    current_state      : Active WorkflowState enum value.
    assigned_to        : User or role currently owning this workflow.
    updated_by         : User or system that made the last state change.
    updated_at         : ISO-8601 UTC timestamp of last transition.
    review_comments    : Reviewer notes added during UNDER_REVIEW.
    escalation_reason  : Reason string populated when ESCALATED.
    rejection_reason   : Reason string populated when REJECTED.
    approval_notes     : Notes added when APPROVED or COMPLETED.
    """

    workflow_id:       str
    current_state:     WorkflowState              = WorkflowState.DRAFT
    assigned_to:       Optional[str]              = None
    updated_by:        Optional[str]              = None
    updated_at:        Optional[str]              = None
    review_comments:   Optional[str]              = None
    escalation_reason: Optional[str]              = None
    rejection_reason:  Optional[str]              = None
    approval_notes:    Optional[str]              = None

    def to_dict(self) -> dict:
        """
        Serialise this record to a plain dict.

        Safe for JSON encoding, Streamlit session storage,
        and API response payloads.
        """
        return {
            "workflow_id":       self.workflow_id,
            "current_state":     self.current_state.value,
            "state_label":       self.current_state.label(),
            "badge_variant":     self.current_state.badge_variant(),
            "assigned_to":       self.assigned_to,
            "updated_by":        self.updated_by,
            "updated_at":        self.updated_at,
            "review_comments":   self.review_comments,
            "escalation_reason": self.escalation_reason,
            "rejection_reason":  self.rejection_reason,
            "approval_notes":    self.approval_notes,
        }


# ════════════════════════════════════════════════════════════════════
# WORKFLOW STATE RUNTIME
# ════════════════════════════════════════════════════════════════════

class WorkflowStateRuntime:
    """
    Central state transition authority for enterprise operational workflows.

    Responsibilities
    ────────────────
    * Own and guard the lifecycle state of every active workflow.
    * Validate every requested transition against VALID_STATE_TRANSITIONS.
    * Reject illegal transitions with a clear ValueError.
    * Maintain a per-workflow registry of WorkflowStateRecords.
    * Expose read-only state access via get_state().

    Usage
    ─────
        # Instantiated once inside RuntimeController.__init__()
        runtime = WorkflowStateRuntime()

        runtime.initialize_workflow("payroll_input_creation")
        runtime.transition_state("payroll_input_creation", WorkflowState.UPLOADED)
        record = runtime.get_state("payroll_input_creation")
    """

    def __init__(self) -> None:
        # Registry: workflow_id → WorkflowStateRecord
        self._registry: dict[str, WorkflowStateRecord] = {}

    # ────────────────────────────────────────────────────────────────
    # INITIALIZATION
    # ────────────────────────────────────────────────────────────────

    def initialize_workflow(
        self,
        workflow_id: str,
        *,
        assigned_to: Optional[str] = None,
        updated_by:  Optional[str] = None,
    ) -> WorkflowStateRecord:
        """
        Register a new workflow in DRAFT state.

        Idempotent: calling this for an already-registered workflow_id
        returns the existing record without resetting it. Use this
        safely on every controller instantiation.

        Parameters
        ──────────
        workflow_id  : Unique workflow identifier.
        assigned_to  : Optional initial owner.
        updated_by   : Optional creator identifier.

        Returns
        ───────
        The initial (or existing) WorkflowStateRecord.
        """
        if workflow_id not in self._registry:
            self._registry[workflow_id] = WorkflowStateRecord(
                workflow_id = workflow_id,
                current_state = WorkflowState.DRAFT,
                assigned_to   = assigned_to,
                updated_by    = updated_by,
                updated_at    = _utc_now(),
            )
        return self._registry[workflow_id]

    # ────────────────────────────────────────────────────────────────
    # STATE ACCESS
    # ────────────────────────────────────────────────────────────────

    def get_state(self, workflow_id: str) -> WorkflowStateRecord:
        """
        Return the current WorkflowStateRecord for the given workflow.

        Raises
        ──────
        KeyError — if workflow_id was never initialized.
        """
        if workflow_id not in self._registry:
            raise KeyError(
                f"WorkflowStateRuntime: workflow '{workflow_id}' has not been "
                f"initialized. Call initialize_workflow() first."
            )
        return self._registry[workflow_id]

    # ────────────────────────────────────────────────────────────────
    # STATE TRANSITION
    # ────────────────────────────────────────────────────────────────

    def transition_state(
        self,
        workflow_id:       str,
        target_state:      WorkflowState,
        *,
        updated_by:        Optional[str] = None,
        assigned_to:       Optional[str] = None,
        review_comments:   Optional[str] = None,
        escalation_reason: Optional[str] = None,
        rejection_reason:  Optional[str] = None,
        approval_notes:    Optional[str] = None,
    ) -> WorkflowStateRecord:
        """
        Transition workflow to target_state, enforcing the governance map.

        This is the only permitted way to change workflow state.
        All callers — including RuntimeController — must go through here.

        Validates that the transition is listed in VALID_STATE_TRANSITIONS.
        Updates the record's metadata atomically.

        Parameters
        ──────────
        workflow_id        : Target workflow.
        target_state       : Desired next WorkflowState.
        updated_by         : User or system actor initiating the transition.
        assigned_to        : Updated owner (if ownership changes on transition).
        review_comments    : Reviewer notes (relevant to UNDER_REVIEW stage).
        escalation_reason  : Reason for ESCALATED transition.
        rejection_reason   : Reason for REJECTED transition.
        approval_notes     : Notes for APPROVED / COMPLETED transition.

        Returns
        ───────
        Updated WorkflowStateRecord after the transition.

        Raises
        ──────
        KeyError   — if workflow_id was never initialized.
        ValueError — if the transition is not permitted by the governance map.
        """
        record = self.get_state(workflow_id)  # raises KeyError if unknown

        current = record.current_state
        allowed = VALID_STATE_TRANSITIONS.get(current, set())

        if target_state not in allowed:
            raise ValueError(
                f"WorkflowStateRuntime: illegal transition "
                f"'{current.value}' → '{target_state.value}' "
                f"for workflow '{workflow_id}'. "
                f"Allowed from '{current.value}': "
                f"{[s.value for s in allowed] or 'none (terminal state)'}."
            )

        # Apply transition atomically
        record.current_state     = target_state
        record.updated_at        = _utc_now()

        # Conditionally update metadata fields
        if updated_by is not None:
            record.updated_by = updated_by

        if assigned_to is not None:
            record.assigned_to = assigned_to

        if review_comments is not None:
            record.review_comments = review_comments

        if escalation_reason is not None:
            record.escalation_reason = escalation_reason

        if rejection_reason is not None:
            record.rejection_reason = rejection_reason

        if approval_notes is not None:
            record.approval_notes = approval_notes

        return record

    # ────────────────────────────────────────────────────────────────
    # RESET
    # ────────────────────────────────────────────────────────────────

    def reset_workflow(
        self,
        workflow_id: str,
    ) -> WorkflowStateRecord:
        """
        Fully reset a workflow's operational lifecycle state back to DRAFT.

        Removes the existing record from the registry and creates a clean
        replacement. All ownership metadata, comments, escalation state,
        and rejection/approval notes are cleared.

        Safe to call whether or not the workflow has been initialized.

        Parameters
        ──────────
        workflow_id : Target workflow to reset.

        Returns
        ───────
        A fresh WorkflowStateRecord in DRAFT state.
        """
        # Remove existing record (if any)
        self._registry.pop(workflow_id, None)

        # Create clean DRAFT record
        fresh = WorkflowStateRecord(
            workflow_id   = workflow_id,
            current_state = WorkflowState.DRAFT,
            updated_at    = _utc_now(),
        )
        self._registry[workflow_id] = fresh
        return fresh


# ════════════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ════════════════════════════════════════════════════════════════════

def _utc_now() -> str:
    """Return current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat()