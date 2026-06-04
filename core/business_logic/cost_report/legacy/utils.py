"""
Cost Report Module – Utils
Reusable UI helpers, formatting utilities, and safe display helpers.
No business logic.
"""

import pandas as pd


def fmt_number(v, decimals: int = 2) -> str:
    """Format a number with thousands separator."""
    try:
        return f"{float(v):,.{decimals}f}"
    except (TypeError, ValueError):
        return str(v)


def fmt_currency(v) -> str:
    return fmt_number(v, 2)


def fmt_hc(v) -> str:
    return fmt_number(v, 4)


def safe_sum(series: pd.Series) -> float:
    return float(pd.to_numeric(series, errors="coerce").sum())


def period_label(period) -> str:
    """Format period for display: 202604 → Apr 2026"""
    import calendar
    try:
        y = int(str(period)[:4])
        m = int(str(period)[4:6])
        return f"{calendar.month_abbr[m]} {y}"
    except Exception:
        return str(period)


def style_cost_df(df: pd.DataFrame) -> object:
    """Return a styled DataFrame with row-level remark highlighting."""
    num_cols = [c for c in df.columns
                if c not in ("Cost Center Code", "Cost Center Description",
                             "Head Count", "Remarks", "Grand Total")]

    def row_style(row):
        rmk = str(row.get("Remarks", ""))
        if "Manual Override" in rmk:
            return ["background-color:#f3e5f5"] * len(row)
        if "Leaver" in rmk or "Missing in MPC" in rmk:
            return ["background-color:#fff8e1"] * len(row)
        return [""] * len(row)

    fmt = {c: "{:,.2f}" for c in num_cols + ["Grand Total"]}
    if "Head Count" in df.columns:
        fmt["Head Count"] = "{:.4f}"

    return df.style.apply(row_style, axis=1).format(fmt, na_rep="")


def style_recon_df(df: pd.DataFrame) -> object:
    """Return a styled reconciliation DataFrame."""
    def hl(row):
        s = str(row.get("Status", ""))
        if "✅" in s:
            return ["background-color:#e8f5e9"] * len(row)
        if "❌" in s:
            return ["background-color:#ffebee"] * len(row)
        if "🟡" in s:
            return ["background-color:#fff9c4"] * len(row)
        return [""] * len(row)

    num_cols = ["Cost Report NETT WAGES", "Payroll NETT WAGES",
                "Difference", "CC Head Count (sum %)"]
    fmt = {c: "{:,.2f}" for c in num_cols if c in df.columns}
    return df.style.apply(hl, axis=1).format(fmt, na_rep="")
