"""
components/workflow/workflow_status.py
───────────────────────────────────────
Reusable workflow status summary panel.

Shows a compact list of workflow items with their current status badges.
Returns pure HTML. All CSS in assets/css/workflow.css + cards.css.

UPDATED: Now supports dynamic, engine-driven rendering via
render_workflow_status_from_engine() and render_workflow_status_dashboard().
The original static API (render_workflow_status) is preserved unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class WorkflowStatusItem:
    label: str
    status: str          # success | warning | danger | info | neutral
    status_text: str
    meta: str = ""       # secondary right-aligned text


def render_workflow_status(
    items: list[WorkflowStatusItem | dict],
    *,
    title: str | None = None,
) -> str:
    """
    Render a vertical list of workflow status rows (static API).

    Parameters
    ----------
    items : List of WorkflowStatusItem objects or equivalent dicts.
    title : Optional panel heading.
    """
    normalized = [
        WorkflowStatusItem(**i) if isinstance(i, dict) else i
        for i in items
    ]

    rows_html = "".join(
        f"""
<div class="workflow-status-row">
    <div class="workflow-status-label">{item.label}</div>
    <div class="workflow-status-right">
        {f'<span class="workflow-status-meta">{item.meta}</span>' if item.meta else ""}
        <span class="badge badge-{item.status}">{item.status_text}</span>
    </div>
</div>
"""
        for item in normalized
    )

    title_html = (
        f'<div class="placeholder-title">{title}</div>' if title else ""
    )

    return f"""
<div class="enterprise-card workflow-status-panel">
    {title_html}
    <div class="workflow-status-list">
        {rows_html}
    </div>
</div>
"""


# ════════════════════════════════════════════════════════════════════
# ENGINE-DRIVEN RENDERING
# ════════════════════════════════════════════════════════════════════

def render_workflow_status_from_engine(
    engine,
    *,
    title: str | None = None,
) -> str:
    """
    Render a step-by-step status panel driven by a WorkflowEngine instance.

    Each row shows a workflow step with its current status badge.

    Parameters
    ----------
    engine : WorkflowEngine instance.
    title  : Override title; defaults to workflow title + " — Step Status".
    """
    from core.workflow.workflow_constants import STATUS_BADGE_MAP, StepStatus

    _STEP_BADGE_MAP = {
        StepStatus.PENDING:   "neutral",
        StepStatus.ACTIVE:    "info",
        StepStatus.COMPLETED: "success",
        StepStatus.BLOCKED:   "danger",
        StepStatus.SKIPPED:   "neutral",
    }
    _STEP_TEXT_MAP = {
        StepStatus.PENDING:   "Pending",
        StepStatus.ACTIVE:    "In Progress",
        StepStatus.COMPLETED: "Completed",
        StepStatus.BLOCKED:   "Blocked",
        StepStatus.SKIPPED:   "Skipped",
    }

    ui_steps = engine.get_ui_steps()
    current_step = engine.get_current_step()
    current_idx  = engine.get_current_step_index()
    total        = len(ui_steps)

    items = []
    for i, step in enumerate(ui_steps):
        step_state = step["state"]
        meta = f"Step {i + 1} of {total}"

        items.append(WorkflowStatusItem(
            label=step["label"],
            status=_STEP_BADGE_MAP.get(step_state, "neutral"),
            status_text=_STEP_TEXT_MAP.get(step_state, step_state.title()),
            meta=meta,
        ))

    resolved_title = title or f"{engine.get_workflow_title()} — Step Status"
    return render_workflow_status(items, title=resolved_title)


def render_workflow_status_dashboard(
    workflow_ids: list[str],
    *,
    title: str | None = "Workflow Status Overview",
) -> str:
    """
    Render a multi-workflow status dashboard panel.

    Shows a status row for each workflow_id — no engine required.
    Uses session state to look up current status for each workflow.

    Parameters
    ----------
    workflow_ids : List of workflow IDs to show.
    title        : Panel heading.
    """
    from core.workflow.workflow_engine import get_workflow_status_for_display
    from core.workflow.workflow_registry import get_workflow_definition

    items = []
    for wf_id in workflow_ids:
        defn        = get_workflow_definition(wf_id)
        label       = defn["title"] if defn else wf_id
        badge_class, status_text = get_workflow_status_for_display(wf_id)

        items.append(WorkflowStatusItem(
            label=label,
            status=badge_class,
            status_text=status_text,
        ))

    return render_workflow_status(items, title=title)