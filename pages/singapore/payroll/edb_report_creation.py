"""
pages/singapore/payroll/edb_report_creation.py
───────────────────────────────────────────────
EDB Report Creation — Enterprise Operational Workspace.

Page responsibilities (STRICTLY)
──────────────────────────────────
1. Render enterprise workspace UI using the shared component system
   (render_page_header, render_kpi_grid, render_content_container)
   matching the visual language of payroll_input_creation.py exactly.
2. Handle upload interaction via st.file_uploader.
3. Call EDBProcessor.execute() — NO business logic in this file.
4. Display runtime results from EDBProcessingResult.

Architecture compliance
───────────────────────
✅ Fully sequential st.html() / st.* rendering — no placeholders.
✅ get_topbar_html() injected first via st.html(); shell duplicate hidden via CSS.
✅ EDBProcessor is the single orchestration call.
✅ Zero business logic in this file.
✅ Returns "" — consumed by render_page_layout (html string ignored).
"""

from __future__ import annotations

import streamlit as st
import pandas as pd

from core.business_logic.edb import EDBProcessor, EDBProcessingResult

from components.topbar.topbar import get_topbar_html
from components.layout.section_header import render_page_header
from components.layout.content_container import render_content_container
from components.cards.kpi_card import render_kpi_grid


WORKFLOW_ID = "edb_report_creation"


# ════════════════════════════════════════════════════════════════════
# FILE UPLOADER & PAGE CSS
# Injected via st.html() at the top of the render sequence.
# Suppresses the shell topbar rendered by render_page_layout so that
# only the topbar injected directly by this page is visible.
# ════════════════════════════════════════════════════════════════════

_PAGE_CSS = """
<style>

/* ── Collapse the entire shell rendered by render_page_layout ───────
   render_page_layout emits a full .app-shell wrapper via st.html().
   Our page returns "" so .workspace is empty, but the shell still
   occupies vertical space. Collapse the whole thing to zero height.
   Our own topbar + content are injected via st.html() / st.* calls
   BEFORE the shell renders, so they live outside .app-shell and
   are completely unaffected by this rule.
──────────────────────────────────────────────────────────────────── */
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

[data-testid="stBaseButton-secondary"]:active {
    transform: translateY(0px);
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

[data-testid="stFileUploaderDeleteBtn"] {
    background: white !important;
    border: 1px solid #dbe3ef !important;
    border-radius: 12px !important;
    width: 40px !important;
    height: 40px !important;
    transition: all 0.2s ease !important;
}

[data-testid="stFileUploaderDeleteBtn"]:hover {
    border-color: #ef4444 !important;
    color: #ef4444 !important;
    background: #fef2f2 !important;
}

.success-banner {
    padding: 1rem 1.25rem;
    border-radius: 14px;
    background: #ecfdf3;
    border: 1px solid #b7ebc6;
    color: #067647;
    font-weight: 600;
}

.error-banner {
    padding: 1rem 1.25rem;
    border-radius: 14px;
    background: #fef3f2;
    border: 1px solid #f7c3c0;
    color: #b42318;
    font-weight: 600;
}

.warning-banner {
    padding: 1rem 1.25rem;
    border-radius: 14px;
    background: #fffbeb;
    border: 1px solid #fde68a;
    color: #92400e;
    font-weight: 600;
}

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

.issue-row-title  { font-weight: 700; margin-bottom: 3px; }
.issue-row-action { font-size: 12px; color: #6b7280; margin-top: 4px; }

.audit-placeholder {
    padding: 2.5rem;
    border-radius: 14px;
    border: 2px dashed #e2e8f0;
    text-align: center;
    color: #94a3b8;
    font-size: 13px;
}

.audit-placeholder-title {
    font-size: 15px;
    font-weight: 700;
    color: #64748b;
    margin-bottom: 6px;
}

.stDownloadButton > button {
    background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%) !important;
    color: white !important;
    border: none !important;
    border-radius: 12px !important;
    font-weight: 700 !important;
    font-size: 0.95rem !important;
    padding: 0.75rem 1.5rem !important;
    min-height: 46px !important;
    box-shadow: 0 4px 14px rgba(37, 99, 235, 0.26) !important;
    transition: all 0.2s ease !important;
    width: 100% !important;
}

.stDownloadButton > button:hover {
    box-shadow: 0 8px 22px rgba(37, 99, 235, 0.38) !important;
    transform: translateY(-1px) !important;
}

</style>
"""


