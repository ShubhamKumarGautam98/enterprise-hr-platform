"""
core/business_logic/variance/variance_engine.py
─────────────────────────────────────────────────
Variance calculation runtime engine.

Responsibilities
────────────────
- April vs May payroll comparison
- Variance amount calculation (May - April)
- Variance percentage calculation
- Payroll movement (nett wages delta)
- Headcount movement (Employee Count delta)

Input:  normalized_data dict from VarianceParser
Output: list[VarianceRow] (unclassified — classification is VarianceClassifier's job)

NO Streamlit. NO UI. Pure calculation logic.
"""

from __future__ import annotations

from typing import Any

from .models import VarianceRow


# ════════════════════════════════════════════════════════════════════
# KEY ITEMS (pay components relevant to variance reporting)
# ════════════════════════════════════════════════════════════════════

KEY_ITEMS: list[str] = [
    "BASIC SALARY",
    "BACK PAY OF BASIC",
    "MONTHLY ALLOWANCE",
    "TRANSPORT ALLOWANCE",
    "HOUSING ALLOWANCE",
    "ANNUAL LEAVE PAY *",
    "ANNUAL WAGE SUPPLEMENT",
    "IT STANDBY ALLOWANCE",
    "PROFIT SHARING",
    "COMMISSION",
    "INCENTIVE PAYMENT",
    "SIGNED ON BONUS",
    "SPECIAL ALLOWANCE",
    "CHINESE DEV'T ASST. FUND",
    "MOSQUE MENDAKI BLDG FUND",
    "SINDA FUND",
    "33(UNPAID LEAVE)",
    "NATIONAL SERVICE PAY DEDUCTION",
    "FWL DEDUCTION",
    "NETT WAGES",
    "EMPLOYEE CPF",
    "EMPLOYER CPF",
    "SDF",
    "Employee Count",
]

SUMMARY_ITEMS: set[str] = {"NETT WAGES"}
HEADCOUNT_ITEM: str = "Employee Count"


# ════════════════════════════════════════════════════════════════════
# ENGINE
# ════════════════════════════════════════════════════════════════════

class VarianceEngine:
    """
    Stateless variance calculation engine.

    Processes normalized company data into a flat list of VarianceRows.
    Headcount and nett wages rows are included but flagged distinctly
    so downstream consumers (classifier, analytics) can handle them.

    Usage
    -----
    engine = VarianceEngine()
    rows = engine.calculate(normalized_data)
    """

    def calculate(
        self, normalized_data: dict[str, list[dict[str, Any]]]
    ) -> list[VarianceRow]:
        """
        Calculate variances for all companies and return flat VarianceRow list.

        Parameters
        ----------
        normalized_data : dict from VarianceParser.parse()

        Returns
        -------
        list[VarianceRow]
            One VarianceRow per (company, pay_component) pair.
            Only KEY_ITEMS rows are included.
        """
        rows: list[VarianceRow] = []

        for company, company_rows in normalized_data.items():
            for raw_row in company_rows:
                item = raw_row.get("Item", "")
                if item not in KEY_ITEMS:
                    continue

                april   = float(raw_row.get("April", 0.0) or 0.0)
                may     = float(raw_row.get("May",   0.0) or 0.0)
                variance = self._calculate_variance(april, may)
                pct      = self._calculate_variance_percent(april, variance)

                rows.append(
                    VarianceRow(
                        company          = company,
                        pay_component    = item,
                        april_value      = april,
                        may_value        = may,
                        variance         = variance,
                        variance_percent = pct,
                    )
                )

        return rows

    # ────────────────────────────────────────────────────────────────
    # PAYROLL MOVEMENT HELPERS
    # ────────────────────────────────────────────────────────────────

    def calculate_payroll_movement(
        self, normalized_data: dict[str, list[dict]]
    ) -> dict[str, dict[str, float]]:
        """
        Calculate nett wages movement per company.

        Returns
        -------
        dict[str, dict]
            {company_name: {april, may, variance, variance_percent}}
        """
        movement: dict[str, dict[str, float]] = {}

        for company, rows in normalized_data.items():
            nett_row = next(
                (r for r in rows if r.get("Item") == "NETT WAGES"), None
            )
            if nett_row is None:
                continue

            april    = float(nett_row.get("April", 0.0) or 0.0)
            may      = float(nett_row.get("May",   0.0) or 0.0)
            variance = self._calculate_variance(april, may)
            pct      = self._calculate_variance_percent(april, variance)

            movement[company] = {
                "april":            april,
                "may":              may,
                "variance":         variance,
                "variance_percent": pct if pct is not None else 0.0,
            }

        return movement

    def calculate_headcount_movement(
        self, normalized_data: dict[str, list[dict]]
    ) -> dict[str, dict[str, int | float]]:
        """
        Calculate headcount movement per company.

        Returns
        -------
        dict[str, dict]
            {company_name: {april, may, delta}}
        """
        movement: dict[str, dict] = {}

        for company, rows in normalized_data.items():
            hc_row = next(
                (r for r in rows if r.get("Item") == HEADCOUNT_ITEM), None
            )
            if hc_row is None:
                continue

            april = int(hc_row.get("April", 0) or 0)
            may   = int(hc_row.get("May",   0) or 0)

            movement[company] = {
                "april": april,
                "may":   may,
                "delta": may - april,
            }

        return movement

    # ────────────────────────────────────────────────────────────────
    # CALCULATION PRIMITIVES
    # ────────────────────────────────────────────────────────────────

    @staticmethod
    def _calculate_variance(april: float, may: float) -> float:
        """May minus April. Positive = increase, negative = decrease."""
        return round(may - april, 2)

    @staticmethod
    def _calculate_variance_percent(
        april: float, variance: float
    ) -> float | None:
        """
        Variance as a percentage of the April base.
        Returns None when April is zero (avoids division by zero).
        """
        if april == 0.0:
            return None
        return round((variance / april) * 100, 4)
