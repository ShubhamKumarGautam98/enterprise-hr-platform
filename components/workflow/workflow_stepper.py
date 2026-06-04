"""
components/workflow/workflow_stepper.py
────────────────────────────────────────
Reusable horizontal workflow stepper component.

Step states: completed | active | pending | blocked | failed
Returns pure HTML. All CSS in assets/css/workflow.css.

UPDATED (Phase 2 Stabilization):
- render_workflow_stepper_from_engine() now derives step progression
  from WorkflowStateRuntime via get_step_status_map() in
  core.presentation.workflow_state_presenter.
- Validation success NO LONGER marks workflow as completed.
- Stepper progression follows the full enterprise lifecycle:
  DRAFT → UPLOADED → VALIDATED → REVIEW_PENDING → UNDER_REVIEW → APPROVED → COMPLETED
- render_workflow_stepper_from_operational_state() added as the primary
  state-aware rendering path for page renderers that hold an
  operational_state dict from RuntimeController.get_pipeline_status().

UPDATED (Phase 3 Approval Runtime):
- Stepper now supports approval lifecycle (APPROVED → COMPLETED).
- Stepper now supports rejection lifecycle (REJECTED → Review step = failed).
- Stepper now supports reupload lifecycle (REUPLOAD_REQUIRED → Upload step active).
- Workflow is NOT complete until APPROVED or COMPLETED state is reached.
- "failed" step state added to _STATE_ICONS for rejection rendering.

The original static API (render_workflow_stepper) is preserved unchanged
for backward compatibility and static prototype use.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from core.presentation.workflow_state_presenter import (
    build_stepper_steps,
    format_workflow_state_label,
    get_workflow_progression_pct,
)


@dataclass
class WorkflowStep:
    label: str
    state: str = "pending"          # completed | active | pending | blocked
    description: str = ""
    icon: str = ""                  # override icon per step


_STATE_ICONS = {
    "completed": "✓",
    "active":    "●",
    "pending":   "○",
    "blocked":   "✕",
    "failed":    "✕",
}


def _render_step(step: WorkflowStep, index: int, total: int) -> str:
    icon = step.icon or _STATE_ICONS.get(step.state, "○")
    desc_html = (
        f'<div class="stepper-step-desc">{step.description}</div>'
        if step.description
        else ""
    )
    connector_html = (
        '<div class="stepper-connector"></div>' if index < total - 1 else ""
    )

    return f"""
<div class="stepper-step stepper-step-{step.state}">
    <div class="stepper-step-node">
        <div class="stepper-step-circle">{icon}</div>
        {connector_html}
    </div>
    <div class="stepper-step-content">
        <div class="stepper-step-label">{step.label}</div>
        {desc_html}
    </div>
</div>
"""


def render_workflow_stepper(
    steps: list[WorkflowStep | dict],
    *,
    title: str | None = None,
    orientation: str = "horizontal",
) -> str:
    """
    Render a workflow stepper from a static list.

    Parameters
    ----------
    steps       : List of WorkflowStep objects or dicts with same fields.
    title       : Optional heading shown above the stepper.
    orientation : "horizontal" (default) or "vertical".
    """
    normalized: list[WorkflowStep] = []
    for s in steps:
        if isinstance(s, dict):
            normalized.append(WorkflowStep(**{
                k: v for k, v in s.items()
                if k in ("label", "state", "description", "icon")
            }))
        else:
            normalized.append(s)

    total = len(normalized)
    steps_html = "".join(
        _render_step(step, i, total) for i, step in enumerate(normalized)
    )

    title_html = (
        f'<div class="stepper-title">{title}</div>' if title else ""
    )
    orientation_class = (
        "stepper-vertical" if orientation == "vertical" else "stepper-horizontal"
    )

    return f"""
<div class="stepper-wrapper {orientation_class}">
    {title_html}
    <div class="stepper-track">
        {steps_html}
    </div>
