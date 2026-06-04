"""
core/workflow/workflow_constants.py
────────────────────────────────────
Centralized workflow status and stage constants.

All workflow state strings are defined here.
Never use bare string literals for workflow statuses in other modules —
import from this file instead.
"""

from __future__ import annotations


# ════════════════════════════════════════════════════════════════════
# WORKFLOW STATUS  — lifecycle state of a workflow instance
# ════════════════════════════════════════════════════════════════════

class WorkflowStatus:
    NOT_STARTED      = "not_started"
    IN_PROGRESS      = "in_progress"
    COMPLETED        = "completed"
    BLOCKED          = "blocked"
    REVIEW_REQUIRED  = "review_required"
    FAILED           = "failed"

    @classmethod
    def all(cls) -> list[str]:
        return [
            cls.NOT_STARTED,
            cls.IN_PROGRESS,
            cls.COMPLETED,
            cls.BLOCKED,
            cls.REVIEW_REQUIRED,
            cls.FAILED,
        ]

    @classmethod
    def is_terminal(cls, status: str) -> bool:
        """Return True if this status ends the workflow lifecycle."""
        return status in (cls.COMPLETED, cls.FAILED)

    @classmethod
    def is_active(cls, status: str) -> bool:
        return status in (cls.IN_PROGRESS, cls.REVIEW_REQUIRED)


# ════════════════════════════════════════════════════════════════════
# STEP STATUS  — lifecycle state of an individual workflow step
# ════════════════════════════════════════════════════════════════════

class StepStatus:
    PENDING    = "pending"
    ACTIVE     = "active"
    COMPLETED  = "completed"
    BLOCKED    = "blocked"
    SKIPPED    = "skipped"

    @classmethod
    def all(cls) -> list[str]:
        return [
            cls.PENDING,
            cls.ACTIVE,
            cls.COMPLETED,
            cls.BLOCKED,
            cls.SKIPPED,
        ]


# ════════════════════════════════════════════════════════════════════
# WORKFLOW EVENTS  — named transitions (reserved for event bus)
# ════════════════════════════════════════════════════════════════════

class WorkflowEvent:
    START       = "workflow.start"
    ADVANCE     = "workflow.advance"
    RETREAT     = "workflow.retreat"
    COMPLETE    = "workflow.complete"
    BLOCK       = "workflow.block"
    RESET       = "workflow.reset"
    FAIL        = "workflow.fail"


# ════════════════════════════════════════════════════════════════════
# UI BADGE MAPPING  — maps WorkflowStatus → badge CSS class
# ════════════════════════════════════════════════════════════════════

STATUS_BADGE_MAP: dict[str, str] = {
    WorkflowStatus.NOT_STARTED:     "neutral",
    WorkflowStatus.IN_PROGRESS:     "info",
    WorkflowStatus.COMPLETED:       "success",
    WorkflowStatus.BLOCKED:         "danger",
    WorkflowStatus.REVIEW_REQUIRED: "warning",
    WorkflowStatus.FAILED:          "danger",
}

STEP_ICON_MAP: dict[str, str] = {
    StepStatus.PENDING:   "○",
    StepStatus.ACTIVE:    "●",
    StepStatus.COMPLETED: "✓",
    StepStatus.BLOCKED:   "✕",
    StepStatus.SKIPPED:   "–",
}