# ════════════════════════════════════════════════════════════════════
# MAIN PAGE RENDERER
# Renders sequentially using direct st.html() / st.* calls.
# Returns "" — the return value is consumed by render_page_layout
# but the HTML content is already fully rendered by this function.
# ════════════════════════════════════════════════════════════════════

def render_edb_report_creation_page(ctx: dict | None = None) -> str:
    """
    EDB Report Creation enterprise operational workspace.

    Renders the full page sequentially. The Global Platform Header (topbar)
    is rendered by render_page_layout's shell — this page does NOT inject
    a second topbar. All other sections render via direct st.html() / st.*:

        1.  st.html(page CSS)                    ← widget styling
        2.  st.html(render_page_header(...))     ← Module Header
        3.  st.html(render_content_container())  ← Upload Runtime card shell
        4.  st.file_uploader(...)                ← Upload Box (native widget)
        5.  st.html(_kpi_grid_html(...))         ← KPI Cards
        6.  st.html(render_content_container())  ← Preview Header
        7.  st.dataframe(...)                    ← Preview Table (native widget)
        8.  st.html(_workflow_state_html(...))   ← Workflow State
        9.  st.html(_governance_panel_html(...)) ← Validation Governance
        10. st.html(_export_section_html())      ← Export Runtime card shell
        11. st.download_button(...)              ← Export button (native widget)
        12. st.html(_audit_placeholder_html())   ← Audit Timeline

    Returns "" — render_page_layout discards the return value when
    this page takes ownership of direct st.* rendering.
    """

    country = (ctx or {}).get("country", "Singapore")

    # ── 1. Page CSS (topbar suppression + widget styling) ─────────────
    st.html(_PAGE_CSS)

    # ── 2. Global Platform Header ─────────────────────────────────────
    # Injected here as a native st.html() call so it renders at the TOP
    # of the page — before the shell's st.html(full_html) which fires last.
    # The shell's .app-shell block is fully hidden via CSS — it renders
    # empty (our page returns "") and would otherwise leave a large blank
    # space below the Audit Timeline.
    st.html(get_topbar_html())

    # ── 3. Module Header ──────────────────────────────────────────────
    st.html(
        render_page_header(
            "EDB Report Creation",
            subtitle=f"{country} · Employment Data for Banking · Payroll Governance Runtime",
        )
    )

    # ── 4. Upload Runtime card shell ──────────────────────────────────
    st.html(
        render_content_container(
            "",
            title="Upload Runtime",
            subtitle="PAYHISTORY file intake",
        )
    )

    # ── 5. Upload Box (native widget) ─────────────────────────────────
    uploaded_file = st.file_uploader(
        "Upload PAYHISTORY File",
        type=["xlsx", "csv"],
        label_visibility="collapsed",
    )

    # ── Idle state ────────────────────────────────────────────────────
    if not uploaded_file:
        st.html(_idle_kpis_html())
        st.html(_idle_workflow_state_html())
        st.html(_audit_placeholder_html())
        return ""

    # ── File intake ───────────────────────────────────────────────────
    try:
        if uploaded_file.name.endswith(".csv"):
            raw_df = pd.read_csv(uploaded_file, dtype=str)
        else:
            raw_df = pd.read_excel(uploaded_file, header=5, dtype=str)
        raw_df.columns = raw_df.columns.str.strip()
    except Exception as exc:
        st.html(
            render_content_container(
                f'<div class="error-banner">File could not be parsed: {exc}</div>',
                title="Upload Runtime",
                subtitle="Intake failure",
            )
        )
        return ""

    # ── Runtime Execution ─────────────────────────────────────────────
    processor = EDBProcessor()
    with st.spinner("Running EDB processing runtime…"):
        result: EDBProcessingResult = processor.execute(raw_df)

    # ── 6. KPI Cards ──────────────────────────────────────────────────
    st.html(_kpi_grid_html(result, uploaded_file.name))

    # ── 7 & 8. Preview Header + Preview Table ─────────────────────────
    if result.summary_dataframe is not None:
        st.html(
            render_content_container(
                "",
                title="EDB Summary Preview",
                subtitle="Runtime-generated company headcount report",
            )
        )
        # Coerce all columns to string — EDBProcessor may produce mixed-type
        # (str + int) object columns that PyArrow cannot serialise.
        safe_df = result.summary_dataframe.astype(str)
        st.dataframe(safe_df, use_container_width=True, height=300)

    # ── 9. Workflow State ─────────────────────────────────────────────
    st.html(_workflow_state_html(result.workflow_state))

    # ── 10. Validation Governance ─────────────────────────────────────
    st.html(_governance_panel_html(result))

    # ── 11 & 12. Export Runtime card shell + Download button ──────────
    if result.export_file is not None and result.workflow_state != "VALIDATION_FAILED":
        st.html(_export_section_html())
        st.download_button(
            label     = "⬇️  Download Corporate Styled EDB Report",
            data      = result.export_file,
            file_name = "EDB_Corporate_Styled.xlsx",
            mime      = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    # ── 13. Audit Timeline ────────────────────────────────────────────
    st.html(_audit_placeholder_html())

    return ""


# ════════════════════════════════════════════════════════════════════
# HTML BUILDERS — return strings, no st.* calls
# ════════════════════════════════════════════════════════════════════

def _idle_kpis_html() -> str:
    kpi_cards = [
        {"title": "Total Employees",     "value": "—", "icon": "👤", "subtitle": "Awaiting upload"},
        {"title": "Eligible Records",    "value": "—", "icon": "✔",  "subtitle": "Post-validation"},
        {"title": "Companies Processed", "value": "—", "icon": "🏢", "subtitle": "Runtime grouping"},
        {"title": "Validation",          "value": "—", "icon": "🛡️", "subtitle": "Governance gate"},
    ]
    return render_kpi_grid(kpi_cards)


def _idle_workflow_state_html() -> str:
    return render_content_container(
        '<div class="placeholder-box placeholder-medium">'
        'Upload a PAYHISTORY file to initiate the EDB processing runtime.'
        '</div>',
        title="Workflow State",
        subtitle="Enterprise operational lifecycle",
    )


def _kpi_grid_html(result: EDBProcessingResult, filename: str) -> str:
    validation = result.validation_result
    companies = 0
    if result.summary_dataframe is not None:
        companies = max(0, len(result.summary_dataframe) - 1)

    validation_label = (
        "Passed" if validation.is_valid
        else f"{len(validation.blocker_errors + validation.critical_errors)} Issues"
    )

    kpi_cards = [
        {"title": "Total Employees",     "value": f"{result.total_records:,}",    "icon": "👤", "subtitle": f"Source: {filename}"},
        {"title": "Eligible Records",    "value": f"{result.eligible_records:,}", "icon": "✔",  "subtitle": "Post-validation"},
        {"title": "Companies Processed", "value": f"{companies:,}",               "icon": "🏢", "subtitle": "Runtime grouping"},
        {"title": "Validation",          "value": validation_label,               "icon": "🛡️", "subtitle": "Governance gate"},
    ]
    return render_kpi_grid(kpi_cards)


def _workflow_state_html(workflow_state: str) -> str:
    state_map = {
        "VALIDATION_FAILED": ("failed",   "🔴", "VALIDATION FAILED",
            "Blocking errors were detected. Resolve issues and re-upload."),
        "REVIEW_PENDING":    ("review",   "🟡", "REVIEW PENDING",
            "Critical issues detected. Workflow is awaiting human review."),
        "APPROVAL_PENDING":  ("approved", "🟢", "APPROVAL PENDING",
            "Validation passed. EDB report is ready for payroll approval."),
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


def _governance_panel_html(result: EDBProcessingResult) -> str:
    validation = result.validation_result
    has_issues = validation.blocker_errors or validation.critical_errors or validation.warnings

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

    subtitle_parts = []
    if validation.blocker_errors:
        subtitle_parts.append(f"{len(validation.blocker_errors)} blocker(s)")
    if validation.critical_errors:
        subtitle_parts.append(f"{len(validation.critical_errors)} critical")
    if validation.warnings:
        subtitle_parts.append(f"{len(validation.warnings)} warning(s)")

    return render_content_container(
        rows_html,
        title="Validation Governance",
        subtitle=" · ".join(subtitle_parts),
    )


def _export_section_html() -> str:
    inner = """
    <div style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;">
        <div style="font-size:2.4rem;line-height:1;flex-shrink:0;">📊</div>
        <div>
            <div style="font-size:15px;font-weight:700;color:#0f172a;margin-bottom:4px;">
                Corporate Styled EDB Report
            </div>
            <div style="font-size:12px;color:#64748b;line-height:1.55;">
                Two-sheet Excel workbook &nbsp;·&nbsp;
                EDB Summary + Working Sheet &nbsp;·&nbsp;
                Corporate formatting with Calibri, alternating rows, and branded headers
            </div>
        </div>
    </div>
    """
    return render_content_container(
        inner,
        title="Export Runtime",
        subtitle="Corporate workbook generation",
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
    </div>
    """
    return render_content_container(
        inner,
        title="Audit Timeline",
        subtitle="Immutable runtime action history",
    )