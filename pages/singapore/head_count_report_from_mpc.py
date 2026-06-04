"""
pages/singapore/head_count_report_from_mpc.py
──────────────────────────────────────────────
Singapore › Head Count Report from MPC

Enterprise page renderer integrated into the HR Operations Platform.

Architecture compliance
────────────────────────
✅ Fully sequential st.html() / st.* rendering — no placeholders.
✅ get_topbar_html() injected first via st.html(); shell duplicate hidden via CSS.
✅ generate_mpc_headcount_report() is the single business logic call.
✅ Zero business logic in this file.
✅ Returns "" — consumed by render_page_layout (html string ignored).

Runtime flow
────────────
Sidebar → Page Registry → Router → render_head_count_report_from_mpc_page()
    → generate_mpc_headcount_report()
    → MPC Processor (Validator → Schema Detector → Allocation Engine → Analytics → Exporter)
    → MPCHeadCountResult
    → Sequential st.html() / st.* rendering

Session state key: "mpc_headcount_result"
    Stores: pivot_df, excel_bytes, metrics
"""

from __future__ import annotations

import streamlit as st
import pandas as pd

from core.business_logic.mpc_headcount import generate_mpc_headcount_report

from components.topbar.topbar import get_topbar_html
from components.layout.section_header import render_page_header
from components.layout.content_container import render_content_container
from components.cards.kpi_card import render_kpi_grid


# ════════════════════════════════════════════════════════════════════
# PAGE CSS
# Suppresses the app-shell rendered by render_page_layout and
# applies consistent widget styling matching platform standards.
# ════════════════════════════════════════════════════════════════════

_PAGE_CSS = """
<style>

/* ── Collapse the shell rendered by render_page_layout ─────────────
   This page takes full ownership of rendering via direct st.html()
   and st.* calls. The shell is hidden to prevent a blank region
   appearing below the page content.
──────────────────────────────────────────────────────────────────── */
.app-shell {
    display: none !important;
}

/* ── File uploader ──────────────────────────────────────────────── */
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

/* ── Process button ─────────────────────────────────────────────── */
.stButton > button {
    background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%) !important;
    color: white !important;
    border: none !important;
    border-radius: 12px !important;
    font-weight: 700 !important;
    font-size: 0.95rem !important;
    min-height: 46px !important;
    box-shadow: 0 4px 14px rgba(37, 99, 235, 0.26) !important;
    transition: all 0.2s ease !important;
}

.stButton > button:hover {
    box-shadow: 0 8px 22px rgba(37, 99, 235, 0.38) !important;
    transform: translateY(-1px) !important;
}

/* ── Download button ────────────────────────────────────────────── */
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

/* ── Text input (search) ────────────────────────────────────────── */
.stTextInput input {
    border-radius: 12px !important;
    border: 1px solid #dbe3ef !important;
    background: white !important;
    font-size: 0.95rem !important;
}

/* ── Metric cards ───────────────────────────────────────────────── */
[data-testid="stMetric"] {
    background: white !important;
    border: 1px solid #e5eaf3 !important;
    border-radius: 16px !important;
    padding: 18px 20px !important;
    box-shadow: 0 4px 16px rgba(15, 23, 42, 0.04) !important;
}

/* ── Alerts ─────────────────────────────────────────────────────── */
[data-testid="stAlert"] {
    background: white !important;
    border-radius: 14px !important;
    border: 1px solid #e5eaf3 !important;
    border-left: 4px solid #2563eb !important;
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

</style>
"""


# ════════════════════════════════════════════════════════════════════
# MAIN PAGE RENDERER
# ════════════════════════════════════════════════════════════════════

