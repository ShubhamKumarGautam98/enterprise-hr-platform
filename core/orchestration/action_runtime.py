"""
core/orchestration/action_runtime.py
──────────────────────────────────────
Enterprise operational action orchestration engine.

ActionRuntime coordinates governed operational actions across all
workflow runtime subsystems. It is the ONLY layer that may
execute state-changing actions on a workflow.

Architecture
────────────
    ActionRuntime
        │
        ├── validates action via ActionRegistry
        ├── coordinates ReviewRuntime or ApprovalRuntime
        ├── delegates lifecycle transitions to WorkflowStateRuntime
        └── generates audit record via ActionAuditRuntime

Ownership
─────────
ActionRuntime does NOT own lifecycle state.
WorkflowStateRuntime remains the sole lifecycle authority.
ActionRuntime coordinates — it does not govern state directly.

Design rules
────────────
1. No UI logic. No Streamlit imports. No rendering.
2. All action availability derives from action_registry.py.
3. WorkflowStateRuntime is the only caller of transition_state().
4. Audit records are generated for every successful action.
5. Returns a structured ActionResult — never raises to callers.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, TYPE_CHECKING

from core.orchestration.action_registry import (
    WorkflowAction,
    get_allowed_actions,
    is_action_allowed,
)
from core.orchestration.action_audit_runtime import ActionAuditRuntime

if TYPE_CHECKING:
    from core.orchestration.workflow_state_runtime import (
        WorkflowStateRuntime,
        WorkflowState,
    )
    from core.orchestration.review_runtime import ReviewRuntime
    from core.orchestration.approval_runtime import ApprovalRuntime


# ════════════════════════════════════════════════════════════════════
# ACTION RESULT
# ════════════════════════════════════════════════════════════════════

@dataclass
class ActionResult:
    """
    Structured result returned by ActionRuntime.execute_action().

    Fields
    ──────
    success        : Whether the action executed successfully.
    action         : The WorkflowAction that was (or was not) executed.
    previous_state : Workflow state before execution.
    new_state      : Workflow state after execution (same as previous if failed).
    error_message  : Human-readable failure reason (empty on success).
    audit_record   : The generated ActionAuditRecord dict (None if failed).
    """

    success:        bool
    action:         str
    previous_state: str
    new_state:      str
    error_message:  str  = ""
    audit_record:   Optional[dict] = None

    def to_dict(self) -> dict:
        return {
            "success":        self.success,
            "action":         self.action,
            "previous_state": self.previous_state,
            "new_state":      self.new_state,
            "error_message":  self.error_message,
            "audit_record":   self.audit_record,
        }


# ════════════════════════════════════════════════════════════════════
# ACTION RUNTIME
# ════════════════════════════════════════════════════════════════════

class ActionRuntime:
    """
    Operational action orchestration engine.

    Coordinates governed workflow actions across all runtime subsystems.
    This is the SINGLE entry point for action execution — no page or
    component may call runtime subsystems directly to execute actions.

    Instantiation
    ─────────────
    Created by RuntimeController and persisted in session state.
    All subsystem references are injected at construction time.
    """

    def __init__(
        self,
        workflow_runtime,       # WorkflowStateRuntime — lifecycle authority
        review_runtime,         # ReviewRuntime — review coordination
        approval_runtime,       # ApprovalRuntime — approval governance
        audit_runtime,          # ActionAuditRuntime — audit log
    ) -> None:
        self._workflow_state = workflow_runtime
        self._review         = review_runtime
        self._approval       = approval_runtime
        self._audit          = audit_runtime

    # ════════════════════════════════════════════════════════════════
    # EXECUTE ACTION
    # ════════════════════════════════════════════════════════════════

    def execute_action(
        self,
        workflow_id:  str,
        action:       WorkflowAction,
        *,
        performed_by: str  = "operator",
        notes:        str  = "",
        reason:       str  = "",
    ) -> ActionResult:
        """
        Execute a governed operational workflow action.

        Responsibilities
        ────────────────
        1. Resolve current workflow state.
        2. Validate action is permitted in current state.
        3. Coordinate the appropriate runtime subsystem.
        4. Transition workflow lifecycle state.
        5. Generate an immutable audit record.
        6. Return structured ActionResult.

        Parameters
        ----------
        workflow_id  : Target workflow identifier.
        action       : WorkflowAction to execute.
        performed_by : User or system agent executing the action.
        notes        : Optional audit notes.
        reason       : Rejection or re-upload reason (where applicable).

        Returns
        -------
        ActionResult — always returned; inspect .success for routing.
        """

        # ── 1. Resolve current state ──────────────────────────────
        state_record   = self._workflow_state.get_state(workflow_id)
        previous_state = (
            state_record.current_state.value
            if state_record and state_record.current_state
            else "DRAFT"
        )

        # ── 2. Validate action is allowed ─────────────────────────
        if not is_action_allowed(previous_state, action):
            allowed = [a.value for a in get_allowed_actions(previous_state)]
            return ActionResult(
                success        = False,
                action         = action.value,
                previous_state = previous_state,
                new_state      = previous_state,
                error_message  = (
                    f"Action '{action.value}' is not permitted in state "
                    f"'{previous_state}'. "
                    f"Allowed actions: {allowed or 'none'}."
                ),
            )

        # ── 3 + 4. Coordinate runtime and transition state ────────
        new_state = previous_state
        try:
            new_state = self._dispatch(
                workflow_id  = workflow_id,
                action       = action,
                performed_by = performed_by,
                notes        = notes or reason,
                reason       = reason,
            )
        except Exception as exc:
            return ActionResult(
                success        = False,
                action         = action.value,
                previous_state = previous_state,
                new_state      = previous_state,
                error_message  = f"Action execution failed: {exc}",
            )

        # ── 5. Generate audit record ──────────────────────────────
        audit_rec = self._audit.log_action(
            workflow_id    = workflow_id,
            action         = action.value,
            performed_by   = performed_by,
            previous_state = previous_state,
            new_state      = new_state,
            notes          = notes or reason,
        )

        return ActionResult(
            success        = True,
            action         = action.value,
            previous_state = previous_state,
            new_state      = new_state,
            audit_record   = audit_rec.to_dict(),
        )

    # ════════════════════════════════════════════════════════════════
    # INTERNAL DISPATCH
    # ════════════════════════════════════════════════════════════════

    def _dispatch(
        self,
        *,
        workflow_id:  str,
        action:       WorkflowAction,
        performed_by: str,
        notes:        str,
        reason:       str,
    ) -> str:
        """
        Dispatch to the appropriate runtime subsystem and transition state.

        Returns the new workflow state string after the action.
        Raises on any subsystem failure.
        """

        from core.orchestration.workflow_state_runtime import WorkflowState

        if action == WorkflowAction.START_REVIEW:
            self._review.start_review(
                workflow_id = workflow_id,
                updated_by  = performed_by,
            )
            self._workflow_state.transition_state(
                workflow_id,
                WorkflowState.UNDER_REVIEW,
                updated_by = performed_by,
            )
            return WorkflowState.UNDER_REVIEW.value

        elif action == WorkflowAction.COMPLETE_REVIEW:

            # Step 1: Complete review coordination.
            self._review.complete_review(
                workflow_id = workflow_id,
                updated_by  = performed_by,
            )

            # Step 2: Advance workflow into approval lifecycle.
            self._workflow_state.transition_state(
                workflow_id,
                WorkflowState.APPROVAL_PENDING,
                updated_by = performed_by,
            )

            # Step 3: Initialize approval runtime.
            self._approval.initialize_approval(
                workflow_id
            )

            # Step 4: Activate pending approval queue.
            try:

                self._approval.set_pending(
                    workflow_id = workflow_id,
                    approver    = "Payroll Ops SG",
                    updated_by  = performed_by,
                )

            except Exception:

                pass

            return WorkflowState.APPROVAL_PENDING.value

        elif action == WorkflowAction.ESCALATE_REVIEW:
            self._review.escalate_review(
                workflow_id = workflow_id,
                updated_by  = performed_by,
                reason      = reason or notes,
            )
            # Escalation keeps state in UNDER_REVIEW
            return WorkflowState.UNDER_REVIEW.value

        elif action == WorkflowAction.ADD_REVIEW_COMMENT:
            self._review.add_review_comment(
                workflow_id = workflow_id,
                comment     = notes,
                updated_by  = performed_by,
            )
            return WorkflowState.UNDER_REVIEW.value

        elif action == WorkflowAction.APPROVE_WORKFLOW:
            self._approval.approve_workflow(
                workflow_id = workflow_id,
                approved_by = performed_by,
                note        = notes,
                updated_by  = performed_by,
            )
            # APPROVAL_PENDING → APPROVED → COMPLETED (single action).
            self._workflow_state.transition_state(
                workflow_id,
                WorkflowState.APPROVED,
                updated_by = performed_by,
            )
            self._workflow_state.transition_state(
                workflow_id,
                WorkflowState.COMPLETED,
                updated_by = performed_by,
            )
            return WorkflowState.COMPLETED.value

        elif action == WorkflowAction.REJECT_WORKFLOW:
            self._approval.reject_workflow(
                workflow_id = workflow_id,
                reason      = reason or notes,
                updated_by  = performed_by,
            )
            self._workflow_state.transition_state(
                workflow_id,
                WorkflowState.REJECTED,
                updated_by = performed_by,
            )
            return WorkflowState.REJECTED.value

        elif action == WorkflowAction.REQUEST_REUPLOAD:
            self._approval.request_reupload(
                workflow_id = workflow_id,
                reason      = reason or notes,
                updated_by  = performed_by,
            )
            self._workflow_state.transition_state(
                workflow_id,
                WorkflowState.REUPLOAD_REQUIRED,
                updated_by = performed_by,
            )
            return WorkflowState.REUPLOAD_REQUIRED.value

        elif action == WorkflowAction.ADD_APPROVAL_NOTE:
            self._approval.add_approval_note(
                workflow_id = workflow_id,
                note        = notes,
                updated_by  = performed_by,
            )
            # Return the current state unchanged — note doesn't transition state.
            state_record = self._workflow_state.get_state(workflow_id)
            return (
                state_record.current_state.value
                if state_record and state_record.current_state
                else "APPROVAL_PENDING"
            )

        else:
            raise ValueError(f"Unhandled action: {action!r}")

    # ════════════════════════════════════════════════════════════════
    # QUERY
    # ════════════════════════════════════════════════════════════════

    def get_available_actions(
        self,
        workflow_id: str,
    ) -> list[WorkflowAction]:
        """
        Return the list of actions currently available for the workflow.

        Derives entirely from the ActionRegistry — no inline logic.
        """
        state_record = self._workflow_state.get_state(workflow_id)
        current_state = (
            state_record.current_state.value
            if state_record and state_record.current_state
            else "DRAFT"
        )
        return get_allowed_actions(current_state)