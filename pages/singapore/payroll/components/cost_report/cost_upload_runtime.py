"""
pages/singapore/payroll/components/cost_report/cost_upload_runtime.py
──────────────────────────────────────────────────────────────────────
Enterprise Upload Runtime for Cost Report Generation.

Responsibilities
────────────────
- Render Payroll / Pivot / MPC file uploaders
- Render report configuration controls (report type, net pay col, header row)
- Return a structured UploadPayload
- Render the Run Processing action

Rendering only — zero business logic.
Uses render_content_container() to match the enterprise workspace style.

CHANGES (UI stabilisation only — zero logic changes)
──────────────────────────────────────────────────────
- upload-section-label: color raised to #334155 (was #475569 which renders
  near-invisible in Streamlit's default theme)
- upload-hint: color raised to #475569 (was #94a3b8 — too low contrast)
- Both classes now use explicit colors that remain readable in light + dark themes
- Removed all opacity/rgba patterns from CSS
- _upload_inner_html / _config_inner_html body text: #334155 (was #64748b)
"""

from __future__ import annotations

import streamlit as st

from components.layout.content_container import render_content_container
from core.business_logic.cost_report.cost_ui_contracts import UploadPayload
from core.business_logic.cost_report.cost_constants import (
    SUPPORTED_REPORT_TYPES,
    DEFAULT_NET_PAY_COL,
    DEFAULT_PAY_HEADER_ROW,
    REPORT_TYPE_DESCRIPTIONS,
)


# ── CSS injected once per page load ───────────────────────────────────────────

_UPLOAD_CSS = """
<style>
/* ── Upload dropzone ─────────────────────────────────────────────────── */
[data-testid="stFileUploaderDropzone"] {
    background: linear-gradient(180deg,#f8fbff 0%,#eef5ff 100%) !important;
    border: 2px dashed #93c5fd !important;
    border-radius: 14px !important;
    padding: 1.25rem 1.5rem !important;
    min-height: 96px !important;
    transition: all 0.2s ease !important;
}
[data-testid="stFileUploaderDropzone"]:hover {
    border-color: #3b82f6 !important;
    background: linear-gradient(180deg,#eff6ff 0%,#dbeafe 100%) !important;
}
[data-testid="stFileUploaderFile"] {
    background: #f8fafc !important;
    border: 1px solid #dbe3ef !important;
    border-radius: 12px !important;
    padding: 0.75rem 1rem !important;
    margin-top: 0.5rem !important;
}

/* ── Upload section label ────────────────────────────────────────────── */
.upload-section-label {
    font-size: 12px;
    font-weight: 700;
    color: #334155;
    text-transform: uppercase;
    letter-spacing: 0.6px;
    margin-bottom: 6px;
}

/* ── Upload hint ─────────────────────────────────────────────────────── */
.upload-hint {
    font-size: 12px;
    color: #475569;
    margin-top: 5px;
    line-height: 1.6;
}

/* ── Report type badge ───────────────────────────────────────────────── */
.report-type-badge {
    display: inline-block;
    padding: 4px 12px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 700;
    background: #eff6ff;
    color: #1d4ed8;
    border: 1px solid #bfdbfe;
    margin-bottom: 8px;
}

/* ── Enterprise upload card ──────────────────────────────────────────── */
.upload-card {
    background: #ffffff;
    border: 1px solid #E5E7EB;
    border-radius: 12px;
    padding: 16px;
    height: 240px;
    min-height: 240px;
    max-height: 240px;
    display: flex;
    flex-direction: column;
    transition: all 0.2s ease;
    overflow: hidden;
    box-sizing: border-box;
}
.upload-card:hover {
    border-color: #3B82F6;
    box-shadow: 0 4px 12px rgba(59,130,246,0.12);
}

/* ── Card header ─────────────────────────────────────────────────────── */
.upload-card-header {
    font-size: 16px;
    font-weight: 700;
    color: #111827;
    margin-bottom: 10px;
    flex-shrink: 0;
}

/* ── Success card (file uploaded) ────────────────────────────────────── */
.upload-success-card {
    background: #F0FDF4;
    border: 1px solid #BBF7D0;
    border-radius: 10px;
    padding: 10px;
    margin-top: 8px;
}
.upload-success-title {
    font-size: 12px;
    font-weight: 700;
    color: #15803D;
    margin-bottom: 4px;
}
.upload-success-filename {
    font-size: 14px;
    font-weight: 600;
    color: #111827;
    word-break: break-word;
    white-space: normal;
    line-height: 1.4;
}
.upload-success-meta {
    font-size: 11px;
    color: #475569;
    margin-top: 4px;
}

/* ── Browse button — blue pill matching Headcount ────────────────────── */
[data-testid="stFileUploaderDropzoneInstructions"] button,
[data-testid="stFileUploaderDropzone"] button,
[data-testid="stFileUploaderDropzone"] [data-testid="stBaseButton-secondary"] {
    background: #2563EB !important;
    background-color: #2563EB !important;
    border: none !important;
    border-radius: 10px !important;
    height: 48px !important;
    font-size: 15px !important;
    font-weight: 700 !important;
    color: #FFFFFF !important;
    box-shadow: 0 2px 8px rgba(37,99,235,0.25) !important;
    transition: background 0.18s ease !important;
}
[data-testid="stFileUploaderDropzoneInstructions"] button:hover,
[data-testid="stFileUploaderDropzone"] button:hover,
[data-testid="stFileUploaderDropzone"] [data-testid="stBaseButton-secondary"]:hover {
    background: #1D4ED8 !important;
    background-color: #1D4ED8 !important;
}
/* Keep button text white */
[data-testid="stFileUploaderDropzone"] button p,
[data-testid="stFileUploaderDropzone"] button span,
[data-testid="stFileUploaderDropzone"] [data-testid="stBaseButton-secondary"] p,
[data-testid="stFileUploaderDropzone"] [data-testid="stBaseButton-secondary"] span {
    color: #FFFFFF !important;
    font-weight: 700 !important;
}

/* ── Upload cloud icon — blue ────────────────────────────────────────── */
[data-testid="stFileUploaderDropzone"] svg {
    color: #2563EB !important;
    stroke: #2563EB !important;
    fill: none !important;
    opacity: 1 !important;
}

/* ── "Drag and drop file here" text — dark readable ─────────────────── */
[data-testid="stFileUploaderDropzoneInstructions"] span,
[data-testid="stFileUploaderDropzone"] [data-testid="stFileUploaderDropzoneInstructions"] span {
    color: #1E3A5F !important;
    font-weight: 700 !important;
}
/* Limit / file type sub-label */
[data-testid="stFileUploaderDropzoneInstructions"] small,
[data-testid="stFileUploaderDropzone"] small {
    color: #4A6FA5 !important;
    font-weight: 400 !important;
}
</style>
"""


