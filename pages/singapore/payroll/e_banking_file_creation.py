"""
pages/singapore/payroll/e_banking_file_creation.py
────────────────────────────────────────────────────
E-Banking File Creation — Enterprise Operational Workspace.

Page responsibilities (STRICTLY)
──────────────────────────────────
1. Render enterprise workspace UI using the shared component system
   (render_page_header, render_kpi_grid, render_content_container)
   matching the visual language of edb_report_creation.py, headcount_runtime.py,
   and variance_runtime.py exactly.
2. Handle upload interaction via st.file_uploader.
3. Call EBankingProcessor.execute() — NO business logic in this file.
4. Display runtime results from EBankingProcessingResult.

Architecture compliance
───────────────────────
✅ Fully sequential st.html() / st.* rendering — no placeholders.
✅ get_topbar_html() injected first via st.html(); shell duplicate hidden via CSS.
✅ EBankingProcessor is the single orchestration call.
✅ Zero business logic in this file.
✅ Returns "" — consumed by render_page_layout (html string ignored).
"""

from __future__ import annotations

import streamlit as st

from core.business_logic.e_banking import EBankingProcessor, EBankingProcessingResult

from components.topbar.topbar import get_topbar_html
from components.layout.section_header import render_page_header
from components.layout.content_container import render_content_container
from components.cards.kpi_card import render_kpi_grid


WORKFLOW_ID = "e_banking_file_creation"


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

