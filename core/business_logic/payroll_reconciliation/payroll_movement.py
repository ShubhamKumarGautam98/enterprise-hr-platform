"""
core/business/payroll_reconciliation/payroll_movement.py
─────────────────────────────────────────────────────────
Engine 3 — Payroll Movement Engine (variance bridge)

Builds the gross-pay movement bridge from prior period to current period,
decomposed by pay component for each population segment (new hires,
leavers, continuing employees).

⚠  CHANGE CONTROL
   No bridge formula or component decomposition logic may be altered
   without formal change-control sign-off.
"""

from __future__ import annotations

import pandas as pd

from core.business_logic.payroll_reconciliation.constants import EARNINGS
from core.business_logic.payroll_reconciliation.state import append_audit_event

# Reconciliation tolerance (currency units)
_TOL: float = 0.01


# ════════════════════════════════════════════════════════════════════
# ENGINE 3 — PAYROLL MOVEMENT ENGINE
# ════════════════════════════════════════════════════════════════════

def run_payroll_movement_engine(
    prior: pd.DataFrame,
    current: pd.DataFrame,
    matching: dict,
) -> list[tuple[str, float]]:
    """
    Build the gross-pay movement bridge from prior to current period.

    Parameters
    ----------
    prior    : Prepared prior-period DataFrame.
    current  : Prepared current-period DataFrame.
    matching : dict returned by run_employee_matching_engine().

    Returns
    -------
    list of (label, amount) tuples forming the variance bridge,
    ordered from prior total → component deltas → current total.
    """
    new_keys    = set(matching["new_keys"])
    leaver_keys = set(matching["leaver_keys"])
    cont_keys   = set(matching["continuing_keys"])

    bridge: list[tuple[str, float]] = []
    bridge.append(("Prior gross (period 1)", prior["GROSS WAGES"].sum()))
    bridge.append(("New hires",  current[current["key"].isin(new_keys)]["GROSS WAGES"].sum()))
    bridge.append(("Leavers",   -prior[prior["key"].isin(leaver_keys)]["GROSS WAGES"].sum()))

    p_idx = prior.set_index("key")
    c_idx = current.set_index("key")
    cp    = p_idx.loc[sorted(cont_keys)]
    cc    = c_idx.loc[sorted(cont_keys)]

    for e in EARNINGS:
        if e in cp.columns and e in cc.columns:
            delta = (cc[e] - cp[e]).sum()
            if abs(delta) > _TOL:
                label = f"· {e.title()}" if e.isupper() else f"· {e}"
                bridge.append((label, delta))

    cur_total = current["GROSS WAGES"].sum()
    residual  = cur_total - sum(a for _, a in bridge)
    if abs(residual) > _TOL:
        bridge.append(("Composition residual (continuing) — see Exceptions", residual))
    bridge.append(("Current gross (period 2)", cur_total))

    append_audit_event(
        "PAYROLL_MOVEMENT_BRIDGE",
        f"Prior gross: {prior['GROSS WAGES'].sum():,.2f} → Current gross: {cur_total:,.2f} "
        f"(Δ {cur_total - prior['GROSS WAGES'].sum():+,.2f})",
        "INFO",
    )
    return bridge
