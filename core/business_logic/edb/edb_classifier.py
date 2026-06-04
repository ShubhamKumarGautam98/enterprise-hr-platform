"""
core/business_logic/edb/edb_classifier.py
──────────────────────────────────────────
Enterprise EDB Business Classification Layer.

Responsibility
──────────────
Apply business categorisation rules and display normalisation to validated
EDB payroll records. This layer transforms a structurally valid DataFrame
into a business-enriched DataFrame ready for aggregation and export.

Classification rules applied
─────────────────────────────
1. Salary banding:      FULL BASIC >= 4000 → "Greater than 4000"
                        FULL BASIC <  4000 → "Less than 4000"

   Classification source field (FIX — 2026-06):
   The legacy EDB report classifies employees using FULL BASIC, not
   BASIC SALARY. BASIC SALARY may reflect a prorated amount (partial
   month, back-pay adjustments, etc.) while FULL BASIC is the
   employee's contractual monthly wage — the correct basis for
   MOM EDB reporting.

2. Company display:     COMPANYDESC → title-cased, stripped Company_Display column.

3. Employee ID:         String-stripped EMP NO column.

Design rules
────────────
- NO Streamlit imports or references.
- Returns a new DataFrame; does not mutate the input.
- All transformations are deterministic and idempotent.
- Column names added here are the canonical names used by all downstream layers.

Future extensibility
────────────────────
- Add `classify_citizen_status()` for CPF contribution band logic.
- Add `classify_employment_type()` for contract vs permanent distinction.
- Extend salary bands via configuration rather than hardcoded constants.
"""

from __future__ import annotations

import pandas as pd


# ════════════════════════════════════════════════════════════════════
# CLASSIFICATION CONSTANTS
# ════════════════════════════════════════════════════════════════════

SALARY_THRESHOLD      = 4000
CATEGORY_ABOVE_4K     = "Greater than 4000"
CATEGORY_BELOW_4K     = "Less than 4000"

COMPANY_COL           = "COMPANYDESC"
EMP_ID_COL            = "EMP NO"
COMPANY_DISPLAY_COL   = "Company_Display"
CATEGORY_COL          = "Category"

# Classification source field.
# Legacy EDB report uses FULL BASIC (contractual monthly wage),
# not BASIC SALARY (which may be prorated for partial months).
# BASIC SALARY is retained in the working sheet for reference.
CLASSIFICATION_SALARY_COLUMN = "FULL BASIC"
FALLBACK_SALARY_COLUMN       = "BASIC SALARY"


# ════════════════════════════════════════════════════════════════════
# EDB CLASSIFIER
# ════════════════════════════════════════════════════════════════════

class EDBClassifier:
    """
    Enterprise business classification engine for EDB payroll records.

    Receives a validated, type-coerced DataFrame from EDBValidator and
    enriches it with classification columns consumed by EDBSummary and
    EDBExporter.

    Stateless — safe to instantiate once and reuse across pipeline runs.
    """

    def classify(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Apply all EDB business classification rules to the validated DataFrame.

        Parameters
        ----------
        df : Validated, type-coerced DataFrame from EDBValidator.
             Must contain: COMPANYDESC, FULL BASIC (or BASIC SALARY), EMP NO.

        Returns
        -------
        pd.DataFrame — new DataFrame with added classification columns:
            - Company_Display  : Title-cased, stripped company name.
            - Category         : Salary band classification label.
        """
        result = df.copy()

        result = self._normalise_employee_id(result)
        result = self._add_company_display(result)
        result = self._add_salary_category(result)

        return result

    # ── Classification: Employee ID ───────────────────────────────────

    def _normalise_employee_id(self, df: pd.DataFrame) -> pd.DataFrame:
        """Strip whitespace from Employee ID values for clean reporting."""
        df = df.copy()
        df[EMP_ID_COL] = df[EMP_ID_COL].astype(str).str.strip()
        return df

    # ── Classification: Company Display ──────────────────────────────

    def _add_company_display(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Derive Company_Display from COMPANYDESC.

        Applies title-casing for consistent display across grouped summary
        and export sheets. Handles NaN values gracefully.
        """
        df = df.copy()
        df[COMPANY_DISPLAY_COL] = df[COMPANY_COL].apply(self._to_proper_case)
        return df

    # ── Classification: Salary Band ───────────────────────────────────

    def _add_salary_category(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Apply EDB salary banding using FULL BASIC per MOM reporting convention.

        Classification field resolution order:
          1. FULL BASIC  — contractual monthly wage (preferred; legacy-equivalent)
          2. BASIC SALARY — fallback if FULL BASIC is absent

        Rule:   classification_value >= 4,000 → "Greater than 4000"
                classification_value <  4,000 → "Less than 4000"

        Rows where the classification field is NaN are assigned "Less than 4000"
        to prevent exclusion from totals; they will already have CRITICAL
        validation issues flagged upstream.
        """
        df = df.copy()

        # Resolve classification column
        if CLASSIFICATION_SALARY_COLUMN in df.columns:
            salary_series = pd.to_numeric(df[CLASSIFICATION_SALARY_COLUMN], errors="coerce")
        else:
            salary_series = pd.to_numeric(df[FALLBACK_SALARY_COLUMN], errors="coerce")

        df[CATEGORY_COL] = salary_series.apply(self._classify_salary)
        return df

    # ── Helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _to_proper_case(value) -> str:
        """
        Convert value to title case with enterprise-safe null handling.

        Returns empty string for NaN/None to prevent 'nan' appearing
        in export reports.
        """
        if pd.isna(value):
            return ""
        return str(value).strip().title()

    @staticmethod
    def _classify_salary(value) -> str:
        """
        Apply salary threshold classification per EDB reporting rules.

        NaN salaries are classified as below-threshold; the CRITICAL
        validation issue generated upstream identifies these records.
        """
        try:
            amount = float(value)
            return CATEGORY_ABOVE_4K if amount >= SALARY_THRESHOLD else CATEGORY_BELOW_4K
        except (TypeError, ValueError):
            return CATEGORY_BELOW_4K