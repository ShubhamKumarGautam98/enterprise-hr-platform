"""
components/workflow/process_flow.py
────────────────────────────────────
Reusable process flow visualiser.

Renders a horizontal pipeline of named stages with directional arrows.
Returns pure HTML. All CSS in assets/css/workflow.css.

UPDATED (Phase 2 Stabilization):
- render_process_flow_from_operational_state() added as the primary
  state-aware rendering path. Derives stage statuses from
  WorkflowStateRuntime via build_process_flow_stages().
- Review & Confirm stage correctly remains ACTIVE until the workflow
  transitions to APPROVED or COMPLETED — it is never auto-completed
  by validation success.
- The original static API (render_process_flow) is preserved unchanged
  for backward compatibility.
- render_process_flow_from_engine() is preserved unchanged for
  engine-driven contexts.

UPDATED (Phase 3 Approval Runtime):
- Process flow is now decision-aware. Stage statuses reflect:
    - Review phase   : active during REVIEW_PENDING / UNDER_REVIEW
    - Approval phase : Review & Confirm active; Complete pending → active → completed
    - Rejection      : Review & Confirm rendered as failed via "failed" stage state
    - Re-upload      : Upload Input Data re-activated on REUPLOAD_REQUIRED
    - Completion     : Complete stage becomes completed on COMPLETED state
- render_process_flow_from_operational_state() is the primary path for all
  Phase 3+ rendering. It delegates to build_process_flow_stages() which now
  includes approval-aware state mappings from workflow_state_presenter.
"""

from __future__ import annotations

from dataclasses import dataclass

from core.presentation.workflow_state_presenter import (
    build_process_flow_stages,
    format_workflow_state_label,
)


@dataclass
class ProcessStage:
    label: str
    state: str = "pending"     # active | completed | pending | blocked
    count: int | None = None   # optional item count bubble
    icon: str = ""


def render_process_flow(
    stages: list[ProcessStage | dict],
    *,
    title: str | None = None,
) -> str:
    """
    Render a horizontal process pipeline with arrows between stages.

    Parameters
    ----------
    stages : Ordered list of ProcessStage objects or dicts.
    title  : Optional heading.
    """
    normalized = [
        ProcessStage(**{k: v for k, v in s.items() if k in ("label", "state", "count", "icon")})
        if isinstance(s, dict) else s
        for s in stages
    ]

    total = len(normalized)
    stages_html_parts = []

    for i, stage in enumerate(normalized):
        count_html = (
            f'<span class="process-stage-count">{stage.count}</span>'
            if stage.count is not None
            else ""
        )
        icon_html = (
            f'<span class="process-stage-icon">{stage.icon}</span>'
            if stage.icon
            else ""
        )
        arrow_html = (
            '<div class="process-stage-arrow">›</div>'
            if i < total - 1
            else ""
        )

        stages_html_parts.append(f"""
<div class="process-stage process-stage-{stage.state}">
    <div class="process-stage-node">
        {icon_html}
        {count_html}
    </div>
    <div class="process-stage-label">{stage.label}</div>
</div>
{arrow_html}
""")

    title_html = f'<div class="placeholder-title">{title}</div>' if title else ""

    return f"""
<div class="enterprise-card process-flow-card">
    {title_html}
    <div class="process-flow-track">
        {"".join(stages_html_parts)}
    </div>
</div>
"""


# ════════════════════════════════════════════════════════════════════
# STATE-AWARE RENDERING — primary path for Phase 2+
# ════════════════════════════════════════════════════════════════════

def render_process_flow_from_operational_state(
    current_workflow_state: str,
    *,
    title: str | None = "Operational Runtime Flow",
) -> str:
    """
    Render the process flow driven by the current WorkflowStateRuntime state.

    This is the PRIMARY rendering path after Phase 2 stabilization.
    Stage statuses are derived exclusively from the operational state
    string via build_process_flow_stages() — no legacy completion flags.

    Review & Confirm remains ACTIVE until the workflow state transitions
    to APPROVED or COMPLETED. It is never collapsed into validation success.

    Parameters
    ----------
    current_workflow_state : Raw state string from
                             operational_state["current_state"],
                             e.g. "REVIEW_PENDING".
    title                  : Optional heading for the flow card.

    Example
    -------
        # In a page renderer:
        operational_state = runtime_status.get("operational_state", {})
        current_state = operational_state.get("current_state", "DRAFT")

        flow_html = render_process_flow_from_operational_state(
            current_state,
            title="Operational Runtime Flow",
        )
    """
    stages = build_process_flow_stages(current_workflow_state)
    return render_process_flow(stages, title=title)


# ════════════════════════════════════════════════════════════════════
# ENGINE-DRIVEN RENDERING
# ════════════════════════════════════════════════════════════════════

def render_process_flow_from_engine(
    engine,
    *,
    title: str | None = None,
) -> str:
    """
    Render process flow pipeline driven entirely by a WorkflowEngine instance.

    Maps engine step states to ProcessStage visual states:
        completed → completed
        active    → active
        pending   → pending
        blocked   → blocked

    NOTE (Phase 2): If an operational_state is available from
    RuntimeController, prefer render_process_flow_from_operational_state()
    to ensure stage statuses reflect WorkflowStateRuntime truth rather
    than WorkflowEngine step tracking.

    Parameters
    ----------
    engine : WorkflowEngine instance.
    title  : Override title; defaults to workflow title from engine.
    """
    ui_steps = engine.get_ui_steps()
    resolved_title = title or engine.get_workflow_title()

    stages = [
        ProcessStage(
            label=s["label"],
            state=s["state"],
            icon=s.get("icon", ""),
        )
        for s in ui_steps
    ]

    return render_process_flow(stages, title=resolved_title)