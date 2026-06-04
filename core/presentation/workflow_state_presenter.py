"""
core/presentation/workflow_state_presenter.py
──────────────────────────────────────────────
Centralized operational state presentation layer.

WorkflowStatePresenter is the SINGLE source of all UI projection logic
derived from WorkflowStateRuntime. Every component that needs to render
workflow state — labels, badges, stepper progression, step statuses,
process flow stages, and progression percentages — must use functions
from this module.

NO UI components should contain inline workflow formatting logic.
NO duplicated progression logic is permitted in stepper or process flow
components — they must delegate exclusively to this module.

Operational lifecycle
─────────────────────
DRAFT → UPLOADED → VALIDATED → REVIEW_PENDING → UNDER_REVIEW
      → REVIEW_COMPLETED → APPROVAL_PENDING → APPROVED → COMPLETED

Rejection / re-upload branches:
    UNDER_REVIEW / APPROVAL_PENDING → REJECTED
    UNDER_REVIEW / APPROVAL_PENDING → REUPLOAD_REQUIRED → (restart)

Stepper step mapping
────────────────────
DRAFT              → Upload Input Data  (active)
UPLOADED           → Validate Data      (active)
VALIDATED          → Review & Confirm   (active)
REVIEW_PENDING     → Review & Confirm   (active)
UNDER_REVIEW       → Review & Confirm   (active)
REVIEW_COMPLETED   → Review & Confirm   (completed) / Complete (active)
APPROVAL_PENDING   → Complete           (active)
APPROVED           → Complete           (active)
COMPLETED          → Complete           (completed)
REJECTED           → Review & Confirm   (failed)
REUPLOAD_REQUIRED  → Upload Input Data  (active)

Design rules
────────────
1. All functions are pure — no side effects, no I/O.
2. All functions accept a plain state string (uppercase with underscores).
3. No imports from UI or Streamlit layers.
4. Callers must never inline .replace("_", " ").title() — use format_workflow_state_label().
5. get_workflow_progression_pct() is the single authority for progress bar values.
"""

from __future__ import annotations


# ════════════════════════════════════════════════════════════════════
# CONSTANTS
# ════════════════════════════════════════════════════════════════════

# Canonical stepper step labels — order matters.
STEP_UPLOAD   = "Upload Input Data"
STEP_VALIDATE = "Validate Data"
STEP_REVIEW   = "Review & Confirm"
STEP_COMPLETE = "Complete"

ORDERED_STEPS = [STEP_UPLOAD, STEP_VALIDATE, STEP_REVIEW, STEP_COMPLETE]

# Operational state → active stepper step
_STATE_TO_ACTIVE_STEP: dict[str, str] = {
    "DRAFT":              STEP_UPLOAD,
    "UPLOADED":           STEP_VALIDATE,
    "REUPLOAD_REQUIRED":  STEP_UPLOAD,
    "VALIDATED":          STEP_REVIEW,
    "REVIEW_PENDING":     STEP_REVIEW,
    "UNDER_REVIEW":       STEP_REVIEW,
    "REVIEW_COMPLETED":   STEP_COMPLETE,   # Review done → Complete becomes active
    "APPROVAL_PENDING":   STEP_COMPLETE,
    "APPROVED":           STEP_COMPLETE,
    "COMPLETED":          STEP_COMPLETE,
    # Rejection — review step rendered as failed
    "REJECTED":           STEP_REVIEW,
}

# States where COMPLETE step is fully done (not just active)
_COMPLETED_TERMINAL_STATES = {"COMPLETED"}

# States where the Review step has failed
_REVIEW_FAILED_STATES = {"REJECTED"}

# States where REVIEW step should be marked completed (not active)
# before the Complete step becomes active
_REVIEW_COMPLETED_STATES = {
    "REVIEW_COMPLETED",
    "APPROVAL_PENDING",
    "APPROVED",
    "COMPLETED",
}

# Governance-weight progression percentages per state.
# These are the authoritative values — no component may compute its own.
_STATE_PROGRESSION_PCT: dict[str, float] = {
    "DRAFT":             0.0,
    "UPLOADED":         20.0,
    "VALIDATED":        35.0,
    "REUPLOAD_REQUIRED": 10.0,
    "REVIEW_PENDING":   50.0,
    "UNDER_REVIEW":     65.0,
    "REVIEW_COMPLETED": 75.0,
    "APPROVAL_PENDING": 85.0,
    "APPROVED":         95.0,
    "COMPLETED":       100.0,
    "REJECTED":         65.0,
}

