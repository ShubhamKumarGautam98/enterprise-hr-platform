"""
core/business/payroll_reconciliation/analytics.py
──────────────────────────────────────────────────
Analytics runtime for the Payroll Reconciliation module.

Generates four KPI groups from reconciliation engine output:
  • Headcount KPIs
  • Payroll KPIs
  • Control KPIs
  • Risk KPIs

Output is a list of KPI card dicts compatible with the platform's
existing render_kpi_grid() component.
"""

from __future__ import annotations

import pandas as pd

from core.business_logic.payroll_reconciliation.state import append_audit_event


# ════════════════════════════════════════════════════════════════════
# KPI CARD BUILDER
# ════════════════════════════════════════════════════════════════════

def _card(
    title: str,
    value: str,
    icon: str,
    subtitle: str = "",
    delta: str = "",
    delta_positive: bool | None = None,
) -> dict:
    """Build a KPI card dict in the platform's render_kpi_grid format."""
    return {
        "title":          title,
        "value":          value,
        "icon":           icon,
        "subtitle":       subtitle,
        "delta":          delta,
        "delta_positive": delta_positive,
    }


# ════════════════════════════════════════════════════════════════════
# HEADCOUNT KPIs
# ════════════════════════════════════════════════════════════════════

def _headcount_kpis(counts: dict) -> list[dict]:
    return [
        _card("Opening Headcount", str(counts["opening"]), "👥",
              "Prior period employees"),
        _card("New Hires", str(counts["new"]), "🟢",
              "Joined this period",
              delta=f"+{counts['new']}" if counts["new"] else "None",
              delta_positive=counts["new"] > 0),
        _card("Leavers", str(counts["leavers"]), "🔴",
              "Exited this period",
              delta=f"-{counts['leavers']}" if counts["leavers"] else "None",
              delta_positive=False if counts["leavers"] else None),
        _card("Closing Headcount", str(counts["closing"]), "👥",
              "Current period employees"),
    ]


# ════════════════════════════════════════════════════════════════════
# PAYROLL KPIs
# ════════════════════════════════════════════════════════════════════

def _payroll_kpis(totals: dict) -> list[dict]:
    prior_gross, curr_gross = totals["Gross wages"]
    _prior_net,  _curr_net  = totals["Net wages"]
    variance     = curr_gross - prior_gross
    variance_pct = (variance / prior_gross * 100) if prior_gross else 0.0
    positive     = variance >= 0

    return [
        _card("Previous Payroll", f"{prior_gross:,.2f}", "💰",
              "Gross wages — prior period"),
        _card("Current Payroll",  f"{curr_gross:,.2f}",  "💰",
              "Gross wages — current period"),
        _card("Payroll Variance", f"{variance:+,.2f}",   "📊",
              "Gross movement",
              delta=f"{variance_pct:+.2f}%", delta_positive=positive),
        _card("Payroll Variance %", f"{variance_pct:+.2f}%",
              "📈" if positive else "📉",
              "Period-over-period change", delta_positive=positive),
    ]


# ════════════════════════════════════════════════════════════════════
# CONTROL KPIs
# ════════════════════════════════════════════════════════════════════