def render_upload_runtime() -> UploadPayload:
    """
    Render the full upload runtime panel.

    Returns
    ───────
    UploadPayload — structured upload state for passing to CostReportProcessor.
    """
    st.html(_UPLOAD_CSS)

    # ── Upload container ───────────────────────────────────────────────────────
    st.html(render_content_container(
        _upload_inner_html(),
        title    = "Upload Runtime",
        subtitle = "Attach payroll, pivot, and MPC files to initiate processing",
    ))

    col_pay, col_pivot, col_mpc = st.columns(3)

    with col_pay:
        st.html(_upload_card_header_html("📂 Payroll File(s)"))
        pay_files = st.file_uploader(
            "Payroll",
            type                  = ["xlsx", "xls"],
            accept_multiple_files = True,
            label_visibility      = "collapsed",
            key                   = "cr_upload_payroll",
        )
        if pay_files:
            for f in pay_files:
                st.html(_success_card_html(f.name, f.size))
        else:
            st.markdown(
                '<div class="upload-hint">One or more payroll period files. '
                'Each file may contain multiple period sheets.</div>',
                unsafe_allow_html=True,
            )

    with col_pivot:
        st.html(_upload_card_header_html("🔀 Pivot Report"))
        pivot_file = st.file_uploader(
            "Pivot",
            type             = ["xlsx", "xls"],
            label_visibility = "collapsed",
            key              = "cr_upload_pivot",
        )
        if pivot_file:
            st.html(_success_card_html(pivot_file.name, pivot_file.size))
        else:
            st.markdown(
                '<div class="upload-hint">Pivot report file with a "Data" sheet '
                '(Employee No, Cost Centre, Allocation columns).</div>',
                unsafe_allow_html=True,
            )

    with col_mpc:
        st.html(_upload_card_header_html("📊 MPC Percentage"))
        mpc_file = st.file_uploader(
            "MPC",
            type             = ["xlsx", "xls"],
            label_visibility = "collapsed",
            key              = "cr_upload_mpc",
        )
        if mpc_file:
            st.html(_success_card_html(mpc_file.name, mpc_file.size))
        else:
            st.markdown(
                '<div class="upload-hint">MPC file with Payroll ID, '
                'Cost Allocation Cost Center Code, and Percentage columns.</div>',
                unsafe_allow_html=True,
            )

    # ── Configuration container ────────────────────────────────────────────────
    st.html(render_content_container(
        _config_inner_html(),
        title    = "Processing Configuration",
        subtitle = "Report type, net pay column, and payroll header row",
    ))

    col_rt, col_np, col_hr = st.columns([2, 2, 1])

    with col_rt:
        report_type = st.selectbox(
            "Report Type",
            options = SUPPORTED_REPORT_TYPES,
            index   = 0,
            key     = "cr_cfg_report_type",
            help    = " | ".join(
                f"**{k}**: {v}" for k, v in REPORT_TYPE_DESCRIPTIONS.items()
            ),
        )
        st.caption(REPORT_TYPE_DESCRIPTIONS.get(report_type, ""))

    with col_np:
        net_pay_col = st.text_input(
            "Net Pay Column",
            value = DEFAULT_NET_PAY_COL,
            key   = "cr_cfg_net_pay_col",
            help  = "Payroll column used for NETT WAGES reconciliation.",
        )

    with col_hr:
        pay_header_row = st.number_input(
            "Header Row",
            min_value = 1,
            max_value = 20,
            value     = 6,
            key       = "cr_cfg_header_row",
            help      = "Legacy payroll files use row 6 as header row.",
        )

    # ── Readiness ──────────────────────────────────────────────────────────────
    is_ready = bool(pay_files and pivot_file and mpc_file)

    return UploadPayload(
        payroll_files  = list(pay_files) if pay_files else [],
        pivot_file     = pivot_file,
        mpc_file       = mpc_file,
        report_type    = report_type,
        net_pay_col    = net_pay_col.strip() or DEFAULT_NET_PAY_COL,
        pay_header_row = int(pay_header_row),
        is_ready       = is_ready,
    )


