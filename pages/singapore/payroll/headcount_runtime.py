"""
pages/singapore/payroll/headcount_runtime.py
─────────────────────────────────────────────
Payroll Headcount Runtime — Enterprise Operational Workspace.

Page responsibilities (STRICTLY)
──────────────────────────────────
1. Render enterprise workspace UI using the shared component system
   (render_page_header, render_kpi_grid, render_content_container)
   matching the visual language of variance_runtime.py and edb_report_creation.py.
2. Handle dual file upload interaction via st.file_uploader.
3. Call generate_headcount_report() — NO business logic in this file.
4. Display runtime results: KPI grid, employee dataset, missing mappings, export.

Architecture compliance
───────────────────────
✅ Fully sequential st.html() / st.* rendering — no placeholders.
✅ get_topbar_html() injected first via st.html(); shell duplicate hidden via CSS.
✅ generate_headcount_report() is the single orchestration call.
✅ Zero business logic in this file.
✅ Returns "" — consumed by render_page_layout (html string ignored).
"""

from __future__ import annotations

import logging

import streamlit as st
import pandas as pd

from core.business_logic.headcount import generate_headcount_report

logger = logging.getLogger(__name__)

# ── Known header indicators for both Payroll and MPC files (lowercase) ────────
# Covers common column names found in Singapore payroll exports and MPC reports.
# Used by detect_header_row() to locate the true header row in files that have
# report metadata rows above the actual column headers.
_HEADER_INDICATORS: set[str] = {
    # Payroll — employee identity columns
    "emp no", "employee id", "emp id", "employee no",
    "emp name", "employee name",
    "personnel no", "personnel number",
    "staff id", "nric", "ic no",
    # MPC — operating group columns
    "operating group", "operatinggroup",
    "org group", "business group",
    "division", "department", "dept",
    "cost centre", "cost center",
}


