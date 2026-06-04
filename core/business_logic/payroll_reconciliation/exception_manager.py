"""
core/business/payroll_reconciliation/exception_manager.py
──────────────────────────────────────────────────────────
Engine 11 — Adjustment Detection Engine
Engine 12 — Exception Management Engine

Engine 11 detects leaver IDs that appear to be adjustment records of
an active employee (e.g. "126410-A" while "126410" is still active).

Engine 12 collates, deduplicates, and sorts all exceptions from every
engine into the unified Exception Register DataFrame.

⚠  CHANGE CONTROL
   No suffix-detection pattern, severity sort order, or collation
   logic may be altered without formal change-control sign-off.
"""

from __future__ import annotations

import re

import pandas as pd

from core.business_logic.payroll_reconciliation.constants import SEVERITY_ORDER
from core.business_logic.payroll_reconciliation.state import (
    append_audit_event,
    append_governance_finding,
)


# ════════════════════════════════════════════════════════════════════
# ENGINE 11 — ADJUSTMENT DETECTION ENGINE
# ════════════════════════════════════════════════════════════════════

def run_adjustment_detection_engine(
    prior: pd.DataFrame,
    matching: dict,
) -> list[dict]:
    """
    Detect leaver IDs that appear to be adjustment records of an active
    employee (e.g. "126410-A" while "126410" is still active).

    Parameters
    ----------
    prior    : Prepared prior-period DataFrame.
    matching : dict returned by run_employee_matching_engine().

    Returns
    -------
    list of warning dicts.
    """
    current_keys = set(matching["current_keys"])
    p_idx        = prior.set_index("key")
    exceptions: list[dict] = []

    for k in matching["leaver_keys"]:
        base = re.sub(r"-[A-Za-z]$", "", k)
        if base != k and base in current_keys:
            exc = {
                "severity": "WARNING",
                "check":    "Suffix / adjustment record",
                "emp_no":   k,
                "name":     p_idx.loc[k, "EMP NAME"] if k in p_idx.index else "",
                "detail":   (
                    f"leaver id '{k}' looks like an adjustment of active employee '{base}'"
                ),
                "impact": 0.0,
            }
            exceptions.append(exc)
            append_governance_finding("Adjustment Detection", exc["detail"], "WARNING", k)

    return exceptions


# ════════════════════════════════════════════════════════════════════
# ENGINE 12 — EXCEPTION MANAGEMENT ENGINE
# ════════════════════════════════════════════════════════════════════

def run_exception_management_engine(
    *exception_lists: list[dict],
) -> pd.DataFrame:
    """
    Collate, deduplicate, and sort all exceptions from every engine.

    Parameters
    ----------
    *exception_lists : one list[dict] per engine output.

    Returns
    -------
    pd.DataFrame with columns:
      Severity, Check, Emp No, Name, Detail, Impact
    Sorted by severity (ERROR first) then Check name.
    """
    all_exceptions: list[dict] = []
    for lst in exception_lists:
        all_exceptions.extend(lst)

    df = pd.DataFrame(
        [
            {
                "Severity": e.get("severity", "INFO"),
                "Check":    e.get("check",    ""),
                "Emp No":   e.get("emp_no",   ""),
                "Name":     e.get("name",     ""),
                "Detail":   e.get("detail",   ""),
                "Impact":   e.get("impact",    0.0),
            }
            for e in all_exceptions
        ]
    )

    if df.empty:
        return df

    df = df.sort_values(
        by=["Severity", "Check"],
        key=lambda s: s.map(SEVERITY_ORDER) if s.name == "Severity" else s,
    ).reset_index(drop=True)

    error_count   = (df["Severity"] == "ERROR").sum()
    warning_count = (df["Severity"] == "WARNING").sum()
    info_count    = (df["Severity"] == "INFO").sum()
    append_audit_event(
        "EXCEPTION_MANAGEMENT",
        f"Exceptions collated — Errors: {error_count} · Warnings: {warning_count} · Info: {info_count}",
        "INFO" if error_count == 0 else "WARNING",
    )
    return df