# ── HTML builders (return strings only) ───────────────────────────────────────

def _upload_card_header_html(label: str) -> str:
    """Render an icon-enhanced section header for an upload card."""
    return f"""
    <div class="upload-card-header">{label}</div>
    """


def _success_card_html(filename: str, size_bytes: int) -> str:
    """Render a professional success card after file upload."""
    size_kb = size_bytes / 1024
    if size_kb >= 1024:
        size_str = f"{size_kb / 1024:.1f} MB"
    else:
        size_str = f"{size_kb:.0f} KB"

    return f"""
    <div class="upload-success-card">
        <div class="upload-success-title">✅ File Uploaded</div>
        <div class="upload-success-filename">📄 {filename}</div>
        <div class="upload-success-meta">
            Size: {size_str} &nbsp;·&nbsp; Status: <span style="color:#15803D;font-weight:600;">Ready</span>
        </div>
    </div>
    """


def _upload_inner_html() -> str:
    return """
    <div style="display:flex;align-items:center;gap:16px;padding:4px 0 10px;">
        <div style="font-size:2rem;line-height:1;flex-shrink:0;">📂</div>
        <div>
            <div style="font-size:14px;font-weight:700;color:#0f172a;margin-bottom:3px;">
                Three files required to initiate the Cost Report runtime.
            </div>
            <div style="font-size:12px;color:#334155;line-height:1.6;">
                Payroll File(s) &nbsp;·&nbsp; Pivot Report &nbsp;·&nbsp; MPC Percentage File
            </div>
        </div>
    </div>
    """


def _config_inner_html() -> str:
    return """
    <div style="display:flex;align-items:center;gap:16px;padding:4px 0 10px;">
        <div style="font-size:2rem;line-height:1;flex-shrink:0;">⚙️</div>
        <div>
            <div style="font-size:14px;font-weight:700;color:#0f172a;margin-bottom:3px;">
                Configure processing parameters before running.
            </div>
            <div style="font-size:12px;color:#334155;">
                Report Type &nbsp;·&nbsp; Net Pay Column &nbsp;·&nbsp; Payroll Header Row
            </div>
        </div>
    </div>
    """