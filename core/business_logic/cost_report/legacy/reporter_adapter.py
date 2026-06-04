"""
Cost Report Module – Reporter Adapter
Wraps reporter.py safely. DO NOT modify reporter.py logic.
All Excel generation is delegated to the original engine unchanged.
"""

import pandas as pd

from .reporter import build_excel_report, build_company_report, BONUS_COMPONENTS


def generate_combined_report(
    company_data: dict,
    grand_summary: pd.DataFrame,
    reconciliation: pd.DataFrame,
    nett_recon: pd.DataFrame,
    payroll_report: pd.DataFrame,
    flag_df: pd.DataFrame,
    accruals_df: pd.DataFrame,
    accrual_formulas: dict,
    period: str,
    net_pay_col: str = "NETT WAGES",
    report_type: str = "Full Month",
) -> bytes:
    """Delegate to build_excel_report() unchanged."""
    return build_excel_report(
        company_data=company_data,
        grand_summary=grand_summary,
        reconciliation=reconciliation,
        nett_recon=nett_recon,
        payroll_report=payroll_report,
        flag_df=flag_df,
        accruals_df=accruals_df,
        accrual_formulas=accrual_formulas,
        period=period,
        net_pay_col=net_pay_col,
        report_type=report_type,
    )


def generate_company_report(
    company: str,
    cost_df: pd.DataFrame,
    nett_recon: pd.DataFrame,
    payroll_report: pd.DataFrame,
    flag_df: pd.DataFrame,
    accruals_df: pd.DataFrame,
    accrual_formulas: dict,
    period: str,
    net_pay_col: str = "NETT WAGES",
    report_type: str = "Full Month",
) -> tuple:
    """
    Delegate to build_company_report() unchanged.
    Returns (filename: str, bytes).
    """
    return build_company_report(
        company=company,
        cost_df=cost_df,
        nett_recon=nett_recon,
        payroll_report=payroll_report,
        flag_df=flag_df,
        accruals_df=accruals_df,
        accrual_formulas=accrual_formulas,
        period=period,
        net_pay_col=net_pay_col,
        report_type=report_type,
    )


def get_bonus_components() -> list:
    return list(BONUS_COMPONENTS)
