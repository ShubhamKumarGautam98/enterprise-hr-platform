"""
core/business/payroll_reconciliation/reconciliation_engine.py
──────────────────────────────────────────────────────────────
Engine 4 — Gross Pay Validation Engine
Engine 5 — Net Pay Validation Engine
Orchestration Façade — PayrollReconciliationEngine

Engines 4 and 5 validate pay composition for every employee in both
periods. The orchestration façade (PayrollReconciliationEngine) is the
single entry point that runs all 12 engines in the correct sequence and
returns the unified reconciliation result dict.

⚠  CHANGE CONTROL
   No gross/net validation formula, component list, or pipeline
   execution order may be altered without formal change-control sign-off.
"""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from core.business_logic.payroll_reconciliation.constants import (
    DEDUCTIONS,
    EARNINGS,
    DEFAULT_COUNTRY,
    NUMERIC_COLUMNS,
)
from core.business_logic.payroll_reconciliation.state import (
    append_audit_event,
    append_governance_finding,
)
from core.business_logic.payroll_reconciliation.employee_matching import (
    run_employee_matching_engine,
    run_headcount_reconciliation_engine,
)
from core.business_logic.payroll_reconciliation.payroll_movement import (
    run_payroll_movement_engine,
)
from core.business_logic.payroll_reconciliation.treasury_reconciliation import (
    run_treasury_reconciliation_engine,
)
from core.business_logic.payroll_reconciliation.proration_validation import (
    run_working_day_and_proration_engines,
)
from core.business_logic.payroll_reconciliation.cpf_compliance import (
    run_cpf_compliance_engine,
)
from core.business_logic.payroll_reconciliation.salary_movement import (
    run_salary_movement_engine,
)
from core.business_logic.payroll_reconciliation.exception_manager import (
    run_adjustment_detection_engine,
    run_exception_management_engine,
)
from core.business_logic.payroll_reconciliation.proration_validation import (
    _standard_days,
)

# Reconciliation tolerance (currency units)
_TOL: float = 0.01


# ════════════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ════════════════════════════════════════════════════════════════════

def _norm_id(x: Any) -> str:
    """Normalise employee ID: strip trailing .0, strip leading zeros from pure numerics."""
    s = re.sub(r"\.0$", "", str(x).strip())
    return (s.lstrip("0") or "0") if s.isdigit() else s


def _comp_sum(row: pd.Series) -> float:
    return sum(row[e] for e in EARNINGS if e in row.index)


# ════════════════════════════════════════════════════════════════════
# ENGINE 4 — GROSS PAY VALIDATION ENGINE
# ════════════════════════════════════════════════════════════════════

def run_gross_pay_validation_engine(
    prior: pd.DataFrame,
    current: pd.DataFrame,
) -> list[dict]:
    """
    Validate that GROSS WAGES = sum(EARNINGS components) for every
    employee in both periods.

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
            gross_residual = row["GROSS WAGES"] - _comp_sum(row)
            if abs(gross_residual) > _TOL:
                exc = {
                    "severity": "ERROR",
                    "check":    "Gross composition",
                    "emp_no":   row["key"],
                    "name":     row["EMP NAME"],
                    "detail":   (
                        f"{period_label}: gross {row['GROSS WAGES']:,.2f} but "
                        f"components sum to {_comp_sum(row):,.2f}"
                    ),
                    "impact": gross_residual,
                }
                exceptions.append(exc)
                append_governance_finding(
                    "Gross Pay Validation", exc["detail"], "ERROR", row["key"]
                )

    return exceptions


# ════════════════════════════════════════════════════════════════════
# ENGINE 5 — NET PAY VALIDATION ENGINE
# ════════════════════════════════════════════════════════════════════

def run_net_pay_validation_engine(
    prior: pd.DataFrame,
    current: pd.DataFrame,
) -> list[dict]:
    """
    Validate NETT WAGES = GROSS WAGES + sum(statutory DEDUCTIONS).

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
            net_residual = row["NETT WAGES"] - (
                row["GROSS WAGES"] + sum(row[d] for d in DEDUCTIONS if d in row.index)
            )
            if abs(net_residual) > _TOL:
                exc = {
                    "severity": "ERROR",
                    "check":    "Net composition",
                    "emp_no":   row["key"],
                    "name":     row["EMP NAME"],
                    "detail":   (
                        f"{period_label}: net {row['NETT WAGES']:,.2f} ≠ "
                        f"gross minus statutory deductions by {net_residual:,.2f}"
                    ),
                    "impact": net_residual,
                }
                exceptions.append(exc)
                append_governance_finding(
                    "Net Pay Validation", exc["detail"], "ERROR", row["key"]
                )

    return exceptions


# ════════════════════════════════════════════════════════════════════
# ORCHESTRATION FAÇADE
# ════════════════════════════════════════════════════════════════════

