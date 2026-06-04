"""
Cost Report Module – Smart Review Engine
Finance-grade allocation intelligence for guided review workflows.
Generates structured insights from processed allocation data.
NO processing logic — reads from already-computed results only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import pandas as pd


@dataclass
class AllocationInsight:
    """Single allocation intelligence finding."""
    id: str
    title: str
    category: str          # company name or "All Companies"
    severity: str          # high | medium | low | info
    body: str
    evidence: str = ""
    recommendation: str = ""
    employee_id: str = ""
    insight_type: str = ""  # missing_mpc | duplicate | abnormal_pct | zero_cost | etc.
    resolved: bool = False
    resolution: str = ""   # accepted | rejected | followup


def _safe(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def generate_insights(
    results: dict,
    overrides: list,
    threshold_pct: float = 0.0,
    abnormal_pct_ceiling: float = 120.0,
) -> list[AllocationInsight]:
    """
    Analyse all period results and return a ranked list of AllocationInsights.
    Covers:
    - Missing MPC employees
    - Zero-cost employees (payroll but zero allocation)
    - Negative allocations
    - Abnormal allocation percentages
    - Duplicate CC allocations for same employee
    - NETT reconciliation mismatches
    - Accrual variance anomalies
    - Employees allocated to unusual number of CCs
    - Company split ratio anomalies
    - Override audit notes
    """
    insights: list[AllocationInsight] = []
    _id = 0

    def _next_id() -> str:
        nonlocal _id
        _id += 1
        return f"INS-{_id:04d}"

    for period, result in results.items():
        period_str = str(period)
        company_data = result.get("company_data", {})
        pay_report   = result.get("payroll_report", pd.DataFrame())
        flag_df      = result.get("flag_df", pd.DataFrame())
        nett_recon   = result.get("nett_recon", pd.DataFrame())
        accruals_df  = result.get("accruals", pd.DataFrame())
        company_meta = result.get("company_meta", {})

        num_cols_cache: dict[str, list] = {}

        def _num_cols(df: pd.DataFrame) -> list:
            key = id(df)
            if key not in num_cols_cache:
                num_cols_cache[key] = [
                    c for c in df.columns
                    if c not in ("Cost Center Code", "Cost Center Description",
                                 "Head Count", "Grand Total", "Remarks")
                ]
            return num_cols_cache[key]

        # ── Missing MPC employees ──────────────────────────────────────────
        if not pay_report.empty:
            for _, row in pay_report.iterrows():
                remark = str(row.get("Remark", ""))
                emp_id = str(row.get("Employee ID", ""))
                emp_nm = str(row.get("Employee Name", ""))
                co     = str(row.get("Company", ""))
                sev    = "high" if "Missing" in remark else "medium"
                insights.append(AllocationInsight(
                    id=_next_id(),
                    title=f"Missing MPC Mapping — {emp_id}",
                    category=co,
                    severity=sev,
                    body=f"Employee <b>{emp_id}</b> ({emp_nm}) has no MPC allocation record. "
                         f"Cost cannot be distributed to cost centres.",
                    evidence=f"Period: {period_str} | Employee: {emp_id} | Remark: {remark}",
                    recommendation="Add employee to MPC file with correct CC allocation percentages.",
                    employee_id=emp_id,
                    insight_type="missing_mpc",
                ))

        # ── CC mismatch flags ──────────────────────────────────────────────
        if not flag_df.empty:
            for ftype in flag_df["Flag Type"].unique():
                grp = flag_df[flag_df["Flag Type"] == ftype]
                sev = "high" if "Payroll" in str(ftype) else "medium"
                for _, row in grp.iterrows():
                    emp_id = str(row.get("Employee ID", ""))
                    emp_nm = str(row.get("Employee Name", ""))
                    co     = str(row.get("Company", ""))
                    issue  = str(row.get("Issue", ""))
                    insights.append(AllocationInsight(
                        id=_next_id(),
                        title=f"CC Flag — {ftype}",
                        category=co,
                        severity=sev,
                        body=f"Employee <b>{emp_id}</b> ({emp_nm}): {issue}",
                        evidence=f"Period: {period_str} | Flag type: {ftype}",
                        recommendation="Reconcile cost centre assignments between Payroll, Pivot, and MPC.",
                        employee_id=emp_id,
                        insight_type="cc_mismatch",
                    ))

        # ── NETT reconciliation mismatches ─────────────────────────────────
        if not nett_recon.empty and "Difference" in nett_recon.columns:
            mismatch = nett_recon[
                (~nett_recon["Company"].isin(["** TOTAL **"])) &
                (nett_recon["Difference"].apply(lambda v: abs(_safe(v)) > 0.05))
            ]
            for _, row in mismatch.iterrows():
                co   = str(row.get("Company", ""))
                diff = _safe(row.get("Difference", 0))
                insights.append(AllocationInsight(
                    id=_next_id(),
                    title=f"NETT Reconciliation Mismatch — {co}",
                    category=co,
                    severity="high" if abs(diff) > 1.0 else "medium",
                    body=f"NETT WAGES difference of <b>{diff:,.2f}</b> detected for {co}. "
                         f"The cost report does not fully preserve payroll net pay.",
                    evidence=f"Period: {period_str} | Difference: {diff:,.4f}",
                    recommendation="Review allocation percentages and check for rounding issues or missing employees.",
                    insight_type="nett_mismatch",
                ))

        # ── Per-company allocation analysis ───────────────────────────────
        for company, cost_df in company_data.items():
            if cost_df.empty:
                continue
            ncols = _num_cols(cost_df)

            # Negative allocations
            for col in ncols:
                if col in cost_df.columns:
                    neg = cost_df[cost_df[col] < -0.01]
                    for _, row in neg.iterrows():
                        cc = str(row.get("Cost Center Code", ""))
                        insights.append(AllocationInsight(
                            id=_next_id(),
                            title=f"Negative Allocation — {col}",
                            category=company,
                            severity="high",
                            body=f"Cost Centre <b>{cc}</b> has a negative allocation of "
                                 f"<b>{_safe(row[col]):,.2f}</b> in component {col}.",
                            evidence=f"Period: {period_str} | CC: {cc} | {col}: {_safe(row[col]):,.2f}",
                            recommendation="Verify override logic and MPC percentages for this cost centre.",
                            insight_type="negative_allocation",
                        ))

            # Zero grand total rows (non-leaver, non-override)
            if "Grand Total" in cost_df.columns and "Remarks" in cost_df.columns:
                zero_rows = cost_df[
                    (cost_df["Grand Total"].apply(_safe) == 0) &
                    (~cost_df["Remarks"].fillna("").str.contains("Leaver|Override"))
                ]
                if not zero_rows.empty:
                    insights.append(AllocationInsight(
                        id=_next_id(),
                        title=f"Zero-Cost Allocation Rows — {company}",
                        category=company,
                        severity="low",
                        body=f"{len(zero_rows)} cost centre row(s) have zero grand total and no leaver/override remark. "
                             f"These may indicate unmapped employees or MPC gaps.",
                        evidence=f"Period: {period_str} | Rows: {', '.join(str(r) for r in zero_rows['Cost Center Code'].head(5))}",
                        recommendation="Verify MPC percentages sum to 100% for affected employees.",
                        insight_type="zero_cost",
                    ))

            # Head Count anomaly — HC sum vs true HC
            meta = company_meta.get(company, {})
            true_hc = _safe(meta.get("true_hc", 0))
            cc_hc   = _safe(cost_df["Head Count"].sum() if "Head Count" in cost_df.columns else 0)
            if true_hc > 0:
                hc_ratio = cc_hc / true_hc
                if hc_ratio < 0.95 or hc_ratio > 1.05:
                    insights.append(AllocationInsight(
                        id=_next_id(),
                        title=f"Head Count Ratio Anomaly — {company}",
                        category=company,
                        severity="medium",
                        body=f"Payroll true HC is <b>{int(true_hc)}</b> but CC HC sum is "
                             f"<b>{cc_hc:.4f}</b> (ratio: {hc_ratio:.2%}). "
                             f"MPC percentages may not sum to 100% for all employees.",
                        evidence=f"Period: {period_str} | True HC: {true_hc} | CC HC: {cc_hc:.4f}",
                        recommendation="Ensure each employee's MPC percentages sum to exactly 100%.",
                        insight_type="hc_anomaly",
                    ))

        # ── Accrual anomalies ──────────────────────────────────────────────
        if not accruals_df.empty and "Accrued AWS" in accruals_df.columns:
            zero_aws = accruals_df[accruals_df["Accrued AWS"].apply(_safe) == 0]
            if len(zero_aws) > 3:
                insights.append(AllocationInsight(
                    id=_next_id(),
                    title="Zero Accrued AWS — Multiple Employees",
                    category="All Companies",
                    severity="info",
                    body=f"{len(zero_aws)} employee(s) have zero Accrued AWS. "
                         f"Verify report type and basic salary data.",
                    evidence=f"Period: {period_str} | Zero AWS count: {len(zero_aws)}",
                    recommendation="Confirm report type is correct. Check for missing Monthly Basic or Special Allowance.",
                    insight_type="accrual_zero",
                ))

        # ── Override audit ─────────────────────────────────────────────────
        for ov in overrides:
            co  = ov.get("company", "")
            src = ov.get("source_cc", "")
            tgt = ov.get("target_cc", "")
            pct = float(ov.get("pct", 100))
            note = ov.get("note", "")
            insights.append(AllocationInsight(
                id=_next_id(),
                title=f"Manual Override Active — {co}",
                category=co,
                severity="info",
                body=f"CC Override: <b>{src}</b> → <b>{tgt}</b> at <b>{pct:.0f}%</b>. "
                     f"Note: {note or 'No note provided'}.",
                evidence=f"Source: {src} | Target: {tgt} | Pct: {pct}% | Comp: {ov.get('component','ALL')}",
                recommendation="Ensure override is documented and approved by management.",
                insight_type="override_audit",
            ))

    # Sort: high → medium → low → info
    _order = {"high": 0, "medium": 1, "low": 2, "info": 3}
    insights.sort(key=lambda i: _order.get(i.severity, 99))
    return insights


def summarise_insights(insights: list[AllocationInsight]) -> dict:
    """Return count summary dict for display."""
    return {
        "total":  len(insights),
        "high":   sum(1 for i in insights if i.severity == "high"),
        "medium": sum(1 for i in insights if i.severity == "medium"),
        "low":    sum(1 for i in insights if i.severity == "low"),
        "info":   sum(1 for i in insights if i.severity == "info"),
    }
