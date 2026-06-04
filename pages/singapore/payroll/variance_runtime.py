"""
pages/singapore/payroll/variance_runtime.py
─────────────────────────────────────────────
Payroll Variance Runtime — Enterprise Operational Workspace.

Page responsibilities (STRICTLY)
──────────────────────────────────
1. Render enterprise workspace UI using the shared component system
   (render_page_header, render_kpi_grid, render_content_container)
   matching the visual language of edb_report_creation.py exactly.
2. Handle upload interaction via st.file_uploader.
3. Call VarianceProcessor.execute() — NO business logic in this file.
4. Display runtime results from VarianceProcessingResult.

Architecture compliance
───────────────────────
✅ Fully sequential st.html() / st.* rendering — no placeholders.
✅ get_topbar_html() injected first via st.html(); shell duplicate hidden via CSS.
✅ VarianceProcessor is the single orchestration call.
✅ Zero business logic in this file.
✅ Returns "" — consumed by render_page_layout (html string ignored).
"""

from __future__ import annotations

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

from core.business_logic.variance import VarianceProcessor, VarianceProcessingResult

from components.topbar.topbar import get_topbar_html
from components.layout.section_header import render_page_header
from components.layout.content_container import render_content_container
from components.cards.kpi_card import render_kpi_grid


WORKFLOW_ID = "variance_runtime"


# ════════════════════════════════════════════════════════════════════
# PAGE CSS
# ════════════════════════════════════════════════════════════════════