class PayrollReconciliationEngine:
    """
    Single orchestration entry point for the complete 12-engine
    reconciliation pipeline.

    All engines are sourced from their dedicated business modules.
    This class owns only: DataFrame preparation, the detail-table
    builder, control-total aggregation, and pipeline sequencing.

    Usage
    -----
    engine = PayrollReconciliationEngine(country_code="SG")
    result = engine.run(prior_df, current_df)
    """

    def __init__(self, country_code: str = DEFAULT_COUNTRY) -> None:
        self.country_code = country_code

    # ── DataFrame preparation ─────────────────────────────────────────

    def _prepare(self, df: pd.DataFrame) -> pd.DataFrame:
        """Attach normalised key and coerce numeric columns."""
        df = df[df["EMP NO"].notna()].copy()
        df["key"] = df["EMP NO"].map(_norm_id)
        for col in NUMERIC_COLUMNS:
            if col not in df.columns:
                df[col] = 0.0
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
        keep = [
            "key", "EMP NO", "EMP NAME", "COMPANY",
            "HIRED DATE", "TERMINATION DATE", "PERIOD",
        ] + NUMERIC_COLUMNS
        return df[[c for c in keep if c in df.columns]].reset_index(drop=True)

    # ── Per-employee reconciliation detail table ──────────────────────

    def _build_detail_table(
        self,
        prior: pd.DataFrame,
        current: pd.DataFrame,
        matching: dict,
    ) -> pd.DataFrame:
        """Build the per-employee reconciliation detail table."""
        p = prior.set_index("key")
        c = current.set_index("key")
        rows = []
        for k in sorted(set(matching["current_keys"]) | set(matching["prior_keys"])):
            cat = (
                "New hire"   if k in matching["new_keys"]    else
                "Leaver"     if k in matching["leaver_keys"] else
                "Continuing"
            )
            r0 = p.loc[k] if k in p.index else None
            r1 = c.loc[k] if k in c.index else None
            nm = r1["EMP NAME"] if r1 is not None else r0["EMP NAME"]
            rows.append({
                "Emp No":       k,
                "Name":         nm,
                "Company":      (r1["COMPANY"] if r1 is not None else r0["COMPANY"]),
                "Status":       cat,
                "Gross P1":     (r0["GROSS WAGES"]  if r0 is not None else 0),
                "Gross P2":     (r1["GROSS WAGES"]  if r1 is not None else 0),
                "Net P1":       (r0["NETT WAGES"]   if r0 is not None else 0),
                "Net P2":       (r1["NETT WAGES"]   if r1 is not None else 0),
                "Rate P1":      (r0["FULL BASIC"]   if r0 is not None else 0),
                "Rate P2":      (r1["FULL BASIC"]   if r1 is not None else 0),
                "Work days P2": (r1["WORKING DAY"]  if r1 is not None else 0),
            })
        return pd.DataFrame(rows)

    # ── Pipeline entry point ──────────────────────────────────────────

    def run(
        self,
        prior_df: pd.DataFrame,
        current_df: pd.DataFrame,
    ) -> dict:
        """
        Execute the complete 12-engine reconciliation pipeline.

        Parameters
        ----------
        prior_df   : Raw prior-period DataFrame from validation_engine.
        current_df : Raw current-period DataFrame from validation_engine.

        Returns
        -------
        dict with keys:
          counts, matching, bridge, exceptions, detail, totals, std_days
        Compatible with analytics.py and exporter.py consumers.
        """
        append_audit_event("RECONCILIATION_START", f"Country: {self.country_code}", "INFO")

        prior   = self._prepare(prior_df)
        current = self._prepare(current_df)

        # Engine 1 — Employee Matching
        matching = run_employee_matching_engine(prior, current)

        # Engine 2 — Headcount Reconciliation
        counts = run_headcount_reconciliation_engine(matching)

        # Engine 3 — Payroll Movement Bridge
        bridge = run_payroll_movement_engine(prior, current, matching)

        # Engine 4 — Gross Pay Validation
        ex_gross = run_gross_pay_validation_engine(prior, current)

        # Engine 5 — Net Pay Validation
        ex_net = run_net_pay_validation_engine(prior, current)

        # Engine 6 — Treasury Reconciliation
        ex_treasury = run_treasury_reconciliation_engine(prior, current)

        # Engines 7 & 8 — Working Day + Proration Validation
        ex_wd_pror = run_working_day_and_proration_engines(current)

        # Engine 9 — CPF Compliance
        ex_cpf = run_cpf_compliance_engine(current, self.country_code)

        # Engine 10 — Salary Movement
        ex_salary = run_salary_movement_engine(
            prior, current, matching, self.country_code
        )

        # Engine 11 — Adjustment Detection
        ex_adjust = run_adjustment_detection_engine(prior, matching)

        # Engine 12 — Exception Management (collate + sort)
        exceptions = run_exception_management_engine(
            ex_gross, ex_net, ex_treasury, ex_wd_pror, ex_cpf, ex_salary, ex_adjust
        )

        # Per-employee detail table
        detail = self._build_detail_table(prior, current, matching)

        # Control totals
        totals = {
            "Gross wages": (
                prior["GROSS WAGES"].sum(),
                current["GROSS WAGES"].sum(),
            ),
            "Net wages": (
                prior["NETT WAGES"].sum(),
                current["NETT WAGES"].sum(),
            ),
            "Employee CPF": (
                prior["EMPLOYEE CPF"].sum()  if "EMPLOYEE CPF" in prior.columns  else 0,
                current["EMPLOYEE CPF"].sum() if "EMPLOYEE CPF" in current.columns else 0,
            ),
            "Employer CPF": (
                prior["EMPLOYER CPF"].sum()  if "EMPLOYER CPF" in prior.columns  else 0,
                current["EMPLOYER CPF"].sum() if "EMPLOYER CPF" in current.columns else 0,
            ),
        }

        append_audit_event("RECONCILIATION_COMPLETE", "All engines executed.", "INFO")

        return {
            "counts":     counts,
            "matching":   matching,
            "bridge":     bridge,
            "exceptions": exceptions,
            "detail":     detail,
            "totals":     totals,
            "std_days":   _standard_days(current),
        }