# Badge variant by state — maps to design-system semantic variants
_STATE_BADGE_VARIANTS: dict[str, str] = {
    "DRAFT":             "neutral",
    "UPLOADED":          "info",
    "REUPLOAD_REQUIRED": "danger",
    "VALIDATED":         "info",
    "REVIEW_PENDING":    "warning",
    "UNDER_REVIEW":      "warning",
    "REVIEW_COMPLETED":  "info",
    "APPROVAL_PENDING":  "warning",
    "APPROVED":          "success",
    "COMPLETED":         "success",
    "REJECTED":          "danger",
}


# ════════════════════════════════════════════════════════════════════
# LABEL FORMATTING
# ════════════════════════════════════════════════════════════════════

def format_workflow_state_label(state: str) -> str:
    """
    Format a raw operational state string into a human-readable label.

    Parameters
    ----------
    state : Uppercase operational state string, e.g. "REVIEW_PENDING".

    Returns
    -------
    Title-cased label, e.g. "Review Pending".

    Example
    -------
        format_workflow_state_label("REVIEW_PENDING")
        # → "Review Pending"

        format_workflow_state_label("UNDER_REVIEW")
        # → "Under Review"
    """
    return (
        state
        .replace("_", " ")
        .title()
    )


# ════════════════════════════════════════════════════════════════════
# STEPPER PROGRESSION MAPPER
# ════════════════════════════════════════════════════════════════════

def get_workflow_stepper_state(state: str) -> str:
    """
    Map an operational state string to the currently active stepper step label.

    Parameters
    ----------
    state : Uppercase operational state string, e.g. "REVIEW_PENDING".

    Returns
    -------
    One of the canonical ORDERED_STEPS labels.

    Example
    -------
        get_workflow_stepper_state("REVIEW_PENDING")
        # → "Review & Confirm"

        get_workflow_stepper_state("VALIDATED")
        # → "Review & Confirm"

        get_workflow_stepper_state("DRAFT")
        # → "Upload Input Data"
    """
    normalized = (state or "DRAFT").upper()
    return _STATE_TO_ACTIVE_STEP.get(normalized, STEP_UPLOAD)


# ════════════════════════════════════════════════════════════════════
# STEP STATUS MAPPER
# ════════════════════════════════════════════════════════════════════

def get_step_status_map(state: str) -> dict[str, str]:
    """
    Return a status dict for every stepper step, derived from the
    current operational state.

    Possible statuses: "completed" | "active" | "pending" | "failed"

    Parameters
    ----------
    state : Uppercase operational state string.

    Returns
    -------
    Dict keyed by step label, value is status string.

    Example
    -------
        get_step_status_map("REVIEW_PENDING")
        # → {
        #     "Upload Input Data": "completed",
        #     "Validate Data":     "completed",
        #     "Review & Confirm":  "active",
        #     "Complete":          "pending",
        #   }

        get_step_status_map("APPROVAL_PENDING")
        # → {
        #     "Upload Input Data": "completed",
        #     "Validate Data":     "completed",
        #     "Review & Confirm":  "completed",
        #     "Complete":          "active",
        #   }

        get_step_status_map("COMPLETED")
        # → {
        #     "Upload Input Data": "completed",
        #     "Validate Data":     "completed",
        #     "Review & Confirm":  "completed",
        #     "Complete":          "completed",
        #   }
    """
    normalized = (state or "DRAFT").upper()
    active_step = _STATE_TO_ACTIVE_STEP.get(normalized, STEP_UPLOAD)
    is_terminal        = normalized in _COMPLETED_TERMINAL_STATES
    is_rejected        = normalized in _REVIEW_FAILED_STATES
    review_is_complete = normalized in _REVIEW_COMPLETED_STATES

    active_index = ORDERED_STEPS.index(active_step)

    result: dict[str, str] = {}
    for i, step in enumerate(ORDERED_STEPS):
        if i < active_index:
            # Steps before the active step are always completed —
            # EXCEPT when the state means review is done and Complete
            # is now active: in that case Review also becomes completed.
            result[step] = "completed"
        elif i == active_index:
            if is_terminal:
                result[step] = "completed"
            elif is_rejected and step == STEP_REVIEW:
                result[step] = "failed"
            elif review_is_complete and step == STEP_REVIEW:
                # Review step itself is completed; Complete is the active step
                result[step] = "completed"
            else:
                result[step] = "active"
        else:
            result[step] = "pending"

    return result


# ════════════════════════════════════════════════════════════════════
# STEPPER STEP LIST BUILDER
# ════════════════════════════════════════════════════════════════════

