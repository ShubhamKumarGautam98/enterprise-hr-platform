"""
core/business_logic/variance/variance_analytics.py
────────────────────────────────────────────────────
Variance analytics dataset preparation runtime.

Responsibilities
────────────────
- Prepare chart-ready datasets for all variance analytics views
- Company comparison datasets
- Nett wages trend datasets
- Payroll concentration datasets
- Headcount movement datasets

This module prepares DATA ONLY.
NO Plotly rendering. NO Streamlit. NO chart drawing.

All outputs are plain Python dicts/lists — safe to pass to any
chart library (Plotly, Altair, etc.) from the UI layer.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from .models import VarianceRow


# ════════════════════════════════════════════════════════════════════
# ANALYTICS RUNTIME
# ════════════════════════════════════════════════════════════════════

class VarianceAnalytics:
    """
    Stateless analytics dataset preparation engine.

    Usage
    -----
    analytics = VarianceAnalytics()
    datasets = analytics.prepare(normalized_data, variance_rows)
    """

    def prepare(
        self,
        normalized_data: dict[str, list[dict]],
        variance_rows:   list[VarianceRow],
    ) -> dict[str, Any]:
        """
        Prepare all analytics datasets in a single call.

        Returns
        -------
        dict with keys:
            nett_wages_comparison     — bar chart data (April vs May per company)
            company_payroll_movement  — movement delta + % per company
            payroll_concentration     — pie/donut chart data (May share per company)
            headcount_movement        — headcount delta per company
            classification_breakdown  — classification distribution
            severity_distribution     — severity counts
        """
        return {
            "nett_wages_comparison":    self._nett_wages_comparison(normalized_data),
            "company_payroll_movement": self._company_payroll_movement(normalized_data),
            "payroll_concentration":    self._payroll_concentration(normalized_data),
            "headcount_movement":       self._headcount_movement(normalized_data),
            "classification_breakdown": self._classification_breakdown(variance_rows),
            "severity_distribution":    self._severity_distribution(variance_rows),
        }

    # ────────────────────────────────────────────────────────────────
    # NETT WAGES COMPARISON  (bar chart: April vs May per company)
    # ────────────────────────────────────────────────────────────────

    def _nett_wages_comparison(
        self, normalized_data: dict[str, list[dict]]
    ) -> list[dict]:
        """
        Chart-ready dataset for grouped bar (April / May per company).

        Returns
        -------
        list[dict]:
            [{company_short, company_full, april, may, variance, variance_percent}]
            Sorted ascending by April value.
        """
        rows = []
        for company, data_rows in normalized_data.items():
            nw = next((r for r in data_rows if r.get("Item") == "NETT WAGES"), None)
            if nw is None:
                continue
            april = float(nw.get("April", 0.0) or 0.0)
            may   = float(nw.get("May",   0.0) or 0.0)
            var   = may - april
            pct   = (var / april * 100) if april != 0.0 else None
            rows.append({
                "company_short":    _extract_short(company),
                "company_full":     _extract_full(company),
                "april":            april,
                "may":              may,
                "variance":         round(var, 2),
                "variance_percent": round(pct, 2) if pct is not None else None,
            })
        return sorted(rows, key=lambda r: r["april"])

    # ────────────────────────────────────────────────────────────────
    # COMPANY PAYROLL MOVEMENT  (bar chart: variance % per company)
    # ────────────────────────────────────────────────────────────────

    def _company_payroll_movement(
        self, normalized_data: dict[str, list[dict]]
    ) -> list[dict]:
        """
        Chart-ready dataset for horizontal bar chart of payroll % movement.

        Returns
        -------
        list[dict]:
            [{company_short, variance, variance_percent, direction}]
            Sorted by variance_percent descending.
        """
        rows = []
        for company, data_rows in normalized_data.items():
            nw = next((r for r in data_rows if r.get("Item") == "NETT WAGES"), None)
            if nw is None:
                continue
            april = float(nw.get("April", 0.0) or 0.0)
            may   = float(nw.get("May",   0.0) or 0.0)
            var   = may - april
            pct   = (var / april * 100) if april != 0.0 else 0.0
            rows.append({
                "company_short":    _extract_short(company),
                "variance":         round(var, 2),
                "variance_percent": round(pct, 2),
                "direction":        "increase" if var >= 0 else "decrease",
            })
        return sorted(rows, key=lambda r: r["variance_percent"], reverse=True)

    # ────────────────────────────────────────────────────────────────
    # PAYROLL CONCENTRATION  (pie/donut: May share per company)
    # ────────────────────────────────────────────────────────────────

    def _payroll_concentration(
        self, normalized_data: dict[str, list[dict]]
    ) -> list[dict]:
        """
        Chart-ready dataset for donut chart showing May payroll share.

        Returns
        -------
        list[dict]:
            [{company_short, may_wages, share_percent}]
            Sorted by may_wages descending.
        """
        rows = []
        for company, data_rows in normalized_data.items():
            nw = next((r for r in data_rows if r.get("Item") == "NETT WAGES"), None)
            if nw is None:
                continue
            may = float(nw.get("May", 0.0) or 0.0)
            rows.append({"company_short": _extract_short(company), "may_wages": may})

        total = sum(r["may_wages"] for r in rows)
        for r in rows:
            r["share_percent"] = round(r["may_wages"] / total * 100, 2) if total else 0.0

        return sorted(rows, key=lambda r: r["may_wages"], reverse=True)

    # ────────────────────────────────────────────────────────────────
    # HEADCOUNT MOVEMENT  (bar chart: delta per company)
    # ────────────────────────────────────────────────────────────────

    def _headcount_movement(
        self, normalized_data: dict[str, list[dict]]
    ) -> list[dict]:
        """
        Chart-ready dataset for headcount delta per company.

        Returns
        -------
        list[dict]:
            [{company_short, april_hc, may_hc, delta, direction}]
        """
        rows = []
        for company, data_rows in normalized_data.items():
            hc = next((r for r in data_rows if r.get("Item") == "Employee Count"), None)
            if hc is None:
                continue
            april = int(hc.get("April", 0) or 0)
            may   = int(hc.get("May",   0) or 0)
            rows.append({
                "company_short": _extract_short(company),
                "april_hc":      april,
                "may_hc":        may,
                "delta":         may - april,
                "direction":     "increase" if may >= april else "decrease",
            })
        return sorted(rows, key=lambda r: r["may_hc"], reverse=True)

    # ────────────────────────────────────────────────────────────────
    # CLASSIFICATION BREAKDOWN  (horizontal bar or treemap)
    # ────────────────────────────────────────────────────────────────

    def _classification_breakdown(
        self, variance_rows: list[VarianceRow]
    ) -> list[dict]:
        """
        Classification distribution across all rows.

        Returns
        -------
        list[dict]:
            [{classification, count, percent}]
        """
        counts: dict[str, int] = {}
        for row in variance_rows:
            counts[row.classification] = counts.get(row.classification, 0) + 1

        total = sum(counts.values())
        return [
            {
                "classification": cls,
                "count":          cnt,
                "percent":        round(cnt / total * 100, 1) if total else 0.0,
            }
            for cls, cnt in sorted(counts.items(), key=lambda x: -x[1])
        ]

    # ────────────────────────────────────────────────────────────────
    # SEVERITY DISTRIBUTION
    # ────────────────────────────────────────────────────────────────

    def _severity_distribution(
        self, variance_rows: list[VarianceRow]
    ) -> dict[str, int]:
        """
        Count rows by severity level.

        Returns
        -------
        dict: {severity_label: count}
        """
        counts: dict[str, int] = {}
        for row in variance_rows:
            counts[row.severity] = counts.get(row.severity, 0) + 1
        return counts


# ════════════════════════════════════════════════════════════════════
# DATAFRAME BUILDERS  (for st.dataframe() rendering)
# ════════════════════════════════════════════════════════════════════

def build_summary_dataframe(
    normalized_data: dict[str, list[dict]],
    variance_rows:   list[VarianceRow],
) -> pd.DataFrame:
    """
    Build company-level summary DataFrame for the summary table.

    Columns: Company, April Nett Wages, May Nett Wages, Variance,
             Variance (%), Headcount (May), High Variance Items
    """
    # Index variance rows by company for fast lookup
    company_critical: dict[str, int] = {}
    for row in variance_rows:
        if row.severity in ("high", "critical"):
            company_critical[row.company] = company_critical.get(row.company, 0) + 1

    records = []
    for company, data_rows in normalized_data.items():
        nw = next((r for r in data_rows if r.get("Item") == "NETT WAGES"), None)
        hc = next((r for r in data_rows if r.get("Item") == "Employee Count"), None)
        if nw is None:
            continue

        april  = float(nw.get("April", 0.0) or 0.0)
        may    = float(nw.get("May",   0.0) or 0.0)
        var    = may - april
        pct    = (var / april * 100) if april != 0.0 else None
        hc_may = int(hc.get("May", 0) or 0) if hc else 0

        records.append({
            "Company":           _extract_short(company),
            "April Nett Wages":  april,
            "May Nett Wages":    may,
            "Variance":          round(var, 2),
            "Variance (%)":      round(pct, 2) if pct is not None else None,
            "Headcount (May)":   hc_may,
            "High Variance":     company_critical.get(company, 0),
        })

    return pd.DataFrame(records)


def build_company_detail_dataframe(
    company: str,
    variance_rows: list[VarianceRow],
    remarks_store: dict[str, dict[str, str]] | None = None,
) -> pd.DataFrame:
    """
    Build per-company detail DataFrame for the detail table.

    Columns: Pay Component, April 2026, May 2026, Variance,
             Variance (%), Classification, Remarks
    """
    company_rows = [r for r in variance_rows if r.company == company]
    remarks_store = remarks_store or {}
    company_remarks = remarks_store.get(company, {})

    records = []
    for row in company_rows:
        records.append({
            "Pay Component":  row.pay_component,
            "April 2026":     row.april_value,
            "May 2026":       row.may_value,
            "Variance":       row.variance,
            "Variance (%)":   row.variance_percent,
            "Classification": row.classification,
            "Remarks":        company_remarks.get(row.pay_component, row.remarks),
        })

    return pd.DataFrame(records)


# ════════════════════════════════════════════════════════════════════
# UTILITIES
# ════════════════════════════════════════════════════════════════════

def _extract_short(company: str) -> str:
    """Extract the short code from 'SHORT (FULL NAME)' format."""
    idx = company.find("(")
    return company[:idx].strip() if idx > 0 else company.strip()


def _extract_full(company: str) -> str:
    """Extract the full legal name from 'SHORT (FULL NAME)' format."""
    first = company.find("(")
    last  = company.rfind(")")
    if first > 0 and last > first:
        return company[first + 1:last].strip()
    return company.strip()
