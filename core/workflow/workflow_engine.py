"""
core/workflow/workflow_engine.py
─────────────────────────────────
Central workflow orchestration engine.

The WorkflowEngine is the single entry point for all workflow operations.
It connects:
    - WorkflowRegistry   (definitions)
    - WorkflowStateEngine (state mutation)
    - WorkflowController  (navigation API)
    - WorkflowContext     (Streamlit session persistence)

Usage from a page renderer
──────────────────────────
    from core.workflow.workflow_engine import WorkflowEngine

    # Start or resume a workflow
    engine = WorkflowEngine.for_workflow("payroll_input_creation")

    # Navigate
    engine.next_step()
    engine.previous_step()

    # Read state for UI rendering
    ui_steps = engine.get_ui_steps()   # ready for render_workflow_stepper()
    progress  = engine.get_progress()
    status    = engine.get_status()

    # Explicit persistence (auto-saved on each navigation call)
    engine.save()
"""

from __future__ import annotations

from typing import Callable

from core.workflow.workflow_registry import (
    get_workflow_definition,
    get_step_ids,
    get_workflow_steps,
    get_step_index,
)
from core.workflow.workflow_state import WorkflowState, WorkflowStateEngine
from core.workflow.workflow_controller import WorkflowController, StepValidator
from core.workflow.workflow_context import (
    start_workflow,
    save_workflow_state,
    load_workflow_state,
    get_workflow_status,
    clear_workflow,
    stop_workflow,
)
from core.workflow.workflow_constants import (
    WorkflowStatus,
    StepStatus,
    STATUS_BADGE_MAP,
    STEP_ICON_MAP,
)