def build_stepper_steps(state: str) -> list[dict]:
    """
    Build a ready-to-render list of step dicts for render_workflow_stepper().

    Each dict contains: label, state (completed | active | pending).

    Parameters
    ----------
    state : Uppercase operational state string.

    Returns
    -------
    List of step dicts ordered by workflow progression.

    Example
    -------
        build_stepper_steps("REVIEW_PENDING")
        # → [
        #     {"label": "Upload Input Data", "state": "completed"},
        #     {"label": "Validate Data",     "state": "completed"},
        #     {"label": "Review & Confirm",  "state": "active"},
        #     {"label": "Complete",          "state": "pending"},
        #   ]
    """
    status_map = get_step_status_map(state)
    return [
        {"label": step, "state": status_map[step]}
        for step in ORDERED_STEPS
    ]


# ════════════════════════════════════════════════════════════════════
# PROCESS FLOW STAGE BUILDER
# ════════════════════════════════════════════════════════════════════

def build_process_flow_stages(state: str) -> list[dict]:
    """
    Build a ready-to-render list of stage dicts for render_process_flow().

    Mirrors build_stepper_steps() but returns stage dicts suitable
    for ProcessStage construction.

    Parameters
    ----------
    state : Uppercase operational state string.

    Returns
    -------
    List of stage dicts: {"label": str, "state": str}
    """
    return build_stepper_steps(state)


# ════════════════════════════════════════════════════════════════════
# BADGE VARIANT RESOLVER
# ════════════════════════════════════════════════════════════════════

def get_badge_variant(state: str) -> str:
    """
    Return the design-system badge variant for a given operational state.

    Parameters
    ----------
    state : Uppercase operational state string.

    Returns
    -------
    Badge variant string: "neutral" | "info" | "warning" | "success" | "danger"

    Example
    -------
        get_badge_variant("REVIEW_PENDING")
        # → "warning"

        get_badge_variant("APPROVED")
        # → "success"
    """
    normalized = (state or "DRAFT").upper()
    return _STATE_BADGE_VARIANTS.get(normalized, "neutral")


# ════════════════════════════════════════════════════════════════════
# OPERATIONAL STATE PROJECTION
# ════════════════════════════════════════════════════════════════════

def project_operational_state(operational_state: dict) -> dict:
    """
    Project an operational_state dict (from WorkflowStateRecord.to_dict())
    into a fully resolved presentation dict.

    Suitable for passing to KPI cards, status panels, and any component
    that needs both raw state and formatted labels in one place.

    Parameters
    ----------
    operational_state : Dict produced by WorkflowStateRecord.to_dict().
                        Must contain at least "current_state".

    Returns
    -------
    Dict with keys:
        current_state   : raw state string
        state_label     : human-readable formatted label
        badge_variant   : design-system semantic variant
        active_step     : currently active stepper step label
        step_status_map : full step → status mapping
        stepper_steps   : ready-to-render step list

    Example
    -------
        op = {"current_state": "REVIEW_PENDING", ...}
        proj = project_operational_state(op)
        proj["state_label"]   # → "Review Pending"
        proj["badge_variant"] # → "warning"
        proj["active_step"]   # → "Review & Confirm"
    """
    raw_state = operational_state.get("current_state", "DRAFT")

    return {
        **operational_state,
        "state_label":      format_workflow_state_label(raw_state),
        "badge_variant":    get_badge_variant(raw_state),
        "active_step":      get_workflow_stepper_state(raw_state),
        "step_status_map":  get_step_status_map(raw_state),
        "stepper_steps":    build_stepper_steps(raw_state),
        "progression_pct":  get_workflow_progression_pct(raw_state),
    }


# ════════════════════════════════════════════════════════════════════
# PROGRESSION PERCENTAGE
# ════════════════════════════════════════════════════════════════════

def get_workflow_progression_pct(state: str) -> float:
    """
    Return the governance-weighted progression percentage for a state.

    This is the SINGLE authority for progress bar values.
    No component may compute its own percentage — all must call this.

    Progression weights:
        DRAFT             →   0%
        UPLOADED          →  20%
        VALIDATED         →  35%
        REUPLOAD_REQUIRED →  10%
        REVIEW_PENDING    →  50%
        UNDER_REVIEW      →  65%
        REVIEW_COMPLETED  →  75%
        APPROVAL_PENDING  →  85%
        APPROVED          →  95%
        COMPLETED         → 100%
        REJECTED          →  65%

    Parameters
    ----------
    state : Uppercase operational state string.

    Returns
    -------
    Float between 0.0 and 100.0.

    Example
    -------
        get_workflow_progression_pct("APPROVAL_PENDING")
        # → 85.0

        get_workflow_progression_pct("COMPLETED")
        # → 100.0
    """
    normalized = (state or "DRAFT").upper()
    return _STATE_PROGRESSION_PCT.get(normalized, 0.0)