_PAGE_CSS = """
<style>

/* ── Collapse the shell rendered by render_page_layout ─────────── */
.app-shell {
    display: none !important;
}

/* ── File uploader ─────────────────────────────────────────────── */
.stFileUploader {
    background: transparent !important;
    border: none !important;
    padding: 0 !important;
    margin-bottom: 1rem !important;
}

[data-testid="stFileUploaderDropzone"] {
    background: linear-gradient(180deg, #f8fbff 0%, #eef5ff 100%) !important;
    border: 2px dashed #93c5fd !important;
    border-radius: 14px !important;
    padding: 1.25rem 1.5rem !important;
    min-height: 110px !important;
    transition: all 0.2s ease !important;
    display: flex !important;
    align-items: center !important;
    justify-content: space-between !important;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04) !important;
}

[data-testid="stFileUploaderDropzone"]:hover {
    border-color: #3b82f6 !important;
    background: linear-gradient(180deg, #eff6ff 0%, #dbeafe 100%) !important;
    box-shadow: 0 6px 18px rgba(37, 99, 235, 0.08) !important;
}

[data-testid="stFileUploaderDropzone"] svg {
    fill: #2563eb !important;
    color: #2563eb !important;
    width: 42px !important;
    height: 42px !important;
    margin-right: 1rem !important;
}

[data-testid="stFileUploaderDropzone"] div {
    color: #0f172a !important;
    font-weight: 600 !important;
    font-size: 1rem !important;
}

[data-testid="stFileUploaderDropzone"] small {
    color: #64748b !important;
    font-size: 0.875rem !important;
}

[data-testid="stBaseButton-secondary"] {
    background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%) !important;
    color: white !important;
    border: none !important;
    border-radius: 12px !important;
    font-weight: 600 !important;
    font-size: 0.92rem !important;
    padding: 0.7rem 1.25rem !important;
    min-height: 44px !important;
    box-shadow: 0 4px 14px rgba(37, 99, 235, 0.22) !important;
    transition: all 0.2s ease !important;
}

[data-testid="stBaseButton-secondary"]:hover {
    background: linear-gradient(135deg, #1d4ed8 0%, #1e40af 100%) !important;
    transform: translateY(-1px);
    box-shadow: 0 6px 18px rgba(37, 99, 235, 0.30) !important;
}

[data-testid="stFileUploaderFile"] {
    background: #f8fafc !important;
    border: 1px solid #dbe3ef !important;
    border-radius: 14px !important;
    padding: 0.85rem 1rem !important;
    margin-top: 0.75rem !important;
    box-shadow: 0 1px 4px rgba(15, 23, 42, 0.03) !important;
}

[data-testid="stFileUploaderFile"] div {
    color: #0f172a !important;
    font-weight: 600 !important;
    font-size: 0.95rem !important;
}

[data-testid="stFileUploaderFile"] small {
    color: #64748b !important;
    font-size: 0.82rem !important;
}

/* ── Download button ────────────────────────────────────────────── */
[data-testid="stDownloadButton"] > button {
    background: linear-gradient(135deg, #059669 0%, #047857 100%) !important;
    color: white !important;
    border: none !important;
    border-radius: 12px !important;
    font-weight: 600 !important;
    font-size: 0.92rem !important;
    padding: 0.7rem 1.5rem !important;
    min-height: 44px !important;
    box-shadow: 0 4px 14px rgba(5, 150, 105, 0.25) !important;
    transition: all 0.2s ease !important;
}

[data-testid="stDownloadButton"] > button:hover {
    background: linear-gradient(135deg, #047857 0%, #065f46 100%) !important;
    transform: translateY(-1px);
    box-shadow: 0 6px 18px rgba(5, 150, 105, 0.35) !important;
}

/* ── Selectbox ──────────────────────────────────────────────────── */
[data-testid="stSelectbox"] > div > div {
    border-radius: 10px !important;
    border-color: #dbe3ef !important;
    font-size: 0.9rem !important;
}

/* ── Text area ──────────────────────────────────────────────────── */
.stTextArea textarea {
    border-radius: 10px !important;
    border-color: #dbe3ef !important;
    font-size: 0.88rem !important;
}

/* ── Variance status pills ──────────────────────────────────────── */
.variance-state-pill {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 8px 18px;
    border-radius: 100px;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
}
.variance-state-pill.ready    { background: #d1fae5; color: #065f46; }
.variance-state-pill.failed   { background: #fee2e2; color: #991b1b; }
.variance-state-pill.idle     { background: #f1f5f9; color: #475569; }

/* ── Issue rows ─────────────────────────────────────────────────── */
.issue-row {
    padding: 10px 14px;
    border-radius: 8px;
    margin-bottom: 6px;
    font-size: 13px;
}
.issue-row.blocker  { background: #fee2e2; border-left: 3px solid #ef4444; }
.issue-row.critical { background: #fef3c7; border-left: 3px solid #f59e0b; }
.issue-row.warning  { background: #f0fdf4; border-left: 3px solid #10b981; }
.issue-row-title    { font-weight: 600; color: #1e293b; margin-bottom: 3px; }
.issue-row-action   { color: #64748b; font-size: 12px; }

/* ── Audit timeline ─────────────────────────────────────────────── */
.audit-entry {
    display: flex;
    gap: 14px;
    padding: 8px 0;
    border-bottom: 1px solid #f1f5f9;
    font-size: 12.5px;
}
.audit-ts    { color: #94a3b8; font-family: monospace; min-width: 80px; }
.audit-event { color: #2563eb; font-weight: 700; min-width: 90px; }
.audit-detail{ color: #475569; }

/* ── Success banner ─────────────────────────────────────────────── */
.success-banner {
    background: #d1fae5;
    color: #065f46;
    border-radius: 10px;
    padding: 14px 18px;
    font-weight: 600;
    font-size: 13.5px;
}

/* ── Analytics label ────────────────────────────────────────────── */
.analytics-label {
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: #94a3b8;
    margin: 0 0 8px 2px;
}

</style>
"""


# ════════════════════════════════════════════════════════════════════
# MAIN PAGE RENDERER
# ════════════════════════════════════════════════════════════════════

