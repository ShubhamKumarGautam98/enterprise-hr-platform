"""
core/workflow/workflow_state.py
────────────────────────────────
Workflow state data model.

Tracks the runtime state of a single active workflow instance.
Pure data — no I/O, no Streamlit coupling, no business logic.

The WorkflowStateEngine produces and mutates WorkflowState objects.
Persistence is handled by workflow_context.py (Streamlit session layer).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from core.workflow.workflow_constants import WorkflowStatus, StepStatus


# ════════════════════════════════════════════════════════════════════
# STEP RUNTIME STATE
# ════════════════════════════════════════════════════════════════════

@dataclass
class StepState:
    """Runtime state of a single workflow step."""
    step_id:      str
    status:       str = StepStatus.PENDING
    entered_at:   datetime | None = None
    completed_at: datetime | None = None
    metadata:     dict = field(default_factory=dict)

    def mark_active(self) -> None:
        self.status = StepStatus.ACTIVE
        self.entered_at = datetime.now(timezone.utc)

    def mark_completed(self) -> None:
        self.status = StepStatus.COMPLETED
        self.completed_at = datetime.now(timezone.utc)

    def mark_blocked(self) -> None:
        self.status = StepStatus.BLOCKED

    def mark_pending(self) -> None:
        self.status = StepStatus.PENDING
        self.entered_at = None
        self.completed_at = None

    def is_completed(self) -> bool:
        return self.status == StepStatus.COMPLETED

    def is_active(self) -> bool:
        return self.status == StepStatus.ACTIVE

    def to_dict(self) -> dict:
        return {
            "step_id":      self.step_id,
            "status":       self.status,
            "entered_at":   self.entered_at.isoformat() if self.entered_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "metadata":     self.metadata,
        }


# ════════════════════════════════════════════════════════════════════
# WORKFLOW STATE
# ════════════════════════════════════════════════════════════════════

@dataclass
class WorkflowState:
    """
    Complete runtime state of a workflow instance.

    Created by WorkflowStateEngine.create() and mutated only through
    WorkflowController. Never mutated directly by UI code.
    """
    workflow_id:      str
    current_step_id:  str
    step_states:      dict[str, StepState] = field(default_factory=dict)
    status:           str = WorkflowStatus.NOT_STARTED
    started_at:       datetime | None = None
    completed_at:     datetime | None = None
    metadata:         dict = field(default_factory=dict)

    # ── Computed properties ──────────────────────────────────────

    @property
    def completed_step_ids(self) -> list[str]:
        return [
            sid for sid, ss in self.step_states.items()
            if ss.is_completed()
        ]

    @property
    def blocked_step_ids(self) -> list[str]:
        return [
            sid for sid, ss in self.step_states.items()
            if ss.status == StepStatus.BLOCKED
        ]

    @property
    def total_steps(self) -> int:
        return len(self.step_states)

    @property
    def completed_count(self) -> int:
        return len(self.completed_step_ids)

    @property
    def progress_percent(self) -> float:
        """Completion percentage 0.0–100.0."""
        if self.total_steps == 0:
            return 0.0
        return round((self.completed_count / self.total_steps) * 100, 1)

    @property
    def is_complete(self) -> bool:
        return self.status == WorkflowStatus.COMPLETED

    @property
    def is_blocked(self) -> bool:
        return self.status == WorkflowStatus.BLOCKED

    # ── State snapshot ───────────────────────────────────────────

    def get_step_state(self, step_id: str) -> StepState | None:
        return self.step_states.get(step_id)

    def to_dict(self) -> dict:
        return {
            "workflow_id":     self.workflow_id,
            "current_step_id": self.current_step_id,
            "status":          self.status,
            "progress_percent": self.progress_percent,
            "completed_steps": self.completed_step_ids,
            "blocked_steps":   self.blocked_step_ids,
            "total_steps":     self.total_steps,
            "completed_count": self.completed_count,
            "started_at":      self.started_at.isoformat() if self.started_at else None,
            "completed_at":    self.completed_at.isoformat() if self.completed_at else None,
            "step_states":     {sid: ss.to_dict() for sid, ss in self.step_states.items()},
            "metadata":        self.metadata,
        }


# ════════════════════════════════════════════════════════════════════
# WORKFLOW STATE ENGINE  — factory + mutation operations
# ════════════════════════════════════════════════════════════════════

class WorkflowStateEngine:
    """
    Produces and mutates WorkflowState objects.

    All state transitions go through this class, never via direct
    attribute access on WorkflowState from outside this module.
    """

    @staticmethod
    def create(workflow_id: str, step_ids: list[str]) -> WorkflowState:
        """
        Instantiate a fresh WorkflowState for the given workflow.

        The first step is set to ACTIVE; all others start as PENDING.
        Workflow status is set to IN_PROGRESS immediately.
        """
        if not step_ids:
            raise ValueError(f"Workflow '{workflow_id}' has no steps.")

        step_states: dict[str, StepState] = {}
        for i, sid in enumerate(step_ids):
            ss = StepState(step_id=sid)
            if i == 0:
                ss.mark_active()
            step_states[sid] = ss

        state = WorkflowState(
            workflow_id=workflow_id,
            current_step_id=step_ids[0],
            step_states=step_states,
            status=WorkflowStatus.IN_PROGRESS,
            started_at=datetime.now(timezone.utc),
        )
        return state

    @staticmethod
    def advance(state: WorkflowState, step_ids: list[str]) -> bool:
        """
        Mark the current step completed and activate the next one.

        Returns True if advanced, False if already on the last step
        (caller should call complete() instead).
        """
        current_idx = step_ids.index(state.current_step_id)

        # Complete current step
        current_ss = state.step_states[state.current_step_id]
        current_ss.mark_completed()

        # Advance to next
        next_idx = current_idx + 1
        if next_idx >= len(step_ids):
            return False  # Signal: no more steps, call complete()

        next_id = step_ids[next_idx]
        state.step_states[next_id].mark_active()
        state.current_step_id = next_id
        return True

    @staticmethod
    def retreat(state: WorkflowState, step_ids: list[str]) -> bool:
        """
        Move back to the previous step, resetting both steps to appropriate states.

        Returns True if retreated, False if already on the first step.
        """
        current_idx = step_ids.index(state.current_step_id)
        if current_idx == 0:
            return False

        # Reset current step to pending
        state.step_states[state.current_step_id].mark_pending()

        # Reactivate previous step
        prev_id = step_ids[current_idx - 1]
        prev_ss = state.step_states[prev_id]
        prev_ss.status = StepStatus.ACTIVE
        prev_ss.completed_at = None
        state.current_step_id = prev_id
        return True

    @staticmethod
    def complete(state: WorkflowState) -> None:
        """Mark the final step and the whole workflow as completed."""
        final_ss = state.step_states.get(state.current_step_id)
        if final_ss:
            final_ss.mark_completed()
        state.status = WorkflowStatus.COMPLETED
        state.completed_at = datetime.now(timezone.utc)

    @staticmethod
    def block(state: WorkflowState, step_id: str | None = None) -> None:
        """Block a specific step (or current step) and mark workflow blocked."""
        target = step_id or state.current_step_id
        ss = state.step_states.get(target)
        if ss:
            ss.mark_blocked()
        state.status = WorkflowStatus.BLOCKED

    @staticmethod
    def reset(state: WorkflowState, step_ids: list[str]) -> None:
        """Reset all steps to initial state, restart from step 0."""
        for i, sid in enumerate(step_ids):
            ss = state.step_states.get(sid)
            if ss is None:
                ss = StepState(step_id=sid)
                state.step_states[sid] = ss
            if i == 0:
                ss.status = StepStatus.ACTIVE
                ss.entered_at = datetime.now(timezone.utc)
                ss.completed_at = None
            else:
                ss.mark_pending()

        state.current_step_id = step_ids[0]
        state.status = WorkflowStatus.IN_PROGRESS
        state.completed_at = None
        state.started_at = datetime.now(timezone.utc)
