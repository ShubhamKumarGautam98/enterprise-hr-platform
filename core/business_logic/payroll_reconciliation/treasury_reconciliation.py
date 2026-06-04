"""
core/business/payroll_reconciliation/treasury_reconciliation.py
────────────────────────────────────────────────────────────────
Engine 6 — Treasury Reconciliation Engine

Validates that BANK AMOUNT + CHEQ AMOUNT = NETT WAGES for every
employee in both periods.

⚠  CHANGE CONTROL
   No treasury validation formula may be altered without
   formal change-control sign-off.
"""

from __future__ import annotations

import pandas as pd

from core.business_logic.payroll_reconciliation.state import append_governance_finding

# Reconciliation tolerance (currency units)
_TOL: float = 0.01


# ════════════════════════════════════════════════════════════════════
# ENGINE 6 — TREASURY RECONCILIATION ENGINE
# ════════════════════════════════════════════════════════════════════

def run_treasury_reconciliation_engine(
    prior: pd.DataFrame,
    current: pd.DataFrame,
) -> list[dict]:
    """
    Validate BANK AMOUNT + CHEQ AMOUNT = NETT WAGES for every employee/period.

    Parameters
    ----------
    prior   : Prepared prior-period DataFrame.
    current : Prepared current-period DataFrame.

    Returns
    -------
    list of exception dicts (severity, check, emp_no, name, detail, impact).
    """
    exceptions: list[dict] = []

    for df, period_label in [(prior, "P1"), (current, "P2")]:
        for _, row in df.iterrows():
            payout   = row["BANK AMOUNT"] + row["CHEQ AMOUNT"]
            residual = payout - row["NETT WAGES"]
            if abs(residual) > _TOL:
                exc = {
                    "severity": "ERROR",
                    "check":    "Payout split",
                    "emp_no":   row["key"],
                    "name":     row["EMP NAME"],
                    "detail":   (
                        f"{period_label}: bank+cheque {payout:,.2f} ≠ "
                        f"net {row['NETT WAGES']:,.2f}"
                    ),
                    "impact": residual,
                }
                exceptions.append(exc)
                append_governance_finding(
                    "Treasury Reconciliation", exc["detail"], "ERROR", row["key"]
                )

    return exceptions