def render_variance_runtime_page(ctx: dict | None = None) -> str:
    """
    Render the Payroll Variance Runtime workspace.

    Called by page_registry / router. Returns "" — all rendering
    happens via st.html() and st.* calls directly.
    """

    # ── 1. CSS + Topbar ───────────────────────────────────────────
    st.html(_PAGE_CSS + get_topbar_html())

    # ── 2. Module Header ──────────────────────────────────────────
    st.html(
        render_page_header(
            "Payroll Variance Runtime",
            subtitle="Month-over-Month Payroll Governance Intelligence · April 2026 vs May 2026",
            breadcrumbs=[
                ("Singapore", "singapore"),
                ("Payroll", "payroll"),
                ("Payroll Variance Runtime", "variance_runtime"),
            ],
        )
    )

    # ── 3. Upload Runtime ─────────────────────────────────────────
    st.html(
        render_content_container(
            "",
            title="Upload Runtime",
            subtitle="PayVariance Excel workbook · .xlsx / .xls",
        )
    )

    uploaded_file = st.file_uploader(
        "PayVariance Excel workbook",
        type=["xlsx", "xls"],
        label_visibility="collapsed",
        key=f"{WORKFLOW_ID}_upload",
    )

    # ── 4. Idle State (no upload) ─────────────────────────────────
    if uploaded_file is None:
        st.html(_idle_kpis_html())
        st.html(_idle_state_html())
        return ""

    # ── 5. Execute Runtime ────────────────────────────────────────
    file_bytes = uploaded_file.read()

    # Session-state remarks persist across reruns
    remarks_key = f"{WORKFLOW_ID}_remarks"
    if remarks_key not in st.session_state:
        st.session_state[remarks_key] = {}

    with st.spinner("Running Payroll Variance Runtime…"):
        processor = VarianceProcessor()
        result: VarianceProcessingResult = processor.execute(
            file_bytes,
            remarks_store=st.session_state[remarks_key],
        )

    # ── 6. KPI Runtime Cards ──────────────────────────────────────
    st.html(_kpi_grid_html(result, uploaded_file.name))

    # ── Error gate ────────────────────────────────────────────────
    if result.error:
        st.html(_error_panel_html(result.error))
        st.html(_audit_timeline_html(result.audit_entries))
        return ""

    # ── 7. Variance Analytics Runtime ────────────────────────────
    st.html(
        render_content_container(
            "",
            title="Variance Analytics Runtime",
            subtitle="Nett wages comparison · company payroll movement · payroll distribution",
        )
    )
    _render_analytics_charts(result)

    # ── 8. Company Variance Summary Table ────────────────────────
    if result.summary_dataframe is not None:
        st.html(
            render_content_container(
                "",
                title="Company Variance Summary",
                subtitle="Nett wages movement across all entities",
            )
        )
        st.dataframe(
            _style_summary_df(result.summary_dataframe),
            use_container_width=True,
            hide_index=True,
            height=min(400, 60 + len(result.summary_dataframe) * 38),
        )

    # ── 9. Detailed Company Runtime ───────────────────────────────
    if result.normalized_data:
        company_names = list(result.normalized_data.keys())

        st.html(
            render_content_container(
                "",
                title="Detailed Company Runtime",
                subtitle="Per-entity pay component breakdown",
            )
        )

        selected_company = st.selectbox(
            "Select company",
            options=company_names,
            format_func=lambda x: x.split("(")[0].strip(),
            label_visibility="collapsed",
            key=f"{WORKFLOW_ID}_company_select",
        )

        detail_df = processor.get_company_detail_df(
            result,
            selected_company,
            st.session_state[remarks_key],
        )
        if not detail_df.empty:
            st.dataframe(
                _style_detail_df(detail_df),
                use_container_width=True,
                hide_index=True,
                height=420,
            )

        # ── 10. Remarks Runtime ──────────────────────────────────
        _render_remarks_runtime(result, selected_company, processor)

    # ── 11. Export Runtime ────────────────────────────────────────
    st.html(_export_section_html())

    # Re-generate export with latest remarks
    export_bytes = processor.rebuild_export(result, st.session_state[remarks_key])
    st.download_button(
        label     = "⬇️  Download Corporate Styled Variance Report",
        data      = export_bytes,
        file_name = "PayVariance_Report.xlsx",
        mime      = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key       = f"{WORKFLOW_ID}_download",
    )

    # ── 12. Audit Timeline ────────────────────────────────────────
    st.html(_audit_timeline_html(result.audit_entries))

    return ""


