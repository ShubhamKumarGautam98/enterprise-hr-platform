"""
core/business/payroll_reconciliation/employee_matching.py
──────────────────────────────────────────────────────────
Engine 1 — Employee Matching Engine
Engine 2 — Headcount Reconciliation Engine

Identifies new hires, leavers, and continuing employees across periods,
then builds the headcount waterfall.

⚠  CHANGE CONTROL
   No matching rule or headcount formula may be altered without
   formal change-control sign-off.
"""

from __future__ import annotations

import pandas as pd

from core.business_logic.payroll_reconciliation.state import append_audit_event


# ════════════════════════════════════════════════════════════════════
# ENGINE 1 — EMPLOYEE MATCHING ENGINE
# ════════════════════════════════════════════════════════════════════

def run_employee_matching_engine(
    prior: pd.DataFrame,
    current: pd.DataFrame,
) -> dict:
    """
    Identify new hires, leavers, and continuing employees across periods.

    Parameters
    ----------
    prior   : Prepared prior-period DataFrame (must have 'key' column).
    current : Prepared current-period DataFrame (must have 'key' column).

    Returns
    -------
    dict with keys:
      prior_keys, current_keys,
      new_keys, leaver_keys, continuing_keys
    """
    sp = set(prior["key"])
    sc = set(current["key"])

    result = {
        "prior_keys":      sorted(sp),
        "current_keys":    sorted(sc),
        "new_keys":        sorted(sc - sp),
        "leaver_keys":     sorted(sp - sc),
        "continuing_keys": sorted(sc & sp),
    }

    append_audit_event(
        "EMPLOYEE_MATCHING",
        f"Prior: {len(sp)} · Current: {len(sc)} · "
        f"New: {len(result['new_keys'])} · Leavers: {len(result['leaver_keys'])} · "
        f"Continuing: {len(result['continuing_keys'])}",
        "INFO",
    )
    return result


# ════════════════════════════════════════════════════════════════════
# ENGINE 2 — HEADCOUNT RECONCILIATION ENGINE
# ════════════════════════════════════════════════════════════════════

def run_headcount_reconciliation_engine(
    matching: dict,
) -> dict:
    """
    Build the headcount waterfall from matching engine output.

    Parameters
    ----------
    matching : dict returned by run_employee_matching_engine().

    Returns
    -------
    dict with keys: opening, new, leavers, continuing, closing
    """
    counts = {
        "opening":    len(matching["prior_keys"]),
        "new":        len(matching["new_keys"]),
        "leavers":    len(matching["leaver_keys"]),
        "continuing": len(matching["continuing_keys"]),
        "closing":    len(matching["current_keys"]),
    }
    append_audit_event(
        "HEADCOUNT_RECONCILIATION",
        f"Opening {counts['opening']} → Closing {counts['closing']}",
        "INFO",
    )
    return counts