/* ── Workflow state pills ────────────────────────────────────────── */
.workflow-state-pill {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 6px 18px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.3px;
}
.workflow-state-pill.failed   { background: #fef2f2; color: #b91c1c; border: 1px solid #fecaca; }
.workflow-state-pill.review   { background: #fffbeb; color: #92400e; border: 1px solid #fde68a; }
.workflow-state-pill.approved { background: #ecfdf5; color: #065f46; border: 1px solid #6ee7b7; }

/* ── Issue rows ─────────────────────────────────────────────────── */
.issue-row {
    padding: 10px 14px;
    border-radius: 10px;
    margin-bottom: 8px;
    font-size: 13px;
    line-height: 1.55;
}
.issue-row.blocker  { background: #fef2f2; border-left: 4px solid #ef4444; }
.issue-row.critical { background: #fff7ed; border-left: 4px solid #f97316; }
.issue-row.warning  { background: #fffbeb; border-left: 4px solid #f59e0b; }
.issue-row-title    { font-weight: 700; margin-bottom: 3px; }
.issue-row-action   { font-size: 12px; color: #6b7280; margin-top: 4px; }

/* ── Audit timeline ─────────────────────────────────────────────── */
.audit-entry {
    display: flex;
    gap: 14px;
    padding: 8px 0;
    border-bottom: 1px solid #f1f5f9;
    font-size: 12.5px;
}
.audit-ts     { color: #94a3b8; font-family: monospace; min-width: 80px; }
.audit-event  { color: #2563eb; font-weight: 700; min-width: 90px; }
.audit-detail { color: #475569; }

/* ── Success / error banners ────────────────────────────────────── */
.success-banner {
    padding: 1rem 1.25rem; border-radius: 14px;
    background: #ecfdf3; border: 1px solid #b7ebc6;
    color: #067647; font-weight: 600;
}
.error-banner {
    padding: 1rem 1.25rem; border-radius: 14px;
    background: #fef3f2; border: 1px solid #f7c3c0;
    color: #b42318; font-weight: 600;
}

/* ── Reconciliation pill ────────────────────────────────────────── */
.recon-pill {
    display: inline-flex; align-items: center; gap: 6px;
    padding: 5px 14px; border-radius: 100px;
    font-size: 12px; font-weight: 700;
}
.recon-pill.pass { background: #d1fae5; color: #065f46; }
.recon-pill.fail { background: #fee2e2; color: #991b1b; }

/* ── Audit placeholder ──────────────────────────────────────────── */
.audit-placeholder {
    padding: 2.5rem; border-radius: 14px;
    border: 2px dashed #e2e8f0;
    text-align: center; color: #94a3b8; font-size: 13px;
}
.audit-placeholder-title {
    font-size: 15px; font-weight: 700; color: #64748b; margin-bottom: 6px;
}

</style>
"""


# ════════════════════════════════════════════════════════════════════
# MAIN PAGE RENDERER
# ════════════════════════════════════════════════════════════════════

def render_e_banking_file_creation_page(ctx: dict | None = None) -> str:
    """
    E-Banking File Creation enterprise operational workspace.

    Renders sequentially using direct st.html() / st.* calls.
    Returns "" — render_page_layout discards the return value.
    """
    country = (ctx or {}).get("country", "Singapore")

    # ── 1. CSS + Topbar ───────────────────────────────────────────
    st.html(_PAGE_CSS + get_topbar_html())

    # ── 2. Module Header ──────────────────────────────────────────
    st.html(
        render_page_header(
            "E-Banking File Creation",
            subtitle=(
                f"{country} · Treasury Payment Workspace · "
                "PAYHISTORY → E-Banking Workbook · Payroll Operations Runtime"
            ),
            breadcrumbs=[
                ("Singapore",           "singapore"),
                ("Payroll",             "payroll"),
                ("E-Banking File Creation", "e_banking_file_creation"),
            ],
        )
    )

    # ── 3. Upload Runtime card ────────────────────────────────────
    st.html(
        render_content_container(
            "",
            title="Upload Runtime",
            subtitle="PAYHISTORY file intake · .xlsx",
        )
    )

    # ── 4. Upload widget ──────────────────────────────────────────
    uploaded_file = st.file_uploader(
        "Upload PAYHISTORY Excel File",
        type=["xlsx"],
        label_visibility="collapsed",
        key=f"{WORKFLOW_ID}_upload",
    )

    # ── Idle state ────────────────────────────────────────────────
    if uploaded_file is None:
        st.html(_idle_kpis_html())
        st.html(_idle_state_html())
        st.html(_audit_placeholder_html())
        return ""

    # ── 5. Execute Runtime ────────────────────────────────────────
    processor = EBankingProcessor()
    with st.spinner("Running E-Banking processing runtime…"):
        result: EBankingProcessingResult = processor.execute(uploaded_file)

    # ── 6. KPI Cards ──────────────────────────────────────────────
    st.html(_kpi_grid_html(result, uploaded_file.name))

    # ── Error gate ────────────────────────────────────────────────
    if result.error:
        st.html(_error_panel_html(result.error))
        st.html(_governance_panel_html(result))
        st.html(_audit_timeline_html(result.audit_entries))
        return ""

    # ── 7. Reconciliation Summary ─────────────────────────────────
    st.html(_reconciliation_panel_html(result))

    # ── 8. Transaction Preview ────────────────────────────────────
    preview_df = processor.get_preview_dataframe(result)
    if not preview_df.empty:
        st.html(
            render_content_container(
                "",
                title="Transaction Preview",
                subtitle=(
                    f"{len(preview_df):,} employee transactions · "
                    "Net Wages · Check · Currency · Mode"
                ),
            )
        )
        st.dataframe(
            _style_preview_df(preview_df),
            use_container_width=True,
            hide_index=True,
            height=min(480, 60 + len(preview_df) * 38),
        )

    # ── 9. Company Summary ────────────────────────────────────────
    summary_df = processor.get_summary_dataframe(result)
    if not summary_df.empty:
        st.html(
            render_content_container(
                "",
                title="Treasury Summary",
                subtitle="Net Amount Payable by company and currency",
            )
        )
        st.dataframe(
            summary_df,
            use_container_width=True,
            hide_index=True,
            height=min(360, 60 + len(summary_df) * 38),
        )

    # ── 10. Workflow State ────────────────────────────────────────
    st.html(_workflow_state_html(result.workflow_state))

    # ── 11. Validation Governance ─────────────────────────────────
    st.html(_governance_panel_html(result))

    # ── 12. Export Runtime ────────────────────────────────────────
    if result.workbook_bytes and result.workflow_state != "VALIDATION_FAILED":
        st.html(_export_section_html(result))
        st.download_button(
            label     = f"⬇️  Download {result.output_filename}",
            data      = result.workbook_bytes,
            file_name = result.output_filename,
            mime      = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key       = f"{WORKFLOW_ID}_download",
        )

    # ── 13. Audit Timeline ────────────────────────────────────────
    st.html(_audit_timeline_html(result.audit_entries))

    return ""


# ════════════════════════════════════════════════════════════════════
# DATAFRAME STYLER
# ════════════════════════════════════════════════════════════════════

def _style_preview_df(df):
    """Highlight reconciliation failures in the transaction preview table."""
    import pandas as pd

    def _style(df_):
        styles = pd.DataFrame("", index=df_.index, columns=df_.columns)
        if "Check" in df_.columns:
            fail_mask = df_["Check"] == False  # noqa: E712
            for col in df_.columns:
                styles.loc[fail_mask, col] = "background-color:#fef2f2; color:#b91c1c;"
        return styles

    fmt = {}
    if "Nett Wages" in df.columns:
        fmt["Nett Wages"] = lambda v: f"{v:,.2f}" if v is not None else "—"
    if "Net Wages" in df.columns:
        fmt["Net Wages"] = lambda v: f"{v:,.2f}" if v is not None else "—"

    return df.style.apply(_style, axis=None).format(fmt)


# ════════════════════════════════════════════════════════════════════
# HTML BUILDERS — return strings, no st.* calls
# ════════════════════════════════════════════════════════════════════

def _idle_kpis_html() -> str:
    kpi_cards = [
        {"title": "Employees Processed",  "value": "—", "icon": "👤", "subtitle": "Awaiting upload"},
        {"title": "Companies",            "value": "—", "icon": "🏢", "subtitle": "Entity count"},
        {"title": "Total Transactions",   "value": "—", "icon": "🔄", "subtitle": "Runtime grouping"},
        {"title": "Total Net Pay",        "value": "—", "icon": "💵", "subtitle": "Payable amount"},
    ]
    return render_kpi_grid(kpi_cards)


def _idle_state_html() -> str:
    return render_content_container(
        '<div class="placeholder-box placeholder-medium">'
        "Upload a PAYHISTORY Excel file to initiate the E-Banking processing runtime."
        "</div>",
        title="E-Banking Runtime",
        subtitle="Treasury payment file generation",
    )


def _kpi_grid_html(result: EBankingProcessingResult, filename: str) -> str:
    recon = result.reconciliation_result
    rate_label = (
        f"{recon.success_rate_pct:.1f}%"
        if result.transaction_rows
        else "—"
    )
    rate_positive = recon.success_rate_pct >= 99.0

    kpi_cards = [
        {
            "title":    "Employees Processed",
            "value":    f"{result.employee_count:,}",
            "icon":     "👤",
            "subtitle": f"Source: {filename}",
        },
        {
            "title":    "Companies",
            "value":    f"{result.company_count:,}",
            "icon":     "🏢",
            "subtitle": "Distinct entities",
        },
        {
            "title":    "Total Transactions",
            "value":    f"{result.transaction_count:,}",
            "icon":     "🔄",
            "subtitle": "Company/currency groups",
        },
        {
            "title":          "Reconciliation",
            "value":          rate_label,
            "icon":           "✅" if rate_positive else "⚠️",
            "delta":          f"{recon.failure_count} mismatch(es)" if recon.failure_count else "All matched",
            "delta_positive": rate_positive,
            "subtitle":       "Net Wages check rate",
        },
    ]
    return render_kpi_grid(kpi_cards)


def _reconciliation_panel_html(result: EBankingProcessingResult) -> str:
    recon = result.reconciliation_result

    if not recon.has_failures:
        inner = '<div class="success-banner">✅ All Net Wages reconciliation checks passed. No mismatches detected.</div>'
        return render_content_container(
            inner,
            title="Reconciliation Runtime",
            subtitle="Net Wages integrity · NETT WAGES vs calculated",
        )

    rows_html = ""
    for r in recon.failed_rows:
        rows_html += f"""
        <div class="issue-row critical">
            <div class="issue-row-title">
                ⚠️ {r.employee_name}
                &nbsp;·&nbsp; {r.company}
                &nbsp;·&nbsp; Row {r.row_number}
            </div>
            <div class="issue-row-action">
                NETT WAGES: {r.nett_wages:,.2f}
                &nbsp;→&nbsp; Calculated: {r.net_wages:,.2f}
                &nbsp;·&nbsp; Δ {abs(r.nett_wages - r.net_wages):,.2f}
            </div>
        </div>"""

    return render_content_container(
        rows_html,
        title="Reconciliation Runtime",
        subtitle=f"{recon.failure_count} mismatch(es) detected · Review required",
    )


def _workflow_state_html(workflow_state: str) -> str:
    state_map = {
        "VALIDATION_FAILED": (
            "failed", "🔴", "VALIDATION FAILED",
            "Blocking errors were detected. Resolve issues and re-upload.",
        ),
        "REVIEW_PENDING": (
            "review", "🟡", "REVIEW PENDING",
            "Validation warnings detected. Workflow is awaiting human review.",
        ),
        "APPROVAL_PENDING": (
            "approved", "🟢", "APPROVAL PENDING",
            "All checks passed. E-Banking file is ready for payroll approval.",
        ),
    }
    css, icon, label, desc = state_map.get(
        workflow_state,
        ("failed", "⚪", workflow_state, "Unknown workflow state."),
    )
    inner = f"""
    <span class="workflow-state-pill {css}">{icon} &nbsp; {label}</span>
    <p style="margin:14px 0 0;font-size:13px;color:#6b7280;">{desc}</p>
    """
    return render_content_container(
        inner,
        title="Workflow State",
        subtitle="Enterprise operational lifecycle",
    )


def _governance_panel_html(result: EBankingProcessingResult) -> str:
    validation = result.validation_result
    has_issues = (
        validation.blocker_errors
        or validation.critical_errors
        or validation.warnings
    )

    if not has_issues:
        return render_content_container(
            '<div class="success-banner">✅ All governance checks passed. No validation issues detected.</div>',
            title="Validation Governance",
            subtitle="Enterprise validation pipeline",
        )

    rows_html = ""
    for issue in validation.blocker_errors:
        rows_html += f"""
        <div class="issue-row blocker">
            <div class="issue-row-title">⛔ [{issue.category}] {issue.message}</div>
            <div class="issue-row-action">→ {issue.suggested_action}</div>
        </div>"""

    for issue in validation.critical_errors:
        col = f" · Column: <code>{issue.column_name}</code>" if issue.column_name else ""
        row = f" · Row {issue.row_number}" if issue.row_number >= 0 else ""
        rows_html += f"""
        <div class="issue-row critical">
            <div class="issue-row-title">⚠️ [{issue.category}] {issue.message}{col}{row}</div>
            <div class="issue-row-action">→ {issue.suggested_action}</div>
        </div>"""

    for issue in validation.warnings:
        rows_html += f"""
        <div class="issue-row warning">
            <div class="issue-row-title">💡 [{issue.category}] {issue.message}</div>
            <div class="issue-row-action">→ {issue.suggested_action}</div>
        </div>"""

    parts = []
    if validation.blocker_errors:
        parts.append(f"{len(validation.blocker_errors)} blocker(s)")
    if validation.critical_errors:
        parts.append(f"{len(validation.critical_errors)} critical")
    if validation.warnings:
        parts.append(f"{len(validation.warnings)} warning(s)")

    return render_content_container(
        rows_html,
        title="Validation Governance",
        subtitle=" · ".join(parts),
    )


def _export_section_html(result: EBankingProcessingResult) -> str:
    dist    = result.currency_distribution
    dist_str = " · ".join(f"{v:,} {k}" for k, v in sorted(dist.items()))
    inner = f"""
<div style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;">
    <div style="font-size:2.4rem;line-height:1;flex-shrink:0;">🏦</div>
    <div style="flex:1;min-width:220px;">
        <div style="font-size:15px;font-weight:700;color:#0f172a;margin-bottom:4px;">
            {result.output_filename}
        </div>
        <div style="font-size:12px;color:#64748b;line-height:1.55;">
            Two-sheet workbook &nbsp;·&nbsp;
            Summary + Working Sheet &nbsp;·&nbsp;
            Excel formulas &nbsp;·&nbsp;
            {dist_str}
        </div>
    </div>
    <div style="text-align:center;">
        <div style="font-size:18px;font-weight:800;color:#1d4ed8;">
            {result.employee_count:,}
        </div>
        <div style="font-size:10px;text-transform:uppercase;letter-spacing:.07em;color:#94a3b8;">
            Employees
        </div>
    </div>
    <div style="text-align:center;">
        <div style="font-size:18px;font-weight:800;color:#059669;">
            {result.total_net_pay:,.2f}
        </div>
        <div style="font-size:10px;text-transform:uppercase;letter-spacing:.07em;color:#94a3b8;">
            Net Payable
        </div>
    </div>
</div>
"""
    return render_content_container(
        inner,
        title="Export Runtime",
        subtitle=f"Period: {result.period} · Corporate workbook generation",
    )


def _error_panel_html(error: str) -> str:
    inner = f"""
<div class="issue-row blocker">
    <div class="issue-row-title">⛔ Processing Runtime Error</div>
    <div class="issue-row-action">{error}</div>
</div>"""
    return render_content_container(
        inner,
        title="Runtime Error",
        subtitle="E-Banking processing pipeline failed",
    )


def _audit_placeholder_html() -> str:
    inner = """
<div class="audit-placeholder">
    <div class="audit-placeholder-title">Audit Timeline — Reserved</div>
    <div>
        This panel will be populated by the <strong>ReviewRuntime</strong>,
        <strong>ApprovalRuntime</strong>, and <strong>AuditRuntime</strong>
        once integrated with the workflow lifecycle orchestration layer.
    </div>
</div>"""
    return render_content_container(
        inner,
        title="Audit Timeline",
        subtitle="Immutable runtime action history",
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
