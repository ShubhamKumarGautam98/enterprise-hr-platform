"""
pages/singapore/payroll/components/cost_report/cost_review_runtime.py
───────────────────────────────────────────────────────────────────────
Enterprise Smart Review Runtime for Cost Report Generation.

Responsibilities
────────────────
- Render severity-bucketed insight cards
- Render filter controls (all / high / medium / low / info)
- Render summary header with counts
- Render per-finding detail cards matching enterprise review workspace style

Rendering only.  Insight data sourced from result.insights.

CHANGES (UI stabilisation only — zero logic changes)
──────────────────────────────────────────────────────
- Card body text: color raised from inherited/faded to #0f172a
- Evidence block: background #f8fafc → #f1f5f9, text #334155 (was #64748b)
- Recommendation block: color raised from #475569 to #334155
- Badge text: explicit #ffffff on colored backgrounds
- Removed all rgba() with alpha < 0.8
- Summary badge text always uses explicit high-contrast colors
- Card background uses full-opacity palette values from SEVERITY_COLORS
"""

from __future__ import annotations

import streamlit as st

from components.layout.content_container import render_content_container
from core.business_logic.cost_report.cost_models import CostReportResult
from core.business_logic.cost_report.cost_review_engine import CostReviewEngine
from core.business_logic.cost_report.cost_runtime_state import CostRuntimeState
from core.business_logic.cost_report.cost_constants import SEVERITY_COLORS, INSIGHT_TYPE_LABELS
from core.business_logic.cost_report.cost_ui_contracts import ReviewCard


_engine = CostReviewEngine()

_FILTER_OPTIONS = ["all", "high", "medium", "low", "info"]
_FILTER_LABELS  = {
    "all":    "All Findings",
    "high":   "🔴 High",
    "medium": "🟡 Medium",
    "low":    "🟢 Low",
    "info":   "🔵 Info",
}

# High-contrast badge colors per severity (background, text)
_BADGE_COLORS = {
    "high":   ("#ef4444", "#ffffff"),
    "medium": ("#f59e0b", "#ffffff"),
    "low":    ("#22c55e", "#ffffff"),
    "info":   ("#3b82f6", "#ffffff"),
}


def render_review_runtime(
    result: CostReportResult,
    state:  CostRuntimeState,
) -> None:
    """
    Render the complete Smart Review Runtime panel.

    Parameters
    ──────────
    result : CostReportResult with populated .insights list
    state  : CostRuntimeState for persisting filter selection
    """
    insights = result.insights
    summary  = _engine.summarise(insights)

    # ── Summary header ─────────────────────────────────────────────────────────
    st.html(render_content_container(
        _summary_header_html(summary),
        title    = "Smart Review Runtime",
        subtitle = "Finance-grade allocation intelligence — ranked findings",
    ))

    if not insights:
        st.success("✅ Smart Review complete — no findings detected.")
        return

    # ── Severity filter ────────────────────────────────────────────────────────
    col_filter, _ = st.columns([2, 3])
    with col_filter:
        active_filter = st.selectbox(
            "Filter by severity",
            options          = _FILTER_OPTIONS,
            format_func      = lambda k: _FILTER_LABELS[k],
            index            = 0,
            key              = "cr_review_filter",
            label_visibility = "visible",
        )
    state.set_review_filter(active_filter)

    # ── Filtered insights ──────────────────────────────────────────────────────
    filtered = (
        insights if active_filter == "all"
        else _engine.by_severity(insights, active_filter)
    )

    if not filtered:
        st.info(f"No {_FILTER_LABELS[active_filter]} findings.")
        return

    # ── Render cards ───────────────────────────────────────────────────────────
    for ins in filtered:
        card = _to_review_card(ins)
        st.html(_insight_card_html(card))


# ── Conversion ────────────────────────────────────────────────────────────────

def _to_review_card(ins) -> ReviewCard:
    return ReviewCard(
        id             = ins.id,
        title          = ins.title,
        category       = ins.category,
        severity       = ins.severity,
        body           = ins.body,
        evidence       = ins.evidence,
        recommendation = ins.recommendation,
        employee_id    = ins.employee_id,
        insight_type   = ins.insight_type,
        resolved       = ins.resolved,
    )


