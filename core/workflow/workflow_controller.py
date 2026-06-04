"""
core/workflow/workflow_controller.py
─────────────────────────────────────
Reusable workflow controller.

High-level navigation API consumed by UI components and page renderers.
Delegates state mutation to WorkflowStateEngine.
Delegates persistence to WorkflowContext (session layer).

All UI code should interact with WorkflowController — never with
WorkflowState or WorkflowStateEngine directly.

Validation hook
───────────────
Each step-advance call checks an optional validation function before
proceeding. This prepares the architecture for per-step validators
without implementing any business rules here.

    controller.register_validator("upload", my_upload_validator)

Validators are callables:
    def my_validator(state: WorkflowState) -> tuple[bool, str]:
        # returns (is_valid, error_message)
        ...
"""

from __future__ import annotations

from typing import Callable

from core.workflow.workflow_state import WorkflowState, WorkflowStateEngine
from core.workflow.workflow_registry import (
    get_workflow_definition,
    get_step_ids,
    get_step_index,
)
from core.workflow.workflow_constants import WorkflowStatus, StepStatus


# ── Validator type alias ────────────────────────────────────────────────────
StepValidator = Callable[[WorkflowState], tuple[bool, str]]


class WorkflowController:
    """
    Manages the lifecycle of a single active workflow instance.

    Instantiated by WorkflowEngine. One controller per active workflow.
    """

    def __init__(self, state: WorkflowState) -> None:
        self._state = state
        self._step_ids = get_step_ids(state.workflow_id)
        self._validators: dict[str, StepValidator] = {}

    # ════════════════════════════════════════════════════════════════
    # VALIDATOR REGISTRY
    # ════════════════════════════════════════════════════════════════

    def register_validator(self, step_id: str, validator: StepValidator) -> None:
        """
        Attach a validation callable to a step.

        Called BEFORE advancing past that step. If validation fails,
        next_step() returns (False, error_message) without mutating state.
        """
        self._validators[step_id] = validator

    # ════════════════════════════════════════════════════════════════
    # STEP NAVIGATION
    # ════════════════════════════════════════════════════════════════

    def next_step(self) -> tuple[bool, str]:
        """
        Advance to the next workflow step.

        Returns
        -------
        (True, "")             — successfully advanced
        (True, "completed")    — final step completed; workflow is done
        (False, error_msg)     — validation failed or workflow blocked/complete
        """
        if WorkflowStatus.is_terminal(self._state.status):
            return False, "Workflow has already terminated."

        if self._state.is_blocked:
            return False, "Workflow is blocked. Resolve issues before proceeding."

        # Run validator for current step if registered
        current_id = self._state.current_step_id
        if current_id in self._validators:
            valid, message = self._validators[current_id](self._state)
            if not valid:
                return False, message

        # Determine if we're on the last step
        current_idx = get_step_index(self._state.workflow_id, current_id)
        is_last = (current_idx == len(self._step_ids) - 1)

        if is_last:
            WorkflowStateEngine.complete(self._state)
            return True, "completed"
        else:
            WorkflowStateEngine.advance(self._state, self._step_ids)
            return True, ""

    def previous_step(self) -> tuple[bool, str]:
        """
        Move back to the previous step.

        Returns
        -------
        (True, "")          — successfully retreated
        (False, reason)     — already on first step, or workflow is terminal
        """
        if WorkflowStatus.is_terminal(self._state.status):
            return False, "Cannot navigate back — workflow has terminated."

        retreated = WorkflowStateEngine.retreat(self._state, self._step_ids)
        if not retreated:
            return False, "Already at the first step."
        return True, ""

    def complete_step(self, step_id: str | None = None) -> tuple[bool, str]:
        """
        Programmatically mark a specific step (default: current) as completed
        without advancing. Useful for async step completion signals.
        """
        target = step_id or self._state.current_step_id
        ss = self._state.step_states.get(target)
        if ss is None:
            return False, f"Step '{target}' not found in workflow."
        ss.mark_completed()

        # If this was the current step and there is a next one, activate it
        if target == self._state.current_step_id:
            current_idx = get_step_index(self._state.workflow_id, target)
            next_idx = current_idx + 1
            if next_idx < len(self._step_ids):
                next_id = self._step_ids[next_idx]
                self._state.step_states[next_id].mark_active()
                self._state.current_step_id = next_id
            else:
                self._state.status = WorkflowStatus.COMPLETED

        return True, ""

    def block_step(self, step_id: str | None = None) -> None:
        """Block the specified step (or current) and mark workflow BLOCKED."""
        WorkflowStateEngine.block(self._state, step_id)

    def reset_workflow(self) -> None:
        """Reset the entire workflow to its initial state."""
        WorkflowStateEngine.reset(self._state, self._step_ids)

    # ════════════════════════════════════════════════════════════════
    # READ ACCESS
    # ════════════════════════════════════════════════════════════════

    def get_current_step(self) -> dict | None:
        """
        Return the current step definition from the registry.
        Includes id, label, description, icon.
        """
        from core.workflow.workflow_registry import get_step_by_id
        return get_step_by_id(self._state.workflow_id, self._state.current_step_id)

    def get_current_step_index(self) -> int:
        """Return 0-based index of the current step."""
        return get_step_index(self._state.workflow_id, self._state.current_step_id)

    def get_step_count(self) -> int:
        return len(self._step_ids)

    def get_status(self) -> str:
        return self._state.status

    def get_progress_percent(self) -> float:
        return self._state.progress_percent

    def get_state_snapshot(self) -> dict:
        return self._state.to_dict()

    def is_first_step(self) -> bool:
        return self.get_current_step_index() == 0

    def is_last_step(self) -> bool:
        return self.get_current_step_index() == len(self._step_ids) - 1

    def can_advance(self) -> bool:
        return (
            not WorkflowStatus.is_terminal(self._state.status)
            and not self._state.is_blocked
        )

    def can_retreat(self) -> bool:
        return (
            not WorkflowStatus.is_terminal(self._state.status)
            and not self.is_first_step()
        )

    @property
    def state(self) -> WorkflowState:
        """Direct access to state (read-only by convention)."""
        return self._state
