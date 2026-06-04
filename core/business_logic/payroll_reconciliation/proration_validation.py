"""
core/business/payroll_reconciliation/proration_validation.py
─────────────────────────────────────────────────────────────
Engine 7 — Working Day Validation Engine
Engine 8 — Proration Validation Engine

Both engines share period-window and date-parsing infrastructure so
they are co-located in this module.

Engine 7 validates working-day counts against hire/termination dates.
Engine 8 validates BASIC SALARY proration against FULL BASIC / WORKING DAY.

⚠  CHANGE CONTROL
   No working-day count formula, busday calendar rule, or proration
   arithmetic may be altered without formal change-control sign-off.
"""

from __future__ import annotations

import calendar
from typing import Any

import numpy as np
import pandas as pd

from core.business_logic.payroll_reconciliation.state import append_governance_finding

# Reconciliation tolerance (currency units)
_TOL: float = 0.01


# ════════════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ════════════════════════════════════════════════════════════════════

def _standard_days(df: pd.DataFrame) -> float:
    """Derive the standard working-day count for the period from full-month employees."""
    full = df[
        (df["FULL BASIC"] > 0)
        & (abs(df["BASIC SALARY"] - df["FULL BASIC"]) < _TOL)
    ]
    if len(full):
        return float(full["WORKING DAY"].mode().iloc[0])
    return float(df["WORKING DAY"].mode().iloc[0])


def _to_date(x: Any) -> np.datetime64 | None:
    d = pd.to_datetime(x, dayfirst=True, errors="coerce")
    return None if pd.isna(d) else np.datetime64(d.date(), "D")


def _busdays_inclusive(start: np.datetime64, end: np.datetime64) -> int:
    """Count business days from start to end inclusive."""
    return int(np.busday_count(
        np.datetime64(start, "D"),
        np.datetime64(end, "D") + 1,
    ))


# ════════════════════════════════════════════════════════════════════
# ENGINES 7 & 8 — WORKING DAY VALIDATION + PRORATION VALIDATION
# ════════════════════════════════════════════════════════════════════

def run_working_day_and_proration_engines(
    current: pd.DataFrame,
) -> list[dict]:
    """
    Validate working-day counts against hire/termination dates (Engine 7),
    and validate BASIC SALARY proration against FULL BASIC / WORKING DAY (Engine 8).

    Parameters
    ----------
    current : Prepared current-period DataFrame.

    Returns
    -------
    list of exception dicts (severity, check, emp_no, name, detail, impact).
    """
    exceptions: list[dict] = []
    std = _standard_days(current)

    # Derive the period calendar month
    period_str = str(current["PERIOD"].iloc[0]).strip()[:6]
    yr, mo     = int(period_str[:4]), int(period_str[4:6])
    m_start    = np.datetime64(f"{yr:04d}-{mo:02d}-01")
    last_day   = calendar.monthrange(yr, mo)[1]
    m_end      = np.datetime64(f"{yr:04d}-{mo:02d}-{last_day:02d}")

    for _, row in current.iterrows():

        # ── Engine 8: Proration arithmetic check ─────────────────────
        if row["FULL BASIC"] > 0 and row["WORKING DAY"] > 0:
            expected_basic = row["FULL BASIC"] * row["WORKING DAY"] / std
            if abs(row["BASIC SALARY"] - expected_basic) > max(_TOL, 0.5):
                exc = {
                    "severity": "ERROR",
                    "check":    "Proration mismatch",
                    "emp_no":   row["key"],
                    "name":     row["EMP NAME"],
                    "detail":   (
                        f"basic {row['BASIC SALARY']:,.2f} but "
                        f"{row['WORKING DAY']:.0f}/{std:.0f} days of "
                        f"{row['FULL BASIC']:,.2f} implies {expected_basic:,.2f}"
                    ),
                    "impact": row["BASIC SALARY"] - expected_basic,
                }
                exceptions.append(exc)
                append_governance_finding(
                    "Proration Validation", exc["detail"], "ERROR", row["key"]
                )

        # ── Engine 7: Working-day vs date check ──────────────────────
        hire = _to_date(row["HIRED DATE"])
        term = _to_date(row["TERMINATION DATE"])
        hired_this = hire is not None and m_start <= hire <= m_end
        term_this  = term is not None and m_start <= term <= m_end

        if hired_this or term_this:
            s    = hire if hired_this else m_start
            e    = term if term_this  else m_end
            expd = _busdays_inclusive(s, e)
            if abs(row["WORKING DAY"] - expd) >= 0.5:
                what = []
                if hired_this:
                    what.append(f"hired {pd.Timestamp(hire).strftime('%d/%m')}")
                if term_this:
                    what.append(f"left {pd.Timestamp(term).strftime('%d/%m')}")
                exc = {
                    "severity": "ERROR",
                    "check":    "Working days vs dates",
                    "emp_no":   row["key"],
                    "name":     row["EMP NAME"],
                    "detail":   (
                        f"{' & '.join(what)} implies {expd} working days (incl.), "
                        f"system used {row['WORKING DAY']:.0f}"
                    ),
                    "impact": row["WORKING DAY"] - expd,
                }
                exceptions.append(exc)
                append_governance_finding(
                    "Working Day Validation", exc["detail"], "ERROR", row["key"]
                )

        elif row["FULL BASIC"] > 0 and row["WORKING DAY"] < std - 0.5:
            exc = {
                "severity": "INFO",
                "check":    "Partial month, no date",
                "emp_no":   row["key"],
                "name":     row["EMP NAME"],
                "detail":   (
                    f"{row['WORKING DAY']:.0f}/{std:.0f} days but no hire/termination "
                    f"this month — verify (e.g. unpaid leave)"
                ),
                "impact": 0.0,
            }
            exceptions.append(exc)

    return exceptions
