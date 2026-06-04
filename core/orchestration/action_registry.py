"""
core/orchestration/action_registry.py
───────────────────────────────────────
Central governance registry for ALL enterprise operational actions.

This module is the single authority for:

* what actions exist
* what states permit each action
* what label and description each action carries

No UI component may hardcode action availability.
All action resolution must derive from this registry.

Design rules
────────────
1. Pure data — no side effects, no I/O, no imports from runtime layers.
2. WorkflowAction is the canonical enum used across all runtimes and UI.
3. ALLOWED_ACTIONS is keyed by operational state string (uppercase).
4. ActionMetadata provides display labels for UI components.
"""

from __future__ import annotations

from enum import Enum


# ════════════════════════════════════════════════════════════════════
# ACTION ENUM
# ════════════════════════════════════════════════════════════════════

class WorkflowAction(str, Enum):
    """
    Canonical enum of all enterprise operational workflow actions.

    Each value is its own string representation, enabling direct use
    as a dict key, session-state key, and audit record field without
    an extra .value call.
    """

    START_REVIEW       = "START_REVIEW"
    COMPLETE_REVIEW    = "COMPLETE_REVIEW"
    APPROVE_WORKFLOW   = "APPROVE_WORKFLOW"
    REJECT_WORKFLOW    = "REJECT_WORKFLOW"
    REQUEST_REUPLOAD   = "REQUEST_REUPLOAD"
    ESCALATE_REVIEW    = "ESCALATE_REVIEW"
    ADD_REVIEW_COMMENT = "ADD_REVIEW_COMMENT"
    ADD_APPROVAL_NOTE  = "ADD_APPROVAL_NOTE"


# ════════════════════════════════════════════════════════════════════
# ACTION METADATA
# ════════════════════════════════════════════════════════════════════

_ACTION_METADATA: dict[str, dict] = {
    WorkflowAction.START_REVIEW: {
        "label":       "Start Review",
        "description": "Begin operational review of the uploaded payroll data.",
        "variant":     "primary",
        "icon":        "▶",
    },
    WorkflowAction.COMPLETE_REVIEW: {
        "label":       "Complete Review",
        "description": "Mark review as complete and advance to approval.",
        "variant":     "success",
        "icon":        "✓",
    },
    WorkflowAction.APPROVE_WORKFLOW: {
        "label":       "Approve",
        "description": "Approve the workflow and advance to completion.",
        "variant":     "success",
        "icon":        "✓",
    },
    WorkflowAction.REJECT_WORKFLOW: {
        "label":       "Reject",
        "description": "Reject the workflow. Requires a rejection reason.",
        "variant":     "danger",
        "icon":        "✕",
    },
    WorkflowAction.REQUEST_REUPLOAD: {
        "label":       "Request Re-upload",
        "description": "Request operator to re-upload a corrected file.",
        "variant":     "warning",
        "icon":        "↑",
    },
    WorkflowAction.ESCALATE_REVIEW: {
        "label":       "Escalate",
        "description": "Escalate review to senior reviewer.",
        "variant":     "warning",
        "icon":        "⚑",
    },
    WorkflowAction.ADD_REVIEW_COMMENT: {
        "label":       "Add Comment",
        "description": "Add a review comment to the operational record.",
        "variant":     "neutral",
        "icon":        "✎",
    },
    WorkflowAction.ADD_APPROVAL_NOTE: {
        "label":       "Add Note",
        "description": "Add an approval note to the operational record.",
        "variant":     "neutral",
        "icon":        "✎",
    },
}


# ════════════════════════════════════════════════════════════════════
# ALLOWED STATE TRANSITIONS
# ════════════════════════════════════════════════════════════════════

#   Keyed by operational state string.
#   Value is the set of actions permitted while in that state.
#
#   This mapping is the SINGLE governance source for action availability.
#   No component, runtime, or page may deviate from this mapping.

ALLOWED_ACTIONS: dict[str, list[WorkflowAction]] = {
    "DRAFT":             [],
    "UPLOADED":          [],
    "VALIDATED":         [],

    "REVIEW_PENDING": [
        WorkflowAction.START_REVIEW,
    ],

    "UNDER_REVIEW": [
        WorkflowAction.COMPLETE_REVIEW,
        WorkflowAction.ESCALATE_REVIEW,
        WorkflowAction.ADD_REVIEW_COMMENT,
    ],

    "REVIEW_COMPLETED": [],

    "APPROVAL_PENDING": [
        WorkflowAction.APPROVE_WORKFLOW,
        WorkflowAction.REJECT_WORKFLOW,
        WorkflowAction.REQUEST_REUPLOAD,
        WorkflowAction.ADD_APPROVAL_NOTE,
    ],

    "APPROVED": [],   # APPROVE_WORKFLOW transitions directly to COMPLETED

    "COMPLETED":         [],
    "REJECTED":          [],
    "REUPLOAD_REQUIRED": [],
}


# ════════════════════════════════════════════════════════════════════
# PUBLIC API
# ════════════════════════════════════════════════════════════════════

def get_allowed_actions(workflow_state: str) -> list[WorkflowAction]:
    """
    Return the list of actions permitted for the given workflow state.

    Parameters
    ----------
    workflow_state : Uppercase state string, e.g. "REVIEW_PENDING".

    Returns
    -------
    Ordered list of WorkflowAction values. Empty list if no actions
    are permitted in the given state.

    Example
    -------
        get_allowed_actions("REVIEW_PENDING")
        # → [WorkflowAction.START_REVIEW]

        get_allowed_actions("APPROVAL_PENDING")
        # → [APPROVE_WORKFLOW, REJECT_WORKFLOW, REQUEST_REUPLOAD, ADD_APPROVAL_NOTE]
    """
    normalized = (workflow_state or "DRAFT").upper()
    return list(ALLOWED_ACTIONS.get(normalized, []))


def is_action_allowed(workflow_state: str, action: WorkflowAction) -> bool:
    """
    Return True if the given action is permitted in the current state.

    Parameters
    ----------
    workflow_state : Uppercase state string.
    action         : WorkflowAction enum value.

    Returns
    -------
    bool
    """
    return action in get_allowed_actions(workflow_state)


def get_action_metadata(action: WorkflowAction) -> dict:
    """
    Return display metadata for a given action.

    Returns
    -------
    Dict with keys: label, description, variant, icon.
    Falls back to a safe neutral dict if action is unrecognised.
    """
    return _ACTION_METADATA.get(
        action,
        {
            "label":       action.value.replace("_", " ").title(),
            "description": "",
            "variant":     "neutral",
            "icon":        "•",
        },
    )