# ════════════════════════════════════════════════════════════════════
# REMARKS RUNTIME
# ════════════════════════════════════════════════════════════════════

def _render_remarks_runtime(
    result: VarianceProcessingResult,
    company: str,
    processor: VarianceProcessor,
) -> None:
    """Render the interactive remarks editor for the selected company."""
    remarks_key = f"{WORKFLOW_ID}_remarks"

    # Collect pay components for this company
    company_rows = [r for r in result.variance_rows if r.company == company]
    if not company_rows:
        return

    st.html(
        render_content_container(
            "",
            title="Remarks Runtime",
            subtitle="Annotate pay component movements for the export workbook",
        )
    )

    component_options = [r.pay_component for r in company_rows]
    selected_component = st.selectbox(
        "Pay component",
        options=component_options,
        key=f"{WORKFLOW_ID}_remark_component",
    )

    if company not in st.session_state[remarks_key]:
        st.session_state[remarks_key][company] = {}

    existing = st.session_state[remarks_key][company].get(selected_component, "")
    new_remark = st.text_area(
        f"Remark for **{selected_component}**",
        value=existing,
        height=88,
        placeholder="e.g. Profit sharing paid in April only — planned annual cycle.",
        key=f"{WORKFLOW_ID}_remark_{company}_{selected_component}",
    )

    if new_remark != existing:
        st.session_state[remarks_key][company][selected_component] = new_remark


# ════════════════════════════════════════════════════════════════════
# CHART RENDERING
# ════════════════════════════════════════════════════════════════════

def _render_analytics_charts(result: VarianceProcessingResult) -> None:
    """Render the three analytics charts using Plotly."""
    analytics = result.analytics_data
    nw_data   = analytics.get("nett_wages_comparison", [])
    conc_data = analytics.get("payroll_concentration", [])
    mv_data   = analytics.get("company_payroll_movement", [])

    if not nw_data:
        st.html(
            render_content_container(
                '<div class="placeholder-box placeholder-medium">No Nett Wages data available for analytics.</div>',
                title="Analytics",
            )
        )
        return

    # ── Row 1: Nett Wages Comparison + Concentration ──────────────
    col1, col2 = st.columns([3, 2])

    with col1:
        st.html('<div class="analytics-label">Nett Wages — April vs May</div>')
        companies = [r["company_short"] for r in nw_data]
        fig = go.Figure()
        fig.add_trace(go.Bar(
            name="April", x=companies, y=[r["april"] for r in nw_data],
            marker_color="#93c5fd", marker_line_width=0,
        ))
        fig.add_trace(go.Bar(
            name="May", x=companies, y=[r["may"] for r in nw_data],
            marker_color="#1d4ed8", marker_line_width=0,
        ))
        fig.update_layout(
            barmode="group", height=300,
            plot_bgcolor="white", paper_bgcolor="white",
            font=dict(family="Inter, sans-serif", size=11, color="#334155"),
            legend=dict(
                orientation="h", yanchor="bottom", y=1.02,
                xanchor="right", x=1, bgcolor="rgba(0,0,0,0)",
            ),
            margin=dict(l=0, r=0, t=28, b=0),
            xaxis=dict(showgrid=False, tickangle=-15, tickfont=dict(size=10)),
            yaxis=dict(showgrid=True, gridcolor="#f1f5f9", tickformat=",.0f"),
            bargap=0.25, bargroupgap=0.08,
        )
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.html('<div class="analytics-label">Payroll Concentration (May)</div>')
        fig2 = go.Figure(go.Pie(
            labels=[r["company_short"] for r in conc_data],
            values=[r["may_wages"] for r in conc_data],
            hole=0.6,
            textinfo="label+percent",
            textfont=dict(size=10, family="Inter, sans-serif"),
            marker=dict(colors=px.colors.qualitative.Set2),
            hovertemplate="%{label}<br>%{value:,.0f}<extra></extra>",
        ))
        fig2.update_layout(
            height=300, showlegend=False, paper_bgcolor="white",
            margin=dict(l=0, r=0, t=10, b=0),
        )
        st.plotly_chart(fig2, use_container_width=True)

    # ── Row 2: Payroll Movement ───────────────────────────────────
    if mv_data:
        st.html('<div class="analytics-label" style="margin-top:8px;">Company Payroll Movement (%)</div>')
        colors = ["#10b981" if r["direction"] == "increase" else "#ef4444" for r in mv_data]
        fig3 = go.Figure(go.Bar(
            x=[r["variance_percent"] for r in mv_data],
            y=[r["company_short"] for r in mv_data],
            orientation="h",
            marker_color=colors,
            marker_line_width=0,
            text=[f"{r['variance_percent']:+.1f}%" for r in mv_data],
            textposition="outside",
        ))
        fig3.update_layout(
            height=max(180, len(mv_data) * 38),
            plot_bgcolor="white", paper_bgcolor="white",
            font=dict(family="Inter, sans-serif", size=11, color="#334155"),
            margin=dict(l=0, r=60, t=10, b=0),
            xaxis=dict(showgrid=True, gridcolor="#f1f5f9", zeroline=True,
                       zerolinecolor="#94a3b8", tickformat="+.1f"),
            yaxis=dict(showgrid=False),
        )
        st.plotly_chart(fig3, use_container_width=True)