def detect_header_row(uploaded_file, max_scan_rows: int = 20) -> pd.DataFrame:
    """
    Detect the true header row in an Excel file that may contain report
    metadata rows above the actual column headers, then return a clean
    DataFrame with no metadata rows and no duplicate columns.

    Steps
    -----
    1. Load raw Excel with header=None so pandas makes no header assumption.
    2. Scan the first *max_scan_rows* rows for any known header indicator.
    3. Seek file back to byte 0.
    4. Reload with skiprows=range(header_row) + header=0:
       - Metadata rows above the header are discarded entirely.
       - The header row becomes column names.
       - No junk rows survive into the DataFrame body.
    5. Drop duplicate columns (keep first), which prevents
       df[col] returning a DataFrame instead of a Series and causing
       "'DataFrame' object has no attribute 'str'" in the validator.

    If no indicator is found the file is loaded with pandas defaults
    (header=0, no rows skipped), preserving behaviour for well-formed files.

    Parameters
    ----------
    uploaded_file : Streamlit UploadedFile (or any file-like accepted by
                    pd.read_excel)
    max_scan_rows : how many rows to inspect before giving up (default 20)

    Returns
    -------
    pd.DataFrame with correct header, clean data rows, and unique column names.
    """
    # Step 1 – raw load without any header assumption
    raw_df = pd.read_excel(uploaded_file, header=None)

    # Step 2 – scan for first row containing a known indicator
    header_row: int = 0  # fallback: pandas default (row 0 is header)
    scan_limit = min(max_scan_rows, len(raw_df))

    for row_idx in range(scan_limit):
        row_values = [
            str(v).strip().lower()
            for v in raw_df.iloc[row_idx].tolist()
            if v is not None and str(v).strip()
        ]
        if any(cell in _HEADER_INDICATORS for cell in row_values):
            header_row = row_idx
            break

    logger.info("Detected header row: %d", header_row)

    # Step 3 – seek back so pandas can re-read from the beginning
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)

    # Step 4 – reload: skip all metadata rows, use true header as column names
    df = pd.read_excel(
        uploaded_file,
        skiprows=range(header_row),  # range(0) == nothing skipped for clean files
        header=0,
    )

    # Step 5 – alias-aware column deduplication (keep first occurrence).
    #
    # Two failure modes both cause "'DataFrame' object has no attribute 'str'":
    #
    # Mode A — Raw duplicates: Excel has two cells both named "Emp No".
    #   → after lowercasing: ["emp no", "emp no"]
    #   → after alias:       ["employee_id", "employee_id"]
    #   → df["employee_id"] returns a DataFrame → .str fails
    #
    # Mode B — Alias collision: Excel has "Emp No" AND a column already named
    #   "employee_id" (canonical name present alongside its alias).
    #   → raw names are different, so ~df.columns.duplicated() misses this
    #   → after alias: ["employee_id", ..., "employee_id"] → same crash
    #
    # Fix: project every column through the combined alias map to its canonical
    # name, then keep only the first column that maps to each canonical name.
    # This catches both Mode A and Mode B at the ingestion boundary before
    # the validator ever sees the DataFrame.
    _ALL_ALIASES: dict[str, str] = {
        # payroll — employee id
        "employee id": "employee_id", "emp id": "employee_id",
        "emp_id": "employee_id", "emp no": "employee_id",
        "employee no": "employee_id", "employee number": "employee_id",
        "personnel no": "employee_id", "personnel number": "employee_id",
        "staff id": "employee_id", "staff_id": "employee_id",
        "employeeid": "employee_id", "id": "employee_id",
        # payroll — employee name
        "employee name": "employee_name", "emp name": "employee_name",
        "emp_name": "employee_name", "name": "employee_name",
        "full name": "employee_name", "full_name": "employee_name",
        "staff name": "employee_name", "staff_name": "employee_name",
        "employeename": "employee_name",
        # mpc — operating group
        "operating group": "operating_group", "operatinggroup": "operating_group",
        "org group": "operating_group", "org_group": "operating_group",
        "business group": "operating_group", "business_group": "operating_group",
        "division": "operating_group", "department": "operating_group",
        "dept": "operating_group", "cost centre": "operating_group",
        "cost_centre": "operating_group", "cost center": "operating_group",
        "cost_center": "operating_group", "group": "operating_group",
    }

    cols_lower = [str(c).strip().lower() for c in df.columns]
    cols_canonical = [_ALL_ALIASES.get(c, c) for c in cols_lower]

    seen_canonical: set[str] = set()
    keep_indices: list[int] = []
    for idx, canon in enumerate(cols_canonical):
        if canon not in seen_canonical:
            seen_canonical.add(canon)
            keep_indices.append(idx)

    n_dropped = len(df.columns) - len(keep_indices)
    if n_dropped:
        dropped_names = [df.columns[i] for i in range(len(df.columns)) if i not in keep_indices]
        logger.warning(
            "Dropped %d column(s) that would alias to an already-present canonical name: %s. "
            "This prevents 'DataFrame has no attribute str' in the validator.",
            n_dropped,
            dropped_names,
        )
        df = df.iloc[:, keep_indices]

    logger.info("Detected columns: %s", list(df.columns))
    logger.info("DataFrame shape: %s", df.shape)
    return df

from components.topbar.topbar import get_topbar_html
from components.layout.section_header import render_page_header
from components.layout.content_container import render_content_container
from components.cards.kpi_card import render_kpi_grid


WORKFLOW_ID = "headcount_runtime"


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