class WorkflowEngine:
    """
    Orchestrates a single workflow instance.

    Instantiate via WorkflowEngine.for_workflow(workflow_id).
    """

    def __init__(self, workflow_id: str, state: WorkflowState) -> None:
        self._workflow_id = workflow_id
        self._state       = state
        self._controller  = WorkflowController(state)
        self._definition  = get_workflow_definition(workflow_id)

    # ════════════════════════════════════════════════════════════════
    # FACTORY
    # ════════════════════════════════════════════════════════════════

    @classmethod
    def for_workflow(cls, workflow_id: str) -> "WorkflowEngine":
        """
        Start or resume a workflow.

        Looks for existing session state first; creates a fresh
        WorkflowState if none exists.
        """
        defn = get_workflow_definition(workflow_id)
        if defn is None:
            raise ValueError(
                f"WorkflowEngine: unknown workflow '{workflow_id}'. "
                "Register it in workflow_registry.py first."
            )
        state = start_workflow(workflow_id)
        return cls(workflow_id, state)

    @classmethod
    def load(cls, workflow_id: str) -> "WorkflowEngine | None":
        """
        Load an existing workflow state WITHOUT starting/creating it.
        Returns None if no state exists for this workflow.
        """
        state = load_workflow_state(workflow_id)
        if state is None:
            return None
        return cls(workflow_id, state)

    # ════════════════════════════════════════════════════════════════
    # NAVIGATION API  (delegates to controller + auto-saves)
    # ════════════════════════════════════════════════════════════════

    def next_step(self) -> tuple[bool, str]:
        """Advance to next step. Auto-saves state."""
        result = self._controller.next_step()
        self._auto_save()
        return result

    def previous_step(self) -> tuple[bool, str]:
        """Retreat to previous step. Auto-saves state."""
        result = self._controller.previous_step()
        self._auto_save()
        return result

    def complete_step(self, step_id: str | None = None) -> tuple[bool, str]:
        """Mark a step complete without advancing. Auto-saves state."""
        result = self._controller.complete_step(step_id)
        self._auto_save()
        return result

    def block_step(self, step_id: str | None = None) -> None:
        """Block a step and mark workflow BLOCKED. Auto-saves state."""
        self._controller.block_step(step_id)
        self._auto_save()

    def reset_workflow(self) -> None:
        """Reset workflow to initial state. Auto-saves state."""
        self._controller.reset_workflow()
        self._auto_save()

    # ════════════════════════════════════════════════════════════════
    # VALIDATOR REGISTRATION
    # ════════════════════════════════════════════════════════════════

    def register_step_validator(self, step_id: str, validator: StepValidator) -> None:
        """
        Register a validation callable for a step.

        The validator runs before the engine advances past that step.
        Signature: (WorkflowState) -> (is_valid: bool, error_msg: str)
        """
        self._controller.register_validator(step_id, validator)

    # ════════════════════════════════════════════════════════════════
    # UI DATA PROVIDERS
    # ════════════════════════════════════════════════════════════════

    def get_ui_steps(self) -> list[dict]:
        """
        Return a list of step dicts ready for render_workflow_stepper().

        Each dict has: label, description, icon, state
        where 'state' matches stepper CSS classes:
            completed | active | pending | blocked
        """
        registry_steps = get_workflow_steps(self._workflow_id)
        ui_steps = []

        for reg_step in registry_steps:
            step_id = reg_step["id"]
            step_state = self._state.step_states.get(step_id)
            stepper_state = step_state.status if step_state else StepStatus.PENDING

            # Map StepStatus values to stepper-compatible strings
            # (they already match: completed | active | pending | blocked)
            ui_steps.append({
                "label":       reg_step.get("label", step_id),
                "description": reg_step.get("description", ""),
                "icon":        reg_step.get("icon", STEP_ICON_MAP.get(stepper_state, "○")),
                "state":       stepper_state,
            })

        return ui_steps

    def get_ui_status_badge(self) -> tuple[str, str]:
        """
        Return (badge_css_class, status_text) for the workflow status badge.

        Example: ("success", "Completed")
        """
        status = self._state.status
        badge_class = STATUS_BADGE_MAP.get(status, "neutral")
        status_text = status.replace("_", " ").title()
        return badge_class, status_text

    def get_progress(self) -> float:
        """Return completion percentage 0.0–100.0."""
        return self._state.progress_percent

    def get_status(self) -> str:
        return self._state.status

    def get_current_step(self) -> dict | None:
        return self._controller.get_current_step()

    def get_current_step_index(self) -> int:
        return self._controller.get_current_step_index()

    def get_workflow_title(self) -> str:
        return self._definition.get("title", self._workflow_id) if self._definition else self._workflow_id

    def get_workflow_description(self) -> str:
        return self._definition.get("description", "") if self._definition else ""

    def can_advance(self) -> bool:
        return self._controller.can_advance()

    def can_retreat(self) -> bool:
        return self._controller.can_retreat()

    def is_complete(self) -> bool:
        return self._state.is_complete

    def get_state_snapshot(self) -> dict:
        return self._state.to_dict()

    # ════════════════════════════════════════════════════════════════
    # SESSION MANAGEMENT
    # ════════════════════════════════════════════════════════════════

    def save(self) -> None:
        """Explicitly persist state to session."""
        save_workflow_state(self._state)

    def stop(self) -> None:
        """Deactivate this workflow (preserve state for later resume)."""
        self.save()
        stop_workflow()

    def clear(self) -> None:
        """Remove this workflow's state from session entirely."""
        clear_workflow(self._workflow_id)

    # ════════════════════════════════════════════════════════════════
    # INTERNAL
    # ════════════════════════════════════════════════════════════════

    def _auto_save(self) -> None:
        save_workflow_state(self._state)

    @property
    def workflow_id(self) -> str:
        return self._workflow_id

    @property
    def state(self) -> WorkflowState:
        return self._state

    @property
    def controller(self) -> WorkflowController:
        return self._controller


# ════════════════════════════════════════════════════════════════════
# MODULE-LEVEL CONVENIENCE FUNCTIONS
# ════════════════════════════════════════════════════════════════════

def get_workflow_status_for_display(workflow_id: str) -> tuple[str, str]:
    """
    Return (badge_css_class, status_text) for any workflow_id,
    without starting/loading the full engine.

    Used by dashboard/overview widgets to show status at a glance.
    """
    status = get_workflow_status(workflow_id)
    badge_class = STATUS_BADGE_MAP.get(status, "neutral")
    status_text = status.replace("_", " ").title()
    return badge_class, status_text