# ════════════════════════════════════════════════════════════════════
# DATAFRAME STYLERS
# ════════════════════════════════════════════════════════════════════

def _style_summary_df(df: pd.DataFrame):
    def _style(df_):
        styles = pd.DataFrame("", index=df_.index, columns=df_.columns)
        for i, row in df_.iterrows():
            var = row.get("Variance", 0)
            if pd.notna(var):
                color = "#dc2626" if var < 0 else "#16a34a"
                styles.loc[i, "Variance"]   = f"color:{color}; font-weight:600;"
                styles.loc[i, "Variance (%)"] = f"color:{color}; font-weight:600;"
        return styles

    fmt = {}
    if "April Nett Wages" in df.columns:
        fmt["April Nett Wages"] = lambda v: f"{v:,.2f}" if pd.notna(v) else "—"
    if "May Nett Wages" in df.columns:
        fmt["May Nett Wages"] = lambda v: f"{v:,.2f}" if pd.notna(v) else "—"
    if "Variance" in df.columns:
        fmt["Variance"] = lambda v: f"{v:,.2f}" if pd.notna(v) else "—"
    if "Variance (%)" in df.columns:
        fmt["Variance (%)"] = lambda v: (f"{v:+.1f}%" if pd.notna(v) else "—")
    if "Headcount (May)" in df.columns:
        fmt["Headcount (May)"] = lambda v: f"{int(v):,}" if pd.notna(v) else "—"

    return df.style.apply(_style, axis=None).format(fmt)


def _style_detail_df(df: pd.DataFrame):
    def _style(df_):
        styles = pd.DataFrame("", index=df_.index, columns=df_.columns)
        for i, row in df_.iterrows():
            var = row.get("Variance", 0)
            comp = row.get("Pay Component", "")
            is_summary = comp == "NETT WAGES"
            if is_summary:
                styles.loc[i, :] = "background-color:#dbeafe; font-weight:600;"
            if pd.notna(var):
                color = "#dc2626" if var < 0 else "#16a34a"
                styles.loc[i, "Variance"] = f"color:{color}; font-weight:600;"
                if "Variance (%)" in df_.columns:
                    styles.loc[i, "Variance (%)"] = f"color:{color}; font-weight:600;"
        return styles

    fmt = {
        "April 2026":   lambda v: f"{v:,.2f}" if pd.notna(v) else "—",
        "May 2026":     lambda v: f"{v:,.2f}" if pd.notna(v) else "—",
        "Variance":     lambda v: f"{v:,.2f}" if pd.notna(v) else "—",
        "Variance (%)": lambda v: (f"{v:+.1f}%" if pd.notna(v) else "—"),
    }
    return df.style.apply(_style, axis=None).format(fmt)


# ════════════════════════════════════════════════════════════════════
# HTML BUILDERS — return strings, no st.* calls
# ════════════════════════════════════════════════════════════════════

