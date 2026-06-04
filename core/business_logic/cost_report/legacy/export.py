"""
Cost Report Module – Export
Wraps export logic for both combined and per-company workbooks.
All workbook structure, sheet names, formulas, formatting, colors, and widths
are preserved exactly through delegation to reporter_adapter.
"""

import pandas as pd

from .config import COMBINED_FNAME, EXPORT_MIME
from .reporter_adapter import generate_combined_report, generate_company_report


def build_combined_export(result: dict, overrides_fn, net_pay_col: str, period: str) -> bytes:
    """
    Build the combined period workbook (all companies).
    Applies manual overrides before passing to the reporter.
    """
    final_company_data = {
        co: overrides_fn(df, co)
        for co, df in result["company_data"].items()
    }
    return generate_combined_report(
        company_data     = final_company_data,
        grand_summary    = result["grand_summary"],
        reconciliation   = result["reconciliation"],
        nett_recon       = result["nett_recon"],
        payroll_report   = result["payroll_report"],
        flag_df          = result["flag_df"],
        accruals_df      = result.get("accruals", pd.DataFrame()),
        accrual_formulas = result.get("accrual_formulas", {}),
        period           = str(period),
        net_pay_col      = net_pay_col,
        report_type      = result.get("report_type", "Full Month"),
    )


def build_per_company_exports(result: dict, overrides_fn, net_pay_col: str, period: str) -> list[tuple]:
    """
    Build per-company workbooks. Returns list of (company, filename, bytes).
    """
    outputs = []
    final_company_data = {
        co: overrides_fn(df, co)
        for co, df in result["company_data"].items()
    }
    for company, cost_df in sorted(final_company_data.items()):
        co_pr = (result["payroll_report"][result["payroll_report"]["Company"] == company].copy()
                 if not result["payroll_report"].empty else result["payroll_report"])
        co_fl = (result["flag_df"][result["flag_df"]["Company"] == company].copy()
                 if not result["flag_df"].empty else result["flag_df"])
        co_nett = result["nett_recon"][
            result["nett_recon"]["Company"].isin([company, "** TOTAL **"])
        ]
        co_acc = result.get("accruals", pd.DataFrame())
        if not co_acc.empty:
            co_acc = co_acc[co_acc["Company"] == company]

        fname, fbytes = generate_company_report(
            company          = company,
            cost_df          = cost_df,
            nett_recon       = co_nett,
            payroll_report   = co_pr,
            flag_df          = co_fl,
            accruals_df      = co_acc,
            accrual_formulas = result.get("accrual_formulas", {}),
            period           = str(period),
            net_pay_col      = net_pay_col,
            report_type      = result.get("report_type", "Full Month"),
        )
        outputs.append((company, fname, fbytes))
    return outputs


def combined_filename(period: str) -> str:
    return COMBINED_FNAME.format(period=period)