</div>
"""


# ════════════════════════════════════════════════════════════════════
# STATE-AWARE RENDERING — primary path for Phase 2+
# ════════════════════════════════════════════════════════════════════

def render_workflow_stepper_from_operational_state(
    current_workflow_state: str,
    *,
    title: str | None = "Workflow Progression",
    orientation: str = "horizontal",
    show_progress: bool = True,
) -> str:
    """
    Render the stepper driven by the current WorkflowStateRuntime state.

    This is the PRIMARY rendering path after Phase 2 stabilization.
    Step progression is derived exclusively from the operational state
    string via get_step_status_map() — no legacy completion flags.

    Parameters
    ----------
    current_workflow_state : Raw state string from
                             operational_state["current_state"],
                             e.g. "REVIEW_PENDING".
    title                  : Optional heading shown above the stepper.
    orientation            : "horizontal" (default) or "vertical".
    show_progress          : Whether to render a progress bar below
                             the stepper.

    Example
    -------
        # In a page renderer:
        operational_state = runtime_status.get("operational_state", {})
        current_state = operational_state.get("current_state", "DRAFT")

        stepper_html = render_workflow_stepper_from_operational_state(
            current_state,
            title="Payroll Input Creation",
        )
    """
    steps = build_stepper_steps(current_workflow_state)

    stepper_html = render_workflow_stepper(
        steps,
        title=title,
        orientation=orientation,
    )

    progress_html = ""
    if show_progress:
        # Delegate to presenter — single authority for progression weights.
        progress_pct = get_workflow_progression_pct(current_workflow_state)

        state_label = format_workflow_state_label(current_workflow_state)
        badge_class = _resolve_badge_class(current_workflow_state)

        progress_html = f"""
<div class="workflow-progress-bar-wrap">
    <div class="workflow-progress-bar-track">
        <div class="workflow-progress-bar-fill" style="width: {progress_pct:.0f}%;"></div>
    </div>
    <div class="workflow-progress-meta">
        <span class="workflow-progress-label">{progress_pct:.0f}% complete</span>
        <span class="badge badge-{badge_class}">{state_label}</span>
    </div>
</div>
"""

    return stepper_html + progress_html


def _resolve_badge_class(state: str) -> str:
    """Map operational state to CSS badge class."""
    _MAP = {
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
    return _MAP.get((state or "DRAFT").upper(), "neutral")


# ════════════════════════════════════════════════════════════════════
# ENGINE-DRIVEN RENDERING
# ════════════════════════════════════════════════════════════════════

def render_workflow_stepper_from_engine(
    engine,
    *,
    orientation: str = "horizontal",
    show_progress: bool = True,
) -> str:
    """
    Render the stepper driven entirely by a WorkflowEngine instance.

    Steps, labels, states and icons are all pulled from the engine —
    no static data required in the calling code.

    NOTE (Phase 2): If an operational_state is available from
    RuntimeController, prefer render_workflow_stepper_from_operational_state()
    to ensure stepper progression reflects WorkflowStateRuntime truth
    rather than WorkflowEngine step tracking.

    Parameters
    ----------
    engine      : WorkflowEngine instance (active workflow).
    orientation : "horizontal" (default) or "vertical".
    show_progress : Whether to render a progress bar below the stepper.
    """
    ui_steps = engine.get_ui_steps()
    title    = engine.get_workflow_title()
    progress = engine.get_progress()
    badge_class, status_text = engine.get_ui_status_badge()

    # Convert engine step dicts → WorkflowStep objects
    steps = [WorkflowStep(**{
        k: v for k, v in s.items()
        if k in ("label", "state", "description", "icon")
    }) for s in ui_steps]

    stepper_html = render_workflow_stepper(
        steps,
        title=title,
        orientation=orientation,
    )

    progress_html = ""
    if show_progress:
        progress_html = f"""
<div class="workflow-progress-bar-wrap">
    <div class="workflow-progress-bar-track">
        <div class="workflow-progress-bar-fill" style="width: {progress}%;"></div>
    </div>
    <div class="workflow-progress-meta">
        <span class="workflow-progress-label">{progress:.0f}% complete</span>
        <span class="badge badge-{badge_class}">{status_text}</span>
    </div>
</div>
"""

    return stepper_html + progress_html