def _idle_kpis_html() -> str:
    kpi_cards = [
        {"title": "Total Companies",      "value": "—", "icon": "🏢", "subtitle": "Awaiting upload"},
        {"title": "Total Variance",        "value": "—", "icon": "📈", "subtitle": "April vs May"},
        {"title": "Total Headcount",       "value": "—", "icon": "👥", "subtitle": "May headcount"},
        {"title": "High Variance Items",   "value": "—", "icon": "⚠️", "subtitle": "Governance flag"},
    ]
    return render_kpi_grid(kpi_cards)


def _idle_state_html() -> str:
    return render_content_container(
        '<div class="placeholder-box placeholder-medium">'
        "Upload a PayVariance Excel workbook to initiate the variance processing runtime."
        "</div>",
        title="Variance Runtime",
        subtitle="Month-over-month payroll governance intelligence",
    )


def _kpi_grid_html(result: VarianceProcessingResult, filename: str) -> str:
    s = result.summary
    if s is None:
        return _idle_kpis_html()

    growth_label = (
        f"{s.payroll_growth_percent:+.1f}%"
        if s.payroll_growth_percent is not None
        else "—"
    )
    growth_positive = (s.payroll_growth_percent or 0) >= 0

    variance_str = f"{'+'if s.total_variance>=0 else ''}{s.total_variance:,.2f}"

    kpi_cards = [
        {
            "title":          "Total Companies",
            "value":          str(s.total_companies),
            "icon":           "🏢",
            "subtitle":       f"Source: {filename}",
        },
        {
            "title":          "Total Variance",
            "value":          variance_str,
            "icon":           "📈",
            "delta":          growth_label,
            "delta_positive": growth_positive,
            "subtitle":       "April vs May Nett Wages",
        },
        {
            "title":          "Total Headcount",
            "value":          f"{s.total_headcount:,}",
            "icon":           "👥",
            "subtitle":       "May headcount",
        },
        {
            "title":          "High Variance Items",
            "value":          str(s.critical_variances),
            "icon":           "⚠️",
            "badge_label":    "Governance" if s.critical_variances > 0 else "Clear",
            "badge_type":     "warning" if s.critical_variances > 0 else "success",
            "subtitle":       "Severity: high or critical",
        },
    ]
    return render_kpi_grid(kpi_cards)


def _error_panel_html(error: str) -> str:
    inner = f"""
    <div class="issue-row blocker">
        <div class="issue-row-title">⛔ Processing Runtime Error</div>
        <div class="issue-row-action">{error}</div>
    </div>
    """
    return render_content_container(
        inner,
        title="Runtime Error",
        subtitle="Variance processing pipeline failed",
    )


def _export_section_html() -> str:
    inner = """
    <div style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;">
        <div style="font-size:2.4rem;line-height:1;flex-shrink:0;">📊</div>
        <div>
            <div style="font-size:15px;font-weight:700;color:#0f172a;margin-bottom:4px;">
                Corporate Styled Variance Report
            </div>
            <div style="font-size:12px;color:#64748b;line-height:1.55;">
                Per-company tabs &nbsp;·&nbsp;
                Summary sheet &nbsp;·&nbsp;
                Soft Blue pastel palette &nbsp;·&nbsp;
                Remarks included
            </div>
        </div>
    </div>
    """
    return render_content_container(
        inner,
        title="Export Runtime",
        subtitle="Corporate workbook generation",
    )


def _audit_timeline_html(entries: list[dict[str, str]]) -> str:
    if not entries:
        rows_html = "<div style='color:#94a3b8;font-size:13px;'>No audit entries recorded.</div>"
    else:
        rows_html = "".join(
            f"""
            <div class="audit-entry">
                <span class="audit-ts">{e.get("timestamp","")}</span>
                <span class="audit-event">{e.get("event","")}</span>
                <span class="audit-detail">{e.get("detail","")}</span>
            </div>
            """
            for e in entries
        )

    return render_content_container(
        rows_html,
        title="Audit Timeline",
        subtitle="Immutable runtime action history",
    )
