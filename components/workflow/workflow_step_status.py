"""
components/workflow/workflow_step_status.py
────────────────────────────────────────────
Runtime-synchronized workflow step status panel.

Renders the right-side step status panel showing each step's
current completion state. All progression is derived exclusively
from WorkflowStateRuntime via workflow_state_presenter.py.

NO legacy validation-complete logic.
NO inline step progression calculation.
ALL step statuses delegated to get_step_status_map().

Design rules
────────────
1. Presentation only — no business logic, no state mutations.
2. Accepts a plain operational state string.
3. Delegates all step status resolution to workflow_state_presenter.
4. Step statuses: completed | active | pending | failed.
5. No imports from runtime or orchestration layers.

UPDATED (Phase 3 Stabilization):
- Fully synchronized with WorkflowStateRuntime.
- Supports approval lifecycle steps (APPROVAL_PENDING, APPROVED, COMPLETED).
- Supports rejection lifecycle (REJECTED → Review & Confirm = failed).
- Supports reupload lifecycle (REUPLOAD_REQUIRED → Upload = active).
- Progress percentage sourced from get_workflow_progression_pct() only.
"""

from __future__ import annotations

from core.presentation.workflow_state_presenter import (
    build_stepper_steps,
    format_workflow_state_label,
    get_badge_variant,
    get_workflow_progression_pct,
    ORDERED_STEPS,
)


# ════════════════════════════════════════════════════════════════════
# STEP STATUS ICONS
# ════════════════════════════════════════════════════════════════════

_STEP_STATUS_ICONS = {
    "completed": "✓",
    "active":    "●",
    "pending":   "○",
    "blocked":   "✕",
    "failed":    "✕",
}

_STEP_STATUS_CSS = {
    "completed": "step-status-completed",
    "active":    "step-status-active",
    "pending":   "step-status-pending",
    "blocked":   "step-status-blocked",
    "failed":    "step-status-failed",
}


# ════════════════════════════════════════════════════════════════════
# MAIN RENDERER
# ════════════════════════════════════════════════════════════════════

def render_workflow_step_status(
    current_workflow_state: str,
    *,
    title: str = "Step Status",
    show_progress: bool = True,
) -> str:
    """
    Render the step status panel synchronized with WorkflowStateRuntime.

    Derives ALL step statuses from get_step_status_map() via
    build_stepper_steps(). No inline progression logic.

    Parameters
    ----------
    current_workflow_state : Raw state string from
                             operational_state["current_state"],
                             e.g. "REVIEW_PENDING".
    title                  : Panel heading.
    show_progress          : Whether to render a progress bar.

    Returns
    -------
    Pure HTML string. CSS lives in assets/css/workflow.css.

    Example
    -------
        # In a page renderer:
        step_status_html = render_workflow_step_status(
            current_workflow_state,
            title="Workflow Steps",
        )

    State → step status mapping (sourced from workflow_state_presenter):
        REVIEW_PENDING   → Upload=completed, Validate=completed,
                           Review=active,    Complete=pending
        APPROVAL_PENDING → Upload=completed, Validate=completed,
                           Review=completed, Complete=active
        COMPLETED        → All steps completed
        REJECTED         → Upload=completed, Validate=completed,
                           Review=failed,    Complete=pending
    """
    steps = build_stepper_steps(current_workflow_state)

    # ── Step rows ─────────────────────────────────────────────────
    step_rows_html = "".join(_render_step_row(s) for s in steps)

    # ── Progress bar (sourced from presenter authority) ───────────
    progress_html = ""
    if show_progress:
        pct         = get_workflow_progression_pct(current_workflow_state)
        state_label = format_workflow_state_label(current_workflow_state)
        badge_var   = get_badge_variant(current_workflow_state)

        progress_html = f"""
<div class="step-status-progress-wrap">
    <div class="step-status-progress-track">
        <div class="step-status-progress-fill" style="width: {pct:.0f}%;"></div>
    </div>
    <div class="step-status-progress-meta">
        <span class="step-status-progress-label">{pct:.0f}% complete</span>
        <span class="badge badge-{badge_var}">{state_label}</span>
    </div>
</div>
"""

    # ── Header ────────────────────────────────────────────────────
    title_html = f'<div class="step-status-title">{title}</div>' if title else ""

    return f"""
<div class="enterprise-card workflow-step-status-panel">
    {title_html}
    <div class="step-status-list">
        {step_rows_html}
    </div>
    {progress_html}
</div>
"""


def _render_step_row(step: dict) -> str:
    """Render a single step status row."""
    label  = step.get("label", "")
    status = step.get("state", "pending")

    icon     = _STEP_STATUS_ICONS.get(status, "○")
    css_cls  = _STEP_STATUS_CSS.get(status, "step-status-pending")

    return f"""
<div class="step-status-row {css_cls}">
    <span class="step-status-icon">{icon}</span>
    <span class="step-status-label">{label}</span>
    <span class="step-status-value">{status.title()}</span>
</div>
"""
