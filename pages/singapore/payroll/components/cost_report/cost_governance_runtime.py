"""
pages/singapore/payroll/components/cost_report/cost_governance_runtime.py
──────────────────────────────────────────────────────────────────────────
Enterprise Governance Runtime for Cost Report Generation.

Responsibilities
────────────────
- Render workflow state pill
- Render validation blocker / critical / warning alerts
- Render reconciliation status
- Render approval readiness indicator

Rendering only.  All governance logic in CostGovernanceEngine.
Visual pattern matches EDB and Payroll Variance governance containers exactly.

CHANGES (UI stabilisation only — zero logic changes)
──────────────────────────────────────────────────────
- All body text raised to #334155 / #0f172a — no more low-contrast grays
- Governance alert cards: white background, solid 1px border, left severity stripe
- Severity stripe colors: error=#ef4444, warning=#f59e0b, info=#3b82f6
- Removed all opacity < 1 and rgba() with alpha < 0.8 from inline styles
- action text color raised from muted to #475569
"""

from __future__ import annotations

import streamlit as st

from components.layout.content_container import render_content_container
from core.business_logic.cost_report.cost_models import CostReportResult
from core.business_logic.cost_report.cost_governance import CostGovernanceEngine
from core.business_logic.cost_report.cost_ui_contracts import GovernanceAlert, GovernanceSummary
from core.business_logic.cost_report.cost_constants import SEVERITY_COLORS


_gov_engine = CostGovernanceEngine()


def render_governance_runtime(result: CostReportResult) -> None:
    """
    Render the full governance runtime panel.

    Sequence
    ────────
    1. Workflow state pill
    2. Validation issues (blockers → criticals → warnings)
    3. Reconciliation alerts
    4. Review condition alerts (high/medium insights)
    5. Approval readiness
    """
    summary = _gov_engine.build_governance_summary(result)

    # ── Workflow state ─────────────────────────────────────────────────────────
    st.html(render_content_container(
        _workflow_state_html(summary),
        title    = "Workflow State",
        subtitle = "Enterprise operational lifecycle",
    ))

    # ── Validation governance ──────────────────────────────────────────────────
    val_alerts   = _gov_engine.build_validation_alerts(result.validation_result)
    recon_alerts = _gov_engine.detect_reconciliation_failures(result.nett_recon_df)
    rev_alerts   = _gov_engine.detect_review_conditions(result.insights)

    all_alerts = val_alerts + recon_alerts + rev_alerts

    st.html(render_content_container(
        _governance_panel_html(all_alerts, summary),
        title    = "Validation Governance",
        subtitle = summary.issue_summary,
    ))

    # ── Info messages ─────────────────────────────────────────────────────────
    if result.validation_result.info_messages:
        with st.expander("ℹ️ Validation Info", expanded=False):
            for msg in result.validation_result.info_messages:
                st.caption(f"• {msg}")


# ── HTML builders ─────────────────────────────────────────────────────────────

def _workflow_state_html(summary: GovernanceSummary) -> str:
    return f"""
    <span class="workflow-state-pill {summary.css_class}">
        {summary.icon} &nbsp; {summary.label}
    </span>
    <p style="margin:14px 0 0;font-size:13px;color:#334155;line-height:1.6;">
        {summary.description}
    </p>
    """


def _governance_panel_html(
    alerts: list[GovernanceAlert],
    summary: GovernanceSummary,
) -> str:
    if not alerts:
        return (
            '<div style="padding:12px 16px;border-radius:10px;'
            'background:#f0fdf4;border:1px solid #86efac;color:#14532d;'
            'font-size:13px;font-weight:600;">'
            '✅ All governance checks passed. Cost report is ready for export.'
            '</div>'
        )

    rows_html = ""
    for alert in alerts:
        rows_html += _alert_card_html(alert)
    return f'<div style="display:flex;flex-direction:column;gap:8px;">{rows_html}</div>'


def _alert_card_html(alert: GovernanceAlert) -> str:
    """
    Render a single governance alert as a white card with a left severity stripe.
    All text uses high-contrast values — no opacity, no rgba with low alpha.
    """
    stripe_color, label_color, badge_bg = _severity_colors(alert.severity)
    icon = _alert_icon(alert.severity)

    col_part = (
        f' &nbsp;·&nbsp; Column: <code style="background:#f1f5f9;padding:1px 5px;'
        f'border-radius:4px;font-size:11px;color:#334155;">{alert.column_name}</code>'
        if alert.column_name else ""
    )

    badge_html = (
        f'<span style="display:inline-block;padding:2px 8px;border-radius:999px;'
        f'font-size:10px;font-weight:700;background:{badge_bg};color:#ffffff;'
        f'margin-right:8px;flex-shrink:0;">{alert.severity.upper()}</span>'
    )

    action_html = ""
    if alert.suggested_action:
        action_html = (
            f'<div style="margin-top:6px;font-size:12px;color:#475569;'
            f'line-height:1.55;">'
            f'<span style="font-weight:700;color:#334155;">→ Action:</span> '
            f'{alert.suggested_action}'
            f'</div>'
        )

    return f"""
    <div style="display:flex;border-radius:10px;overflow:hidden;
                border:1px solid #e2e8f0;background:#ffffff;">
        <!-- Severity stripe -->
        <div style="width:5px;flex-shrink:0;background:{stripe_color};"></div>
        <!-- Content -->
        <div style="flex:1;padding:10px 14px;">
            <div style="display:flex;align-items:flex-start;gap:8px;flex-wrap:wrap;
                        margin-bottom:4px;">
                {badge_html}
                <span style="font-size:12px;font-weight:700;color:#64748b;
                             text-transform:uppercase;letter-spacing:0.4px;">
                    [{alert.category}]
                </span>
            </div>
            <div style="font-size:13px;font-weight:600;color:#0f172a;
                        line-height:1.55;margin-bottom:2px;">
                {icon} {alert.message}{col_part}
            </div>
            {action_html}
        </div>
    </div>
    """


def _severity_colors(severity: str) -> tuple[str, str, str]:
    """Return (stripe_color, label_color, badge_bg) for a severity level."""
    return {
        "error":   ("#ef4444", "#b91c1c", "#ef4444"),
        "warning": ("#f59e0b", "#92400e", "#f59e0b"),
        "info":    ("#3b82f6", "#1e40af", "#3b82f6"),
    }.get(severity, ("#94a3b8", "#475569", "#94a3b8"))


def _alert_icon(severity: str) -> str:
    return {
        "error":   "⛔",
        "warning": "⚠️",
        "info":    "💡",
    }.get(severity, "•")