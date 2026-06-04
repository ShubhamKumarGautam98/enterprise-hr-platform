"""
core/business/payroll_reconciliation/salary_movement.py
────────────────────────────────────────────────────────
Engine 10 — Salary Movement Engine

Detects pay-rate changes among continuing employees and classifies
them against the country-specific rate-change threshold.

⚠  CHANGE CONTROL
   No rate-change detection formula or severity classification logic
   may be altered without formal change-control sign-off.
"""

from __future__ import annotations

import pandas as pd

from core.business_logic.payroll_reconciliation.constants import (
    COUNTRY_CONFIG,
    DEFAULT_COUNTRY,
)

# Reconciliation tolerance (currency units)
_TOL: float = 0.01


# ════════════════════════════════════════════════════════════════════
# ENGINE 10 — SALARY MOVEMENT ENGINE
# ════════════════════════════════════════════════════════════════════

def run_salary_movement_engine(
    prior: pd.DataFrame,
    current: pd.DataFrame,
    matching: dict,
    country_code: str = DEFAULT_COUNTRY,
) -> list[dict]:
    """
    Detect pay-rate changes among continuing employees.

    Parameters
    ----------
    prior        : Prepared prior-period DataFrame.
    current      : Prepared current-period DataFrame.
    matching     : dict returned by run_employee_matching_engine().
    country_code : ISO country code — controls rate-change threshold.

    Returns
    -------
    list of exception/info dicts with severity based on the
    country-specific rate-change threshold (WARNING if at or above
    threshold, INFO otherwise).
    """
    cfg       = COUNTRY_CONFIG.get(country_code, COUNTRY_CONFIG[DEFAULT_COUNTRY])
    threshold = cfg["pay_rate_warning_threshold_pct"]

    p_idx      = prior.set_index("key")
    c_idx      = current.set_index("key")
    exceptions: list[dict] = []

    for k in matching["continuing_keys"]:
        r0, r1 = p_idx.loc[k], c_idx.loc[k]
        if r0["FULL BASIC"] > 0 and abs(r1["FULL BASIC"] - r0["FULL BASIC"]) > _TOL:
            pct = (r1["FULL BASIC"] - r0["FULL BASIC"]) / r0["FULL BASIC"] * 100
            sev = "WARNING" if abs(pct) >= threshold else "INFO"
            exc = {
                "severity": sev,
                "check":    "Pay rate change",
                "emp_no":   k,
                "name":     r1["EMP NAME"],
                "detail":   (
                    f"monthly rate {r0['FULL BASIC']:,.2f} → "
                    f"{r1['FULL BASIC']:,.2f} ({pct:+.1f}%)"
                ),
                "impact": r1["FULL BASIC"] - r0["FULL BASIC"],
            }
            exceptions.append(exc)

    return exceptions
