"""
pages/singapore/payroll/components/cost_report/cost_kpi_runtime.py
────────────────────────────────────────────────────────────────────
Enterprise KPI Runtime for Cost Report Generation.

Responsibilities
────────────────
- Build KPIItem payloads from CostReportResult analytics
- Render the platform-standard KPI grid via render_kpi_grid()
- Render idle-state KPI grid (before processing)

Rendering only — zero business logic.
"""

from __future__ import annotations

import streamlit as st

from components.cards.kpi_card import render_kpi_grid
from core.business_logic.cost_report.cost_models import CostReportResult
from core.business_logic.cost_report.cost_ui_contracts import KPIItem
from core.business_logic.cost_report.cost_constants import KPI_LABELS


def render_kpi_runtime(result: CostReportResult) -> None:
    """
    Render the live KPI grid from a processed CostReportResult.
    Calls render_kpi_grid() with platform-standard card dicts.
    """
    analytics = result.analytics
    items     = _build_kpi_items(result)
    cards     = [_to_card_dict(item) for item in items]
    st.html(render_kpi_grid(cards))


def render_idle_kpi_runtime() -> None:
    """
    Render placeholder KPI grid before processing runs.
    Matches the idle state convention used by EDB and Payroll Variance runtimes.
    """
    cards = [
        {"title": KPI_LABELS["companies"]["title"],    "value": "—", "icon": KPI_LABELS["companies"]["icon"],    "subtitle": "Awaiting upload"},
        {"title": KPI_LABELS["headcount"]["title"],    "value": "—", "icon": KPI_LABELS["headcount"]["icon"],    "subtitle": "Awaiting processing"},
        {"title": KPI_LABELS["total_cost"]["title"],   "value": "—", "icon": KPI_LABELS["total_cost"]["icon"],   "subtitle": "Awaiting processing"},
        {"title": KPI_LABELS["flags"]["title"],        "value": "—", "icon": KPI_LABELS["flags"]["icon"],        "subtitle": "Awaiting processing"},
        {"title": KPI_LABELS["missing_mpc"]["title"],  "value": "—", "icon": KPI_LABELS["missing_mpc"]["icon"],  "subtitle": "Awaiting processing"},
        {"title": KPI_LABELS["reconciliation"]["title"],"value":"—", "icon": KPI_LABELS["reconciliation"]["icon"],"subtitle": "Awaiting processing"},
        {"title": KPI_LABELS["periods"]["title"],      "value": "—", "icon": KPI_LABELS["periods"]["icon"],      "subtitle": "Awaiting upload"},
        {"title": KPI_LABELS["insights"]["title"],     "value": "—", "icon": KPI_LABELS["insights"]["icon"],     "subtitle": "Awaiting processing"},
    ]
    st.html(render_kpi_grid(cards))


# ── Internal builders ─────────────────────────────────────────────────────────

def _build_kpi_items(result: CostReportResult) -> list[KPIItem]:
    a = result.analytics

    recon_value  = "✅ Balanced" if a.reconciled else "❌ Mismatch"
    recon_status = "ok" if a.reconciled else "error"

    total_insights  = len(result.insights)
    high_insights   = sum(1 for i in result.insights if i.severity == "high")
    insight_status  = "error" if high_insights > 0 else "warn" if total_insights > 0 else "ok"
    insight_value   = (
        f"{total_insights} ({high_insights} high)"
        if total_insights > 0 else "None"
    )

    flag_status = "error" if a.total_flags > 0 else "ok"
    mpc_status  = "error" if a.missing_mpc > 0 else "ok"

    return [
        KPIItem(
            title    = KPI_LABELS["companies"]["title"],
            value    = str(a.total_companies),
            icon     = KPI_LABELS["companies"]["icon"],
            subtitle = f"{a.periods_processed} period(s) processed",
            status   = "neutral",
        ),
        KPIItem(
            title    = KPI_LABELS["headcount"]["title"],
            value    = f"{a.total_headcount:,}",
            icon     = KPI_LABELS["headcount"]["icon"],
            subtitle = "Payroll true head count",
            status   = "neutral",
        ),
        KPIItem(
            title    = KPI_LABELS["total_cost"]["title"],
            value    = f"{a.total_cost:,.2f}",
            icon     = KPI_LABELS["total_cost"]["icon"],
            subtitle = "Gross allocated payroll cost",
            status   = "neutral",
        ),
        KPIItem(
            title    = KPI_LABELS["flags"]["title"],
            value    = str(a.total_flags),
            icon     = KPI_LABELS["flags"]["icon"],
            subtitle = "Cost centre mismatches",
            status   = flag_status,
        ),
        KPIItem(
            title    = KPI_LABELS["missing_mpc"]["title"],
            value    = str(a.missing_mpc),
            icon     = KPI_LABELS["missing_mpc"]["icon"],
            subtitle = "Employees without MPC mapping",
            status   = mpc_status,
        ),
        KPIItem(
            title    = KPI_LABELS["reconciliation"]["title"],
            value    = recon_value,
            icon     = KPI_LABELS["reconciliation"]["icon"],
            subtitle = "NETT WAGES balance",
            status   = recon_status,
        ),
        KPIItem(
            title    = KPI_LABELS["periods"]["title"],
            value    = str(a.periods_processed),
            icon     = KPI_LABELS["periods"]["icon"],
            subtitle = ", ".join(a.period_labels) if a.period_labels else "—",
            status   = "neutral",
        ),
        KPIItem(
            title    = KPI_LABELS["insights"]["title"],
            value    = insight_value,
            icon     = KPI_LABELS["insights"]["icon"],
            subtitle = "Smart review findings",
            status   = insight_status,
        ),
    ]


def _to_card_dict(item: KPIItem) -> dict:
    """Convert KPIItem to the dict shape expected by render_kpi_grid()."""
    return {
        "title":    item.title,
        "value":    item.value,
        "icon":     item.icon,
        "subtitle": item.subtitle,
    }
