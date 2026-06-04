"""
pages/singapore/payroll/components/cost_report/cost_preview_runtime.py
────────────────────────────────────────────────────────────────────────
Enterprise Preview Runtime for Cost Report Generation.
"""

from __future__ import annotations

import traceback

import streamlit as st
import pandas as pd

from components.layout.content_container import render_content_container
from core.business_logic.cost_report.cost_models import CostReportResult
from core.business_logic.cost_report.cost_runtime_mapper import CostRuntimeMapper
from core.business_logic.cost_report.cost_runtime_state import CostRuntimeState
from core.business_logic.cost_report.cost_ui_contracts import PreviewPayload

from core.business_logic.cost_report.legacy.preview import (
    render_matrix_preview,
    render_recon_preview,
    render_payroll_report,
    render_flag_report,
    render_bonus_preview,
    render_accruals_preview,
)
from core.business_logic.cost_report.legacy.processor_adapter import get_report_types


_mapper = CostRuntimeMapper()

print("EXPORT MODULE LOADED:", __file__)


def render_preview_runtime(
    result: CostReportResult,
    state:  CostRuntimeState,
    override_fn=None,
) -> None:
    """
    Render the full preview runtime: selectors + all tabbed matrix views.
    Every tab is individually guarded — a crash in one tab cannot kill the page.
    """
    print("\n========== ENTERED PREVIEW RUNTIME ==========")
    print("FILE:", __file__)
    print("=============================================\n")

    periods = _mapper.available_periods(result)
    if not periods:
        st.info("No period data available.")
        return

    # ── Selectors ─────────────────────────────────────────────────────────────
    st.html(render_content_container(
        _selector_inner_html(),
        title    = "Preview Runtime",
        subtitle = "Select period and company to inspect cost allocation data",
    ))

    col_period, col_company = st.columns([2, 3])

    with col_period:
        selected_period = st.selectbox(
            "Period",
            options          = [str(p) for p in periods],
            index            = len(periods) - 1,
            key              = "cr_preview_period",
            label_visibility = "visible",
        )
        state.set_selected_period(selected_period)

    companies = _mapper.available_companies(result, selected_period)
    with col_company:
        selected_company = st.selectbox(
            "Company",
            options          = companies,
            index            = 0,
            key              = "cr_preview_company",
            label_visibility = "visible",
        )
        state.set_selected_company(selected_company)

    # ── Build runtime payload ─────────────────────────────────────────────────
    try:
        payload     = _mapper.build_runtime_payload(
            result, selected_period, selected_company, override_fn
        )
        period_data = payload["period_data"]
        display_df  = payload["display_df"]
        preview: PreviewPayload = payload["preview"]
    except Exception:
        tb = traceback.format_exc()
        print("\n========== PREVIEW PAYLOAD BUILD ERROR ==========")
        print(tb)
        print("=================================================\n")
        st.error("Preview data could not be assembled — see terminal for details.")
        st.code(tb)
        return          # safe to return here — export runtime is called AFTER this function

    # ── Tabbed preview ────────────────────────────────────────────────────────
    tabs = st.tabs([
        "📊 Cost Matrix",
        "🔄 Reconciliation",
        "⚠️ Payroll Report",
        "🚩 Flag Report",
        "📐 Accruals",
        "💰 Bonus / Profit",
    ])

    with tabs[0]:
        try:
            _render_matrix_section(display_df, selected_company, preview)
        except Exception:
            tb = traceback.format_exc()
            print("COST MATRIX TAB ERROR:\n", tb)
            st.error("Cost Matrix error — see terminal.")

    with tabs[1]:
        try:
            _render_recon_section(period_data, selected_company)
        except Exception:
            tb = traceback.format_exc()
            print("RECONCILIATION TAB ERROR:\n", tb)
            st.error("Reconciliation error — see terminal.")

    with tabs[2]:
        try:
            _render_payroll_report_section(period_data, selected_company)
        except Exception:
            tb = traceback.format_exc()
            print("PAYROLL REPORT TAB ERROR:\n", tb)
            st.error("Payroll Report error — see terminal.")

    with tabs[3]:
        try:
            _render_flag_report_section(period_data, selected_company)
        except Exception:
            tb = traceback.format_exc()
            print("FLAG REPORT TAB ERROR:\n", tb)
            st.error("Flag Report error — see terminal.")

    with tabs[4]:
        try:
            _render_accruals_section(period_data, result)
        except Exception:
            tb = traceback.format_exc()
            print("ACCRUALS TAB ERROR:\n", tb)
            st.error("Accruals error — see terminal.")

    with tabs[5]:
        try:
            _render_bonus_section(display_df, selected_company)
        except Exception:
            tb = traceback.format_exc()
            print("BONUS TAB ERROR:\n", tb)
            st.error("Bonus/Profit error — see terminal.")

    print("\n========== PREVIEW RUNTIME COMPLETE ==========\n")


# ── Tab renderers ─────────────────────────────────────────────────────────────

def _render_matrix_section(
    display_df: pd.DataFrame,
    company:    str,
    preview:    PreviewPayload,
) -> None:
    if display_df.empty:
        st.info("No cost matrix data for this selection.")
        return
    render_matrix_preview(
        display_df  = display_df,
        selected_co = company,
        meta_hc     = preview.meta_hc,
        meta_cc_hc  = preview.meta_cc_hc,
    )


def _render_recon_section(period_data: dict, company: str) -> None:
    nr = period_data.get("nett_recon", pd.DataFrame())
    if nr.empty:
        st.info("No reconciliation data available.")
        return
    render_recon_preview(nr, company)


def _render_payroll_report_section(period_data: dict, company: str) -> None:
    pr = period_data.get("payroll_report", pd.DataFrame())
    render_payroll_report(pr, company)


def _render_flag_report_section(period_data: dict, company: str) -> None:
    fl = period_data.get("flag_df", pd.DataFrame())
    render_flag_report(fl, company)


def _render_accruals_section(period_data: dict, result: CostReportResult) -> None:
    acc_df           = period_data.get("accruals", pd.DataFrame())
    accrual_formulas = period_data.get("accrual_formulas", {})
    report_types     = get_report_types()
    render_accruals_preview(
        acc_df           = acc_df,
        accrual_formulas = accrual_formulas,
        report_type      = result.report_type,
        report_types     = report_types,
    )


def _render_bonus_section(display_df: pd.DataFrame, company: str) -> None:
    if display_df.empty:
        st.info("No data available.")
        return
    render_bonus_preview(display_df, company)


# ── HTML helpers ──────────────────────────────────────────────────────────────

def _selector_inner_html() -> str:
    return """
    <div style="display:flex;align-items:center;gap:16px;padding:4px 0 8px;">
        <div style="font-size:1.8rem;line-height:1;flex-shrink:0;">🔎</div>
        <div>
            <div style="font-size:13px;font-weight:700;color:#0f172a;margin-bottom:2px;">
                Drill into period and company allocation detail.
            </div>
            <div style="font-size:12px;color:#64748b;">
                Cost Matrix &nbsp;·&nbsp; Reconciliation &nbsp;·&nbsp;
                Payroll Report &nbsp;·&nbsp; Flags &nbsp;·&nbsp;
                Accruals &nbsp;·&nbsp; Bonus
            </div>
        </div>
    </div>
    """