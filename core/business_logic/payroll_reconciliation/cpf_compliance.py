"""
core/business/payroll_reconciliation/cpf_compliance.py
───────────────────────────────────────────────────────
Engine 9 — CPF Compliance Engine

Statutory CPF validation against rates and ceiling.
Only executed for countries with CPF enabled (see COUNTRY_CONFIG).

Validates:
  • Employee and employer rate ceilings
  • Ordinary Wage (OW) CPF ceiling
  • CPF computation accuracy (round-half-up per IRAS rules)
  • OW/AW component tie to TOTAL CPF

⚠  CHANGE CONTROL
   No CPF formula, rate threshold, or ceiling value may be altered
   without formal change-control sign-off.
   CPF parameters are governed by COUNTRY_CONFIG in constants.py.
"""

from __future__ import annotations

import math

import pandas as pd

from core.business_logic.payroll_reconciliation.constants import (
    COUNTRY_CONFIG,
    DEFAULT_COUNTRY,
)
from core.business_logic.payroll_reconciliation.state import append_governance_finding


# ════════════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ════════════════════════════════════════════════════════════════════

def _rhu(x: float) -> float:
    """CPF round-half-up (IRAS mandated rounding)."""
    return math.floor(x + 0.5)


# ════════════════════════════════════════════════════════════════════
# ENGINE 9 — CPF COMPLIANCE ENGINE
# ════════════════════════════════════════════════════════════════════

def run_cpf_compliance_engine(
    current: pd.DataFrame,
    country_code: str = DEFAULT_COUNTRY,
) -> list[dict]:
    """
    Statutory CPF validation against rates and ceiling.

    Parameters
    ----------
    current      : Prepared current-period DataFrame.
    country_code : ISO country code — controls whether CPF checks run
                   and which statutory parameters apply.

    Returns
    -------
    list of exception dicts (severity, check, emp_no, name, detail, impact).
    Empty list if CPF is not enabled for the given country.
    """
    cfg = COUNTRY_CONFIG.get(country_code, COUNTRY_CONFIG[DEFAULT_COUNTRY])
    if not cfg["cpf_enabled"]:
        return []

    ow_ceiling  = cfg["cpf_ow_ceiling"]
    max_ee_rate = cfg["cpf_max_ee_rate"]
    max_er_rate = cfg["cpf_max_er_rate"]
    exceptions: list[dict] = []

    for _, row in current.iterrows():
        ee_pct = row["CPFEMPEE PERCENT"] / 100.0
        er_pct = row["CPFEMPER PERCENT"] / 100.0
        if ee_pct == 0 and er_pct == 0:
            continue  # non-CPF (e.g. foreign pass holders)

        # ── Rate ceiling check ────────────────────────────────────────
        if (
            row["CPFEMPEE PERCENT"] > max_ee_rate + 0.01
            or row["CPFEMPER PERCENT"] > max_er_rate + 0.01
        ):
            exc = {
                "severity": "ERROR",
                "check":    "CPF: rate",
                "emp_no":   row["key"],
                "name":     row["EMP NAME"],
                "detail":   (
                    f"rates ee {row['CPFEMPEE PERCENT']:.1f}% / "
                    f"er {row['CPFEMPER PERCENT']:.1f}% exceed statutory max"
                ),
                "impact": 0.0,
            }
            exceptions.append(exc)
            append_governance_finding("CPF Compliance", exc["detail"], "ERROR", row["key"])

        # ── OW ceiling check ──────────────────────────────────────────
        ow = row["EARNED CPF ORDINARY WAGES"]
        aw = row["EARNED CPF ADDITIONAL WAGES"]
        if ow > ow_ceiling + 0.01:
            exc = {
                "severity": "ERROR",
                "check":    "CPF: OW ceiling",
                "emp_no":   row["key"],
                "name":     row["EMP NAME"],
                "detail":   (
                    f"CPF ordinary wages {ow:,.2f} exceed the {ow_ceiling:,.0f} ceiling"
                ),
                "impact": ow - ow_ceiling,
            }
            exceptions.append(exc)
            append_governance_finding("CPF Compliance", exc["detail"], "ERROR", row["key"])

        # ── Computation check (IRAS round-half-up) ────────────────────
        ow_er = _rhu(ow * er_pct)
        ow_ee = _rhu(ow * (ee_pct + er_pct)) - ow_er
        aw_er = _rhu(aw * er_pct)
        aw_ee = _rhu(aw * (ee_pct + er_pct)) - aw_er

        if (
            abs(ow_er - row["OWCPFEMPER"])  > 1
            or abs(ow_ee + row["OWCPFEMPEE"]) > 1
            or abs(aw_er - row["AWCPFEMPER"])  > 1
            or abs(aw_ee + row["AWCPFEMPEE"]) > 1
        ):
            exc = {
                "severity": "ERROR",
                "check":    "CPF: computation",
                "emp_no":   row["key"],
                "name":     row["EMP NAME"],
                "detail":   (
                    f"CPF ≠ rate × wages: expected ee {ow_ee+aw_ee:,.0f}/er {ow_er+aw_er:,.0f}, "
                    f"got ee {-row['OWCPFEMPEE']-row['AWCPFEMPEE']:,.0f}/"
                    f"er {row['OWCPFEMPER']+row['AWCPFEMPER']:,.0f}"
                ),
                "impact": 0.0,
            }
            exceptions.append(exc)
            append_governance_finding("CPF Compliance", exc["detail"], "ERROR", row["key"])

        # ── Components tie check ──────────────────────────────────────
        ee_tot      = -(row["OWCPFEMPEE"] + row["AWCPFEMPEE"])
        er_tot      =   row["OWCPFEMPER"] + row["AWCPFEMPER"]
        total_delta = row["TOTAL CPF"] - (ee_tot + er_tot)
        if abs(total_delta) > 0.01:
            exc = {
                "severity": "ERROR",
                "check":    "CPF: components tie",
                "emp_no":   row["key"],
                "name":     row["EMP NAME"],
                "detail":   (
                    f"total CPF {row['TOTAL CPF']:,.2f} ≠ "
                    f"employee {ee_tot:,.2f} + employer {er_tot:,.2f}"
                ),
                "impact": total_delta,
            }
            exceptions.append(exc)
            append_governance_finding("CPF Compliance", exc["detail"], "ERROR", row["key"])

    return exceptions
