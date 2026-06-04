"""
pages/singapore/payroll/cost_report_generation.py
──────────────────────────────────────────────────
Cost Report Generation — Enterprise Orchestration Page.
"""

from __future__ import annotations

import traceback

import streamlit as st

from components.topbar.topbar import get_topbar_html
from components.layout.section_header import render_page_header

from core.business_logic.cost_report import (
    CostReportProcessor,
    CostRuntimeState,
    WorkflowState,
)
from core.business_logic.cost_report.cost_constants import (
    MODULE_TITLE,
    MODULE_SUBTITLE,
    WORKFLOW_ID,
    DEFAULT_PAYROLL_COMPONENTS,
)

from pages.singapore.payroll.components.cost_report.cost_upload_runtime     import render_upload_runtime
from pages.singapore.payroll.components.cost_report.cost_kpi_runtime        import render_kpi_runtime, render_idle_kpi_runtime
from pages.singapore.payroll.components.cost_report.cost_export_runtime     import render_export_runtime
from pages.singapore.payroll.components.cost_report.cost_governance_runtime import render_governance_runtime
from pages.singapore.payroll.components.cost_report.cost_audit_runtime      import render_audit_runtime, render_idle_audit_runtime


_PAGE_CSS = """
<style>
.app-shell { display: none !important; }
.placeholder-box { padding:1.5rem;border-radius:14px;background:#f8fafc;border:1px dashed #cbd5e1;color:#94a3b8;font-size:13px;text-align:center; }
</style>
"""


def render_cost_report_generation_page(ctx: dict | None = None) -> str:

    _state = CostRuntimeState()
    _state.initialize()

    st.html(get_topbar_html())
    st.html(_PAGE_CSS)

    st.html(render_page_header(
        MODULE_TITLE,
        subtitle    = MODULE_SUBTITLE,
        breadcrumbs = [
            ("Singapore", "singapore"),
            ("Payroll",   "payroll"),
            (MODULE_TITLE, WORKFLOW_ID),
        ],
    ))

    upload = render_upload_runtime()

    col_run, col_reset, _ = st.columns([2, 1, 4])
    with col_run:
        run_clicked = st.button(
            "▶️  Run Cost Report Processing",
            type     = "primary",
            disabled = not upload.is_ready,
            key      = "cr_run_btn",
        )
    with col_reset:
        if st.button("🔄 Reset", key="cr_reset_btn"):
            _state.clear()
            st.rerun()

    if run_clicked and upload.is_ready:
        _state.set_processing(True)
        with st.spinner("Running Cost Report processing pipeline…"):
            processor = CostReportProcessor()
            result = processor.execute(
                pay_files          = upload.payroll_files,
                pivot_file         = upload.pivot_file,
                mpc_file           = upload.mpc_file,
                report_type        = upload.report_type,
                net_pay_col        = upload.net_pay_col,
                pay_header_row     = upload.pay_header_row,
                payroll_components = DEFAULT_PAYROLL_COMPONENTS,
                overrides          = _state.get_overrides(),
            )
        _state.set_result(result)
        _state.set_processing(False)
        st.rerun()

    result = _state.get_result()

    if result is None:
        render_idle_kpi_runtime()
        render_idle_audit_runtime()
        return ""

    # ── 6. KPI ────────────────────────────────────────────────────────────────
    try:
        render_kpi_runtime(result)
    except Exception:
        print("KPI RUNTIME ERROR:\n", traceback.format_exc())

    # ── 7. Governance ─────────────────────────────────────────────────────────
    try:
        render_governance_runtime(result)
    except Exception:
        print("GOVERNANCE RUNTIME ERROR:\n", traceback.format_exc())

    # ── 8. Export ─────────────────────────────────────────────────────────────
    render_export_runtime(result)

    # ── 9. Audit ──────────────────────────────────────────────────────────────
    try:
        render_audit_runtime(result)
    except Exception:
        print("AUDIT RUNTIME ERROR:\n", traceback.format_exc())

    return ""