def _control_kpis(counts: dict, exceptions: pd.DataFrame) -> list[dict]:
    total_emp  = counts["closing"]
    matched    = counts["continuing"]
    recon_pct  = (matched / total_emp * 100) if total_emp else 0.0
    recon_clean = recon_pct >= 100.0

    def _count(check_prefix: str) -> int:
        if exceptions.empty:
            return 0
        return int(
            (exceptions["Check"].str.startswith(check_prefix) &
             (exceptions["Severity"] == "ERROR")).sum()
        )

    gross_ex    = _count("Gross")
    net_ex      = _count("Net")
    cpf_ex      = _count("CPF")
    treasury_ex = _count("Payout")

    return [
        _card("Matched Employees", f"{matched:,}", "✅",
              "Employees in both periods"),
        _card("Reconciliation %",  f"{recon_pct:.1f}%", "🎯",
              "Continuing employee match rate",
              delta="Clean" if recon_clean else f"{total_emp - matched} unmatched",
              delta_positive=recon_clean),
        _card("Gross Exceptions",  str(gross_ex),    "⚠️" if gross_ex else "✅",
              "Gross composition errors",
              delta="Clean" if not gross_ex else f"{gross_ex} error(s)",
              delta_positive=not gross_ex),
        _card("Net Exceptions",    str(net_ex),      "⚠️" if net_ex else "✅",
              "Net composition errors",
              delta="Clean" if not net_ex else f"{net_ex} error(s)",
              delta_positive=not net_ex),
        _card("CPF Exceptions",    str(cpf_ex),      "⚠️" if cpf_ex else "✅",
              "CPF compliance errors",
              delta="Clean" if not cpf_ex else f"{cpf_ex} error(s)",
              delta_positive=not cpf_ex),
        _card("Treasury Exceptions", str(treasury_ex), "⚠️" if treasury_ex else "✅",
              "Payout split errors",
              delta="Clean" if not treasury_ex else f"{treasury_ex} error(s)",
              delta_positive=not treasury_ex),
    ]


# ════════════════════════════════════════════════════════════════════
# RISK KPIs
# ════════════════════════════════════════════════════════════════════

def _risk_kpis(exceptions: pd.DataFrame) -> list[dict]:
    if exceptions.empty:
        critical = warnings = infos = high_variance = 0
    else:
        critical      = int((exceptions["Severity"] == "ERROR").sum())
        warnings      = int((exceptions["Severity"] == "WARNING").sum())
        infos         = int((exceptions["Severity"] == "INFO").sum())
        high_variance = int((exceptions["Check"] == "Pay rate change").sum())

    risk_level    = "HIGH" if critical > 5 else "MEDIUM" if critical > 0 else "LOW"
    risk_positive = risk_level == "LOW"

    return [
        _card("Critical Errors", str(critical), "🔴" if critical else "✅",
              "Errors requiring resolution",
              delta=f"{critical} error(s)" if critical else "None",
              delta_positive=not critical),
        _card("Warnings", str(warnings), "🟡" if warnings else "✅",
              "Warnings for review",
              delta=f"{warnings} warning(s)" if warnings else "None",
              delta_positive=not warnings),
        _card("Info Flags", str(infos), "🔵",
              "Informational findings"),
        _card("High Variance Employees", str(high_variance), "📊",
              "Pay rate changes detected",
              delta=risk_level, delta_positive=risk_positive),
    ]


# ════════════════════════════════════════════════════════════════════
# PUBLIC API
# ════════════════════════════════════════════════════════════════════

def generate_analytics(reconciliation_result: dict) -> dict:
    """
    Generate all KPI groups from a reconciliation engine result.

    Parameters
    ----------
    reconciliation_result : dict returned by PayrollReconciliationEngine.run()

    Returns
    -------
    dict with keys:
      headcount_kpis : list[dict]
      payroll_kpis   : list[dict]
      control_kpis   : list[dict]
      risk_kpis      : list[dict]
      all_kpis       : list[dict]  (flat, for single-grid rendering)
    """
    counts     = reconciliation_result["counts"]
    totals     = reconciliation_result["totals"]
    exceptions = reconciliation_result.get("exceptions", pd.DataFrame())

    hc_kpis   = _headcount_kpis(counts)
    pay_kpis  = _payroll_kpis(totals)
    ctrl_kpis = _control_kpis(counts, exceptions)
    risk_kpis = _risk_kpis(exceptions)

    append_audit_event("ANALYTICS_GENERATED", "KPI groups computed.", "INFO")

    return {
        "headcount_kpis": hc_kpis,
        "payroll_kpis":   pay_kpis,
        "control_kpis":   ctrl_kpis,
        "risk_kpis":      risk_kpis,
        "all_kpis":       hc_kpis + pay_kpis + ctrl_kpis + risk_kpis,
    }