def render_head_count_report_from_mpc_page(ctx: dict | None = None) -> str:
    """
    Head Count Report from MPC — enterprise operational workspace.

    Renders the full page sequentially via direct st.html() / st.* calls.
    The app-shell rendered by render_page_layout is suppressed via CSS.

    Render sequence:
        1.  st.html(page CSS)                     ← shell suppression + widget styling
        2.  st.html(get_topbar_html())             ← Global Platform Header
        3.  st.html(render_page_header(...))       ← Module Header
        4.  st.html(render_content_container())    ← Upload Runtime card shell
        5.  st.file_uploader(...)                  ← Upload Box (native widget)
        6.  [idle state] idle KPIs + placeholder   ← shown before upload
        7.  [active] file preview dataframe        ← 5-row preview
        8.  [active] process button                ← trigger engine
        9.  [results] KPI grid                     ← workforce analytics
        10. [results] search input + matrix        ← allocation matrix
        11. [results] export card + download btn   ← Excel export

    Returns "" — render_page_layout discards the return value.
    """
    country = (ctx or {}).get("country", "Singapore")

    # ── 1. Page CSS ────────────────────────────────────────────────────────────
    st.html(_PAGE_CSS)

    # ── 2. Global Platform Header ──────────────────────────────────────────────
    st.html(get_topbar_html())

    # ── 3. Module Header ───────────────────────────────────────────────────────
    st.html(
        render_page_header(
            "Head Count Report from MPC",
            subtitle=f"{country} · Workforce Allocation Intelligence · MPC Matrix Runtime",
        )
    )

    # ── 4. Upload Runtime card shell ───────────────────────────────────────────
    st.html(
        render_content_container(
            "",
            title="MPC Upload Runtime",
            subtitle="Workforce report file intake",
        )
    )

    # ── 5. Upload Box (native widget) ──────────────────────────────────────────
    mpc_file = st.file_uploader(
        "Upload MPC Report",
        type=["xlsx"],
        label_visibility="collapsed",
        key="mpc_hc_upload",
    )

    # ── 6. Idle state ──────────────────────────────────────────────────────────
    if not mpc_file:
        st.html(_idle_kpis_html())
        st.html(_idle_placeholder_html())
        return ""

    # ── 7. File Preview ────────────────────────────────────────────────────────
    try:
        preview_df = pd.read_excel(mpc_file, nrows=5)
        mpc_file.seek(0)

        st.html(
            render_content_container(
                "",
                title="File Preview",
                subtitle="First 5 rows of uploaded MPC report",
            )
        )
        st.dataframe(preview_df, use_container_width=True, hide_index=True, height=220)

    except Exception as exc:
        st.html(
            render_content_container(
                f'<div class="error-banner">Preview failed: {exc}</div>',
                title="File Preview",
                subtitle="Read error",
            )
        )
        return ""

    # ── 8. Process button ──────────────────────────────────────────────────────
    st.html(
        render_content_container(
            "",
            title="Workforce Engine",
            subtitle="MPC allocation matrix processor",
        )
    )

    run_btn = st.button(
        "▶  Process Head Count Matrix",
        use_container_width=True,
        key="mpc_hc_run",
    )

    # ── Engine execution ───────────────────────────────────────────────────────
    if run_btn:
        with st.spinner("Generating workforce allocation matrix…"):
            try:
                result = generate_mpc_headcount_report(mpc_file)
                st.session_state["mpc_headcount_result"] = {
                    "pivot_df":    result.pivot_df,
                    "excel_bytes": result.excel_bytes,
                    "metrics":     result.metrics.as_dict(),
                }
            except Exception as exc:
                st.html(
                    f'<div class="error-banner">Head Count generation failed: {exc}</div>'
                )
                return ""

    # ── Guard: no results yet ──────────────────────────────────────────────────
    if "mpc_headcount_result" not in st.session_state:
        return ""

    result_state = st.session_state["mpc_headcount_result"]
    pivot_df    = result_state["pivot_df"]
    excel_bytes = result_state["excel_bytes"]
    metrics     = result_state["metrics"]

    # ── 9. Workforce Analytics KPIs ────────────────────────────────────────────
    st.html(_kpi_grid_html(metrics))

    # ── 10. Allocation Matrix Preview ──────────────────────────────────────────
    st.html(
        render_content_container(
            "",
            title="Allocation Matrix",
            subtitle="Cost Allocation Cost Center × Company workforce distribution",
        )
    )

    search = st.text_input(
        "Search Cost Allocation / Cost Center",
        placeholder="e.g. Apparel or Finance",
        key="mpc_hc_search",
    )

    view_df = pivot_df.copy()
    if search:
        mask    = view_df.apply(lambda row: search.lower() in str(row).lower(), axis=1)
        view_df = view_df[mask]

    st.dataframe(view_df, use_container_width=True, hide_index=True, height=480)
    st.caption(f"Showing {len(view_df):,} of {len(pivot_df):,} rows")

    # ── 11. Export Runtime ─────────────────────────────────────────────────────
    st.html(_export_section_html(metrics))

    st.download_button(
        label="⬇️  Download SG_Head_Count_Matrix.xlsx",
        data=excel_bytes,
        file_name="SG_Head_Count_Matrix.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

    return ""


# ════════════════════════════════════════════════════════════════════
# HTML BUILDERS — return strings only, no st.* calls
# ════════════════════════════════════════════════════════════════════

def _idle_kpis_html() -> str:
    kpi_cards = [
        {"title": "Total Head Count",  "value": "—", "icon": "👥", "subtitle": "Awaiting upload"},
        {"title": "Companies",         "value": "—", "icon": "🏢", "subtitle": "MPC column detection"},
        {"title": "Allocation Rows",   "value": "—", "icon": "📋", "subtitle": "Cost centre entries"},
    ]
    return render_kpi_grid(kpi_cards)


def _idle_placeholder_html() -> str:
    return render_content_container(
        '<div class="audit-placeholder">'
        '<div class="audit-placeholder-title">Workforce Engine — Standby</div>'
        '<div>Upload an MPC report (.xlsx) above to initiate the '
        'workforce allocation matrix runtime.</div>'
        '</div>',
        title="Workforce Engine",
        subtitle="MPC allocation matrix processor",
    )


def _kpi_grid_html(metrics: dict) -> str:
    kpi_cards = [
        {
            "title":    "Total Head Count",
            "value":    f"{metrics['total_headcount']:,.2f}",
            "icon":     "👥",
            "subtitle": "Grand total FTE allocation",
        },
        {
            "title":    "Companies",
            "value":    f"{metrics['num_companies']:,}",
            "icon":     "🏢",
            "subtitle": "Distinct company columns",
        },
        {
            "title":    "Allocation Rows",
            "value":    f"{metrics['num_rows']:,}",
            "icon":     "📋",
            "subtitle": "Cost Allocation Cost Center entries",
        },
    ]
    return render_kpi_grid(kpi_cards)


def _export_section_html(metrics: dict) -> str:
    inner = f"""
    <div style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;">
        <div style="font-size:2.4rem;line-height:1;flex-shrink:0;">📊</div>
        <div>
            <div style="font-size:15px;font-weight:700;color:#0f172a;margin-bottom:4px;">
                Singapore Head Count Matrix
            </div>
            <div style="font-size:12px;color:#64748b;line-height:1.55;">
                Corporate-styled Excel workbook &nbsp;·&nbsp;
                {metrics['num_companies']} companies &nbsp;·&nbsp;
                {metrics['num_rows']} cost centre rows &nbsp;·&nbsp;
                Calibri formatting with alternating rows and freeze panes
            </div>
        </div>
    </div>
    """
    return render_content_container(
        inner,
        title="Export Runtime",
        subtitle="Corporate workbook generation",
    )