/* ── Primary / process button ───────────────────────────────────── */
[data-testid="stBaseButton-primary"] {
    background: linear-gradient(135deg, #7c3aed 0%, #6d28d9 100%) !important;
    color: white !important;
    border: none !important;
    border-radius: 12px !important;
    font-weight: 700 !important;
    font-size: 0.95rem !important;
    padding: 0.75rem 1.5rem !important;
    min-height: 46px !important;
    box-shadow: 0 4px 14px rgba(124, 58, 237, 0.28) !important;
    transition: all 0.2s ease !important;
}

[data-testid="stBaseButton-primary"]:hover {
    background: linear-gradient(135deg, #6d28d9 0%, #5b21b6 100%) !important;
    transform: translateY(-1px);
    box-shadow: 0 6px 18px rgba(124, 58, 237, 0.38) !important;
}

/* ── Search text input ──────────────────────────────────────────── */
[data-testid="stTextInput"] input {
    border-radius: 10px !important;
    border-color: #dbe3ef !important;
    font-size: 0.9rem !important;
}

/* ── Upload label badges ────────────────────────────────────────── */
.hc-upload-label {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 10px;
}
.hc-upload-label-text {
    font-size: 14px;
    font-weight: 700;
    color: #0f172a;
}
.hc-upload-caption {
    font-size: 12px;
    color: #64748b;
    margin-top: -6px;
    margin-bottom: 10px;
}

/* ── Status pills ───────────────────────────────────────────────── */
.hc-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 5px 14px;
    border-radius: 100px;
    font-size: 11.5px;
    font-weight: 700;
    letter-spacing: 0.05em;
    text-transform: uppercase;
}
.hc-pill.ready   { background: #d1fae5; color: #065f46; }
.hc-pill.waiting { background: #f1f5f9; color: #475569; }
.hc-pill.warning { background: #fef3c7; color: #92400e; }
.hc-pill.error   { background: #fee2e2; color: #991b1b; }

/* ── Missing mapping banner ─────────────────────────────────────── */
.hc-missing-banner {
    background: linear-gradient(135deg, #fef3c7 0%, #fde68a 100%);
    border: 1px solid #f59e0b;
    border-left: 4px solid #d97706;
    border-radius: 10px;
    padding: 14px 18px;
    display: flex;
    align-items: center;
    gap: 14px;
    margin-bottom: 1rem;
}
.hc-missing-banner-icon { font-size: 22px; flex-shrink: 0; }
.hc-missing-banner-title {
    font-size: 14px;
    font-weight: 700;
    color: #78350f;
    margin-bottom: 3px;
}
.hc-missing-banner-sub {
    font-size: 12px;
    color: #92400e;
    line-height: 1.5;
}

/* ── All-clear banner ───────────────────────────────────────────── */
.hc-clear-banner {
    background: #d1fae5;
    border: 1px solid #6ee7b7;
    border-left: 4px solid #059669;
    border-radius: 10px;
    padding: 14px 18px;
    display: flex;
    align-items: center;
    gap: 14px;
    margin-bottom: 1rem;
}
.hc-clear-banner-icon  { font-size: 22px; flex-shrink: 0; }
.hc-clear-banner-title {
    font-size: 14px;
    font-weight: 700;
    color: #064e3b;
}

/* ── Upload divider ─────────────────────────────────────────────── */
.hc-upload-divider {
    width: 1px;
    background: #e2e8f0;
    align-self: stretch;
    margin: 0 8px;
}

/* ── Section analytics label ────────────────────────────────────── */
.hc-analytics-label {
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

def render_headcount_runtime_page(ctx: dict | None = None) -> str:
    """
    Render the Payroll Headcount Runtime workspace.

    Called by page_registry / router. Returns "" — all rendering
    happens via st.html() and st.* calls directly.
    """

    # ── 1. CSS + Topbar ───────────────────────────────────────────
    st.html(_PAGE_CSS + get_topbar_html())

    # ── 2. Module Header ──────────────────────────────────────────
    st.html(
        render_page_header(
            "Payroll Headcount Runtime",
            subtitle="Employee ID Standardisation · Operating Group Mapping · Reconciliation Intelligence · Singapore Payroll Operations",
            breadcrumbs=[
                ("Singapore", "singapore"),
                ("Payroll", "payroll"),
                ("Payroll Headcount Runtime", "payroll_headcount_runtime"),
            ],
        )
    )

    # ── 3. Idle KPI grid (before upload) ─────────────────────────
    st.html(_idle_kpis_html())

    # ── 4. Upload Runtime ─────────────────────────────────────────
    st.html(
        render_content_container(
            _upload_instructions_html(),
            title="Upload Runtime",
            subtitle="Payroll Report · MPC Report · .xlsx",
        )
    )

    col_pay, col_mpc = st.columns(2, gap="large")

    with col_pay:
        st.html(
            '<div class="hc-upload-label">'
            '<span style="font-size:20px;">📋</span>'
            '<span class="hc-upload-label-text">Payroll Report</span>'
            '</div>'
            '<div class="hc-upload-caption">Extract: Employee ID · Employee Name · .xlsx</div>'
        )
        payroll_file = st.file_uploader(
            "Payroll Report",
            type=["xlsx"],
            label_visibility="collapsed",
            key=f"{WORKFLOW_ID}_payroll",
        )

    with col_mpc:
        st.html(
            '<div class="hc-upload-label">'
            '<span style="font-size:20px;">🗂️</span>'
            '<span class="hc-upload-label-text">MPC Report</span>'
            '</div>'
            '<div class="hc-upload-caption">Extract: Employee ID · Operating Group · .xlsx</div>'
        )
        mpc_file = st.file_uploader(
            "MPC Report",
            type=["xlsx"],
            label_visibility="collapsed",
            key=f"{WORKFLOW_ID}_mpc",
        )

    # ── 5. Load DataFrames ────────────────────────────────────────
    payroll_df: pd.DataFrame | None = None
    mpc_df: pd.DataFrame | None = None

    if payroll_file is not None:
        try:
            payroll_df = detect_header_row(payroll_file)
            st.html(_file_ready_pill_html(payroll_file.name, len(payroll_df)))
        except Exception as exc:
            st.error(f"❌ Payroll Report load failed: {exc}")

    if mpc_file is not None:
        try:
            mpc_df = detect_header_row(mpc_file)
            st.html(_file_ready_pill_html(mpc_file.name, len(mpc_df), label="MPC"))
        except Exception as exc:
            st.error(f"❌ MPC Report load failed: {exc}")

    # ── 6. Idle guard ─────────────────────────────────────────────
    both_ready = payroll_df is not None and mpc_df is not None

    if not both_ready:
        st.html(_idle_state_html(payroll_file is not None, mpc_file is not None))
        return ""

    # ── 7. Processing Action Strip ────────────────────────────────
    st.html(_action_strip_html())

    _, btn_col = st.columns([3, 1])
    with btn_col:
        run_clicked = st.button(
            "▶  Process Headcount",
            key=f"{WORKFLOW_ID}_run",
            type="primary",
            use_container_width=True,
        )

    if run_clicked:
        with st.spinner("Running Payroll Headcount Runtime…"):
            try:
                detail_df, excel_bytes, metrics = generate_headcount_report(
                    payroll_df,
                    mpc_df,
                )
                st.session_state[f"{WORKFLOW_ID}_result"] = {
                    "detail_df":   detail_df,
                    "excel_bytes": excel_bytes,
                    "metrics":     metrics,
                }
            except Exception as exc:
                st.session_state.pop(f"{WORKFLOW_ID}_result", None)
                st.html(_error_panel_html(str(exc)))
                return ""

    # ── 8. Results ────────────────────────────────────────────────
    result_key = f"{WORKFLOW_ID}_result"
    if result_key not in st.session_state:
        return ""

    result    = st.session_state[result_key]
    detail_df = result["detail_df"]
    excel_bytes = result["excel_bytes"]
    metrics   = result["metrics"]

    # ── 9. KPI Runtime Grid ───────────────────────────────────────
    st.html(_kpi_grid_html(metrics))

    # ── 10. Employee Dataset Runtime ──────────────────────────────
    st.html(
        render_content_container(
            "",
            title="Employee Detail Runtime",
            subtitle="Employee ID · Employee Name · Operating Group · Full reconciliation dataset",
        )
    )

    search_query = st.text_input(
        "Search employee",
        placeholder="Employee ID or Name…",
        key=f"{WORKFLOW_ID}_search",
        label_visibility="collapsed",
    )

    view_df = detail_df.copy()
    if search_query:
        mask = view_df.apply(
            lambda row: search_query.lower() in str(row).lower(), axis=1
        )
        view_df = view_df[mask]

    st.dataframe(
        _style_detail_df(view_df),
        use_container_width=True,
        hide_index=True,
        height=min(520, 60 + len(view_df) * 38),
    )

    # ── 11. Missing Mapping Governance Section ────────────────────
    missing_count = int(metrics.get("missing", 0))

    if missing_count > 0:
        missing_df = detail_df[
            detail_df["Operating Group"] == "Unassigned"
        ].reset_index(drop=True)

        st.html(
            render_content_container(
                _missing_banner_html(missing_count),
                title="Governance — Missing Mapping",
                subtitle="Employees with no Operating Group match in MPC Report",
            )
        )

        st.dataframe(
            missing_df,
            use_container_width=True,
            hide_index=True,
            height=min(360, 60 + len(missing_df) * 38),
        )
    else:
        st.html(
            render_content_container(
                _clear_banner_html(),
                title="Governance — Mapping Status",
                subtitle="Operating Group coverage across all employees",
            )
        )

    # ── 12. Export Runtime ────────────────────────────────────────
    st.html(_export_section_html(metrics))

    st.download_button(
        label="⬇️  Download SG_Payroll_Headcount.xlsx",
        data=excel_bytes,
        file_name="SG_Payroll_Headcount.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=f"{WORKFLOW_ID}_download",
    )

    return ""


# ════════════════════════════════════════════════════════════════════
# DATAFRAME STYLER
# ════════════════════════════════════════════════════════════════════

def _style_detail_df(df: pd.DataFrame):
    """Apply conditional styling to the employee detail table."""
    def _style(df_: pd.DataFrame) -> pd.DataFrame:
        styles = pd.DataFrame("", index=df_.index, columns=df_.columns)
        if "Operating Group" in df_.columns:
            unassigned_mask = df_["Operating Group"] == "Unassigned"
            for col in df_.columns:
                styles.loc[unassigned_mask, col] = "background-color:#fef9ec; color:#92400e;"
        return styles

    return df.style.apply(_style, axis=None)


# ════════════════════════════════════════════════════════════════════
# HTML BUILDERS — return strings, no st.* calls
# ════════════════════════════════════════════════════════════════════

def _idle_kpis_html() -> str:
    kpi_cards = [
        {"title": "Total Employees",   "value": "—", "icon": "👥", "subtitle": "Awaiting Payroll upload"},
        {"title": "Employees Mapped",  "value": "—", "icon": "✅", "subtitle": "Pending MPC reconciliation"},
        {"title": "Missing Org Group", "value": "—", "icon": "⚠️", "subtitle": "Governance pending"},
        {"title": "Mapping %",         "value": "—", "icon": "📊", "subtitle": "Coverage intelligence"},
    ]
    return render_kpi_grid(kpi_cards)


def _kpi_grid_html(metrics: dict) -> str:
    total   = metrics.get("total", 0)
    mapped  = metrics.get("mapped", 0)
    missing = metrics.get("missing", 0)
    pct     = metrics.get("mapping_pct", 0.0)

    pct_label    = f"{pct:.1f}%"
    pct_positive = pct >= 90

    kpi_cards = [
        {
            "title":    "Total Employees",
            "value":    f"{total:,}",
            "icon":     "👥",
            "subtitle": "Records from Payroll Report",
        },
        {
            "title":          "Employees Mapped",
            "value":          f"{mapped:,}",
            "icon":           "✅",
            "delta":          pct_label,
            "delta_positive": pct_positive,
            "subtitle":       "Matched to Operating Group",
        },
        {
            "title":       "Missing Org Group",
            "value":       f"{missing:,}",
            "icon":        "⚠️",
            "badge_label": "Action Required" if missing > 0 else "All Clear",
            "badge_type":  "warning" if missing > 0 else "success",
            "subtitle":    "No MPC match — Unassigned",
        },
        {
            "title":          "Mapping Coverage",
            "value":          pct_label,
            "icon":           "📊",
            "delta":          "Full coverage" if pct == 100 else f"{missing} unmapped",
            "delta_positive": pct == 100,
            "subtitle":       "% of payroll mapped to MPC",
        },
    ]
    return render_kpi_grid(kpi_cards)


def _upload_instructions_html() -> str:
    return """
<div style="
    background: linear-gradient(135deg, #eff6ff 0%, #f8fafc 100%);
    border: 1px solid #bfdbfe;
    border-radius: 10px;
    padding: 12px 16px;
    font-size: 13px;
    color: #1e40af;
    margin-bottom: 16px;
    display: flex;
    align-items: center;
    gap: 10px;
">
    <span style="font-size:18px;flex-shrink:0;">ℹ️</span>
    <span>
        Upload both files to enable the reconciliation engine.
        Employee IDs will be standardised automatically before merging.
    </span>
</div>
"""


def _file_ready_pill_html(filename: str, rows: int, label: str = "Payroll") -> str:
    return f"""
<div style="margin-top:8px;margin-bottom:4px;">
    <span class="hc-pill ready">✅ {label} — {filename} &nbsp;·&nbsp; {rows:,} rows</span>
</div>
"""


def _idle_state_html(payroll_loaded: bool, mpc_loaded: bool) -> str:
    pay_status = "ready" if payroll_loaded else "waiting"
    pay_label  = "Payroll Report — Loaded" if payroll_loaded else "Payroll Report — Awaiting upload"
    mpc_status = "ready" if mpc_loaded else "waiting"
    mpc_label  = "MPC Report — Loaded" if mpc_loaded else "MPC Report — Awaiting upload"

    inner = f"""
<div style="display:flex;flex-direction:column;gap:12px;padding:8px 0;">
    <div style="display:flex;align-items:center;gap:14px;">
        <span class="hc-pill {pay_status}">{pay_label}</span>
    </div>
    <div style="display:flex;align-items:center;gap:14px;">
        <span class="hc-pill {mpc_status}">{mpc_label}</span>
    </div>
    <div style="
        margin-top:8px;
        padding:16px;
        border-radius:10px;
        background:#f8fafc;
        border:1.5px dashed #cbd5e1;
        color:#64748b;
        font-size:13px;
        text-align:center;
    ">
        Upload both files above to enable the Headcount processing runtime.
    </div>
</div>
"""
    return render_content_container(
        inner,
        title="Headcount Runtime",
        subtitle="Employee ID standardisation · Operating Group mapping · Reconciliation intelligence",
    )


def _action_strip_html() -> str:
    return """
<div style="
    background: linear-gradient(135deg, #1e1b4b 0%, #312e81 100%);
    border-radius: 14px;
    padding: 16px 22px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin: 1.25rem 0 0.75rem 0;
    box-shadow: 0 4px 18px rgba(49, 46, 129, 0.22);
">
    <div>
        <div style="font-size:15px;font-weight:700;color:#fff;margin-bottom:4px;">
            ⚡ Headcount Reconciliation Engine
        </div>
        <div style="font-size:12px;color:#a5b4fc;line-height:1.55;">
            Employee ID standardisation &nbsp;·&nbsp;
            Payroll ↔ MPC merge &nbsp;·&nbsp;
            Operating Group mapping &nbsp;·&nbsp;
            KPI intelligence &nbsp;·&nbsp;
            Enterprise Excel export
        </div>
    </div>
</div>
"""


def _missing_banner_html(count: int) -> str:
    return f"""
<div class="hc-missing-banner">
    <span class="hc-missing-banner-icon">⚠️</span>
    <div>
        <div class="hc-missing-banner-title">
            {count:,} employee{'s' if count != 1 else ''} without an Operating Group match
        </div>
        <div class="hc-missing-banner-sub">
            These employees exist in the Payroll Report but have no corresponding record
            in the MPC Report. Review the table below and update the MPC file to resolve.
        </div>
    </div>
</div>
"""


def _clear_banner_html() -> str:
    return """
<div class="hc-clear-banner">
    <span class="hc-clear-banner-icon">✅</span>
    <div>
        <div class="hc-clear-banner-title">
            All employees are mapped to an Operating Group — 100% coverage achieved.
        </div>
    </div>
</div>
"""


def _export_section_html(metrics: dict) -> str:
    total   = metrics.get("total", 0)
    mapped  = metrics.get("mapped", 0)
    missing = metrics.get("missing", 0)
    pct     = metrics.get("mapping_pct", 0.0)

    inner = f"""
<div style="display:flex;align-items:center;gap:20px;flex-wrap:wrap;">
    <div style="font-size:2.6rem;line-height:1;flex-shrink:0;">📊</div>
    <div style="flex:1;min-width:220px;">
        <div style="font-size:15px;font-weight:700;color:#0f172a;margin-bottom:6px;">
            SG_Payroll_Headcount.xlsx
        </div>
        <div style="font-size:12px;color:#64748b;line-height:1.65;">
            Summary sheet &nbsp;·&nbsp;
            Employee Detail sheet &nbsp;·&nbsp;
            Missing Mapping sheet &nbsp;·&nbsp;
            Analytics sheet
        </div>
    </div>
    <div style="display:flex;gap:18px;flex-wrap:wrap;">
        <div style="text-align:center;">
            <div style="font-size:18px;font-weight:800;color:#1d4ed8;">{total:,}</div>
            <div style="font-size:10px;text-transform:uppercase;letter-spacing:.07em;color:#94a3b8;">Total</div>
        </div>
        <div style="text-align:center;">
            <div style="font-size:18px;font-weight:800;color:#059669;">{mapped:,}</div>
            <div style="font-size:10px;text-transform:uppercase;letter-spacing:.07em;color:#94a3b8;">Mapped</div>
        </div>
        <div style="text-align:center;">
            <div style="font-size:18px;font-weight:800;color:{'#d97706' if missing > 0 else '#059669'};">{missing:,}</div>
            <div style="font-size:10px;text-transform:uppercase;letter-spacing:.07em;color:#94a3b8;">Missing</div>
        </div>
        <div style="text-align:center;">
            <div style="font-size:18px;font-weight:800;color:#7c3aed;">{pct:.1f}%</div>
            <div style="font-size:10px;text-transform:uppercase;letter-spacing:.07em;color:#94a3b8;">Coverage</div>
        </div>
    </div>
</div>
"""
    return render_content_container(
        inner,
        title="Export Runtime",
        subtitle="Enterprise styled workbook · 4 sheets · Professional formatting",
    )


def _error_panel_html(error: str) -> str:
    inner = f"""
<div style="
    padding:14px 18px;
    border-radius:8px;
    background:#fee2e2;
    border-left:3px solid #ef4444;
    margin-bottom:8px;
">
    <div style="font-weight:700;color:#1e293b;margin-bottom:4px;">⛔ Processing Runtime Error</div>
    <div style="color:#64748b;font-size:13px;">{error}</div>
</div>
"""
    return render_content_container(
        inner,
        title="Runtime Error",
        subtitle="Headcount processing pipeline failed",
    )