"""
pages/overview/overview.py
───────────────────────────
Overview page renderer — refactored to use the reusable component system.

Orchestrates components only. No UI logic here.
All CSS classes live in assets/css/cards.css + layout.css + components.css.
"""

from __future__ import annotations

from components.cards.kpi_card import render_kpi_grid

from components.layout.section_header import render_page_header

from components.layout.split_layout import render_two_column

from components.layout.content_container import (
    render_placeholder_container,
    render_content_container,
)

from components.workflow.workflow_stepper import (
    render_workflow_stepper,
    WorkflowStep,
)

from components.feedback.notifications import (
    render_notification_feed,
    NotificationItem,
)


# ── KPI data ────────────────────────────────────────────────────────────────

_KPI_CARDS = [
    {
        "title":          "Total Employees",
        "value":          "12,540",
        "icon":           "👥",
        "delta":          "2.1%",
        "delta_positive": True,
        "subtitle":       "vs. last period",
    },
    {
        "title":          "Payroll Workflows",
        "value":          "84",
        "icon":           "⚙",
        "delta":          "+6",
        "delta_positive": True,
        "subtitle":       "active runs",
    },
    {
        "title":          "Pending Reviews",
        "value":          "18",
        "icon":           "🔍",
        "badge_label":    "Action needed",
        "badge_type":     "warning",
    },
    {
        "title":          "Countries",
        "value":          "2",
        "icon":           "🌐",
        "subtitle":       "US · UK",
    },
]


# ── Workflow stepper data ────────────────────────────────────────────────────

_WORKFLOW_STEPS = [
    WorkflowStep(label="File Upload",      state="completed",  description="2 files validated"),
    WorkflowStep(label="Data Validation",  state="completed",  description="No errors found"),
    WorkflowStep(label="Reconciliation",   state="active",     description="In progress"),
    WorkflowStep(label="Approval",         state="pending",    description="Awaiting sign-off"),
    WorkflowStep(label="Processing",       state="pending",    description="Scheduled"),
]


# ── Notification feed data ───────────────────────────────────────────────────

_NOTIFICATIONS = [
    NotificationItem(
        message="Payroll run #84 is ready for approval.",
        timestamp="2 min ago",
        category="warning",
        actor="System",
        read=False,
    ),
    NotificationItem(
        message="US October payroll file validated successfully.",
        timestamp="15 min ago",
        category="success",
        actor="Upload Agent",
        read=False,
    ),
    NotificationItem(
        message="UK September reconciliation completed.",
        timestamp="1 hr ago",
        category="info",
        actor="Reconciliation Engine",
        read=True,
    ),
    NotificationItem(
        message="3 employee records flagged for manual review.",
        timestamp="3 hrs ago",
        category="danger",
        actor="Validation",
        read=True,
    ),
]


def get_overview_html() -> str:
    # Page header
    header = render_page_header(
        "Operations Overview",
        subtitle="Enterprise payroll operations monitoring workspace",
    )

    # KPI grid
    kpi_grid = render_kpi_grid(_KPI_CARDS)

    # Workflow stepper inside a container
    stepper_html = render_workflow_stepper(
        _WORKFLOW_STEPS,
        title="Active Payroll Run — Progress",
        orientation="horizontal",
    )
    workflow_container = render_placeholder_container(
        title="",
        placeholder_text="",
        size="large",
    ).replace(
        # Replace placeholder body with real stepper
        '<div class="placeholder-box placeholder-large"></div>',
        stepper_html,
    )
    # Simpler: render container directly with stepper as body
    workflow_container = render_content_container(
        stepper_html,
        title="Workflow Operations Workspace",
        subtitle="Current payroll cycle progress",
        size="large",
    )

    # Notifications feed
    notif_feed = render_notification_feed(
        _NOTIFICATIONS,
        title="Insights & Alerts",
        max_items=4,
    )

    # Two-column workspace section
    two_col = render_two_column(workflow_container, notif_feed, ratio="2-1")

    # Operational table placeholder
    table_area = render_placeholder_container(
        "Operational Table Workspace",
        placeholder_text="Placeholder Enterprise Data Table Area",
        size="medium",
    )

    return header + kpi_grid + two_col + table_area


def render_overview_page(ctx: dict | None = None) -> str:
    """
    Router-compatible renderer.
    Accepts optional context dict; returns workspace HTML string.
    """
    return get_overview_html()