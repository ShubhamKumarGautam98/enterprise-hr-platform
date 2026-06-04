"""
core/orchestration/action_audit_runtime.py
───────────────────────────────────────────
Immutable operational action audit runtime.

Tracks every executed action as an immutable historical record.
Provides chronological audit history for compliance, traceability,
and operational accountability.

Design rules
────────────
1. Records are APPEND-ONLY — no mutation of historical events.
2. No UI logic, no Streamlit imports.
3. All datetimes stored as UTC ISO-8601 strings.
4. Each record is a dataclass — serializable to plain dict.
5. The audit log is keyed by workflow_id so it supports multiple
   concurrent workflows within the same session.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Optional


# ════════════════════════════════════════════════════════════════════
# AUDIT RECORD
# ════════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class ActionAuditRecord:
    """
    Immutable record of a single operational action execution.

    Frozen to enforce immutability — audit records must never be
    mutated after creation. They are historical operational truth.

    Fields
    ──────
    workflow_id    : Identifier of the workflow the action was performed on.
    action         : The WorkflowAction string value (e.g. "START_REVIEW").
    performed_by   : User or system agent that executed the action.
    performed_at   : UTC ISO-8601 timestamp of the action.
    previous_state : Workflow state BEFORE the action was executed.
    new_state      : Workflow state AFTER the action was executed.
    notes          : Optional free-text audit notes or rejection reason.
    """

    workflow_id:    str
    action:         str
    performed_by:   str
    performed_at:   str          # UTC ISO-8601
    previous_state: str
    new_state:      str
    notes:          str = ""

    def to_dict(self) -> dict:
        """Serialize to a plain dict suitable for rendering or storage."""
        return asdict(self)

    @property
    def performed_at_label(self) -> str:
        """Human-readable UTC timestamp for display."""
        try:
            dt = datetime.fromisoformat(self.performed_at)
            return dt.strftime("%d %b %Y  %H:%M UTC")
        except Exception:
            return self.performed_at

    @property
    def action_label(self) -> str:
        """Human-readable action label."""
        return self.action.replace("_", " ").title()

    @property
    def transition_label(self) -> str:
        """
        Format the state transition as a readable arrow string.

        Example: "REVIEW_PENDING → UNDER_REVIEW"
        """
        prev = self.previous_state.replace("_", " ").title()
        nxt  = self.new_state.replace("_", " ").title()
        return f"{prev} → {nxt}"


# ════════════════════════════════════════════════════════════════════
# AUDIT RUNTIME
# ════════════════════════════════════════════════════════════════════

class ActionAuditRuntime:
    """
    Append-only operational audit log.

    Maintains an immutable chronological history of all action
    executions, keyed by workflow_id.

    This runtime is the SINGLE source of audit truth.
    No other subsystem may write audit records.

    Session persistence
    ───────────────────
    Persisted in st.session_state via RuntimeController following the
    same pattern as WorkflowStateRuntime and ReviewRuntime.
    The key format is: ``action_audit_runtime::{workflow_id}``
    """

    def __init__(self) -> None:
        # Dict[workflow_id → chronological list of ActionAuditRecord]
        self._audit_log: dict[str, list[ActionAuditRecord]] = {}

    # ────────────────────────────────────────────────────────────────
    # LOG ACTION
    # ────────────────────────────────────────────────────────────────

    def log_action(
        self,
        *,
        workflow_id:    str,
        action:         str,
        performed_by:   str,
        previous_state: str,
        new_state:      str,
        notes:          str = "",
        performed_at:   Optional[str] = None,
    ) -> ActionAuditRecord:
        """
        Append an immutable audit record for a completed action.

        Parameters
        ----------
        workflow_id    : Target workflow identifier.
        action         : WorkflowAction string value.
        performed_by   : User or system agent identifier.
        previous_state : State before the action.
        new_state      : State after the action.
        notes          : Optional audit notes or context.
        performed_at   : Optional UTC ISO-8601 override (defaults to now).

        Returns
        -------
        The newly created ActionAuditRecord.
        """
        timestamp = performed_at or _utc_now()

        record = ActionAuditRecord(
            workflow_id    = workflow_id,
            action         = action,
            performed_by   = performed_by,
            performed_at   = timestamp,
            previous_state = previous_state,
            new_state      = new_state,
            notes          = notes,
        )

        if workflow_id not in self._audit_log:
            self._audit_log[workflow_id] = []

        self._audit_log[workflow_id].append(record)
        return record

    # ────────────────────────────────────────────────────────────────
    # GET AUDIT HISTORY
    # ────────────────────────────────────────────────────────────────

    def get_audit_history(
        self,
        workflow_id: str,
    ) -> list[ActionAuditRecord]:
        """
        Return the complete chronological audit history for a workflow.

        Parameters
        ----------
        workflow_id : Target workflow identifier.

        Returns
        -------
        List of ActionAuditRecord, ordered oldest-first.
        Returns empty list if no records exist.
        """
        return list(self._audit_log.get(workflow_id, []))

    def get_audit_history_dicts(
        self,
        workflow_id: str,
    ) -> list[dict]:
        """
        Return audit history as a list of plain dicts.

        Convenience method for UI components that work with plain dicts.
        """
        return [r.to_dict() for r in self.get_audit_history(workflow_id)]

    def get_latest_record(
        self,
        workflow_id: str,
    ) -> Optional[ActionAuditRecord]:
        """
        Return the most recent audit record, or None if history is empty.
        """
        history = self.get_audit_history(workflow_id)
        return history[-1] if history else None

    def has_action(
        self,
        workflow_id: str,
        action:      str,
    ) -> bool:
        """
        Return True if the given action has ever been executed for this workflow.
        """
        return any(
            r.action == action
            for r in self.get_audit_history(workflow_id)
        )

    def action_count(self, workflow_id: str) -> int:
        """Return the total number of audit records for the workflow."""
        return len(self._audit_log.get(workflow_id, []))


# ════════════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ════════════════════════════════════════════════════════════════════

def _utc_now() -> str:
    """Return the current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat()