# ── HTML builders ─────────────────────────────────────────────────────────────

def _summary_header_html(summary) -> str:
    def _badge(count: int, sev: str) -> str:
        if count == 0:
            return ""
        bg, fg = _BADGE_COLORS.get(sev, ("#94a3b8", "#ffffff"))
        label = sev.title()
        return (
            f'<span style="display:inline-flex;align-items:center;gap:5px;'
            f'padding:4px 12px;border-radius:999px;font-size:12px;font-weight:700;'
            f'background:{bg};color:{fg};margin-right:8px;">'
            f'{count} {label}</span>'
        )

    badges = (
        _badge(summary.high,   "high")
        + _badge(summary.medium, "medium")
        + _badge(summary.low,    "low")
        + _badge(summary.info,   "info")
    )

    return f"""
    <div style="display:flex;align-items:center;justify-content:space-between;
                flex-wrap:wrap;gap:12px;padding:4px 0 8px;">
        <div>
            <div style="font-size:13px;font-weight:700;color:#0f172a;margin-bottom:6px;">
                {summary.total} finding(s) across all periods and companies.
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:4px;">{badges}</div>
        </div>
    </div>
    """


def _insight_card_html(card: ReviewCard) -> str:
    """
    Render a single review insight card.
    All text uses explicit high-contrast colors — no inherited opacity or rgba.
    """
    c = SEVERITY_COLORS.get(card.severity, SEVERITY_COLORS["info"])
    type_label = INSIGHT_TYPE_LABELS.get(card.insight_type, card.insight_type)

    # Severity stripe color (left border)
    stripe = c["border"]

    # Badge
    badge_bg, badge_fg = _BADGE_COLORS.get(card.severity, ("#94a3b8", "#ffffff"))
    badge_html = (
        f'<span style="font-size:10px;font-weight:700;color:{badge_fg};'
        f'background:{badge_bg};border-radius:999px;padding:2px 8px;'
        f'flex-shrink:0;">'
        f'{card.id}</span>'
    )

    # Type label pill
    type_html = (
        f'<span style="font-size:11px;color:#475569;font-weight:500;'
        f'background:#f1f5f9;border:1px solid #e2e8f0;border-radius:6px;'
        f'padding:1px 7px;">{type_label}</span>'
        if type_label else ""
    )

    # Category tag
    cat_html = (
        f'<span style="font-size:11px;color:#64748b;">· {card.category}</span>'
    )

    # Evidence block
    evidence_block = ""
    if card.evidence:
        evidence_block = f"""
        <div style="margin-top:8px;padding:7px 10px;border-radius:8px;
                    background:#f1f5f9;border:1px solid #e2e8f0;
                    font-size:11px;color:#334155;font-family:monospace;
                    line-height:1.55;word-break:break-all;">
            {card.evidence}
        </div>"""

    # Recommendation block
    rec_block = ""
    if card.recommendation:
        rec_block = f"""
        <div style="margin-top:8px;font-size:12px;color:#334155;
                    line-height:1.55;">
            <span style="font-weight:700;color:#0f172a;">→ Recommended action:</span>
            {card.recommendation}
        </div>"""

    return f"""
    <div style="padding:14px 0 14px 16px;border-radius:0;margin-bottom:10px;
                background:#ffffff;border:1px solid #e2e8f0;border-radius:12px;
                border-left:4px solid {stripe};overflow:hidden;">
        <div style="padding-right:16px;">
            <!-- Header row -->
            <div style="display:flex;align-items:center;gap:8px;
                        margin-bottom:8px;flex-wrap:wrap;">
                <span style="font-size:14px;">{c['icon']}</span>
                <span style="font-size:13px;font-weight:700;color:#0f172a;
                             flex:1;min-width:0;">{card.title}</span>
                {type_html}
                {cat_html}
                {badge_html}
            </div>
            <!-- Body -->
            <div style="font-size:13px;color:#0f172a;line-height:1.65;">
                {card.body}
            </div>
            {evidence_block}
            {rec_block}
        </div>
    </div>
    """