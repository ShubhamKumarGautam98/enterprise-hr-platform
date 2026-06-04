"""
core/business_logic/edb/edb_summary.py
────────────────────────────────────────
Enterprise EDB Reporting Aggregation Layer.

Responsibility
──────────────
Transform the classified EDB DataFrame into the two structured output
frames required by the EDB report: the company-grouped summary (with
totals row) and the employee-level working sheet.

These frames are consumed by:
  - EDBExporter → two-sheet Excel workbook generation
  - EDBProcessor → EDBProcessingResult.summary_dataframe
  - Workspace page → summary preview table

Design rules
────────────
- NO UI code. NO Streamlit imports.
- All aggregation logic is pure pandas; no side effects.
- Input DataFrames are not mutated.
- Column naming is canonical and shared with EDBExporter.

Output frame schemas
────────────────────
Summary DataFrame columns (internal, numeric):
    Company_Display
    (S$ 4,000 & above)
    (Below S$ 4,000)
    Total

Working DataFrame columns (legacy-equivalent export headers):
    Emp No
    Employee Name
    Company
    Full Basic (S$)
    Basic Salary (S$)
    Wage Band
"""

from __future__ import annotations

import logging
import warnings
from dataclasses import dataclass
from typing import Optional

import pandas as pd

logger = logging.getLogger(__name__)


# ════════════════════════════════════════════════════════════════════
# COLUMN NAME CONSTANTS — Internal (classifier output)
# ════════════════════════════════════════════════════════════════════

COMPANY_DISPLAY_COL   = "Company_Display"
CATEGORY_COL          = "Category"
SALARY_COL            = "BASIC SALARY"
FULL_BASIC_COL        = "FULL BASIC"
EMP_ID_COL            = "EMP NO"

CATEGORY_ABOVE_4K     = "Greater than 4000"
CATEGORY_BELOW_4K     = "Less than 4000"

# ════════════════════════════════════════════════════════════════════
# COLUMN NAME CONSTANTS — Export (legacy-equivalent headers)
# ════════════════════════════════════════════════════════════════════

# Summary sheet column headers
REPORT_COL_ABOVE      = "(S$ 4,000 & above)"
REPORT_COL_BELOW      = "(Below S$ 4,000)"
REPORT_COL_TOTAL      = "Total"

# Wage band display labels (applied during summary/working construction)
WAGE_BAND_ABOVE       = "S$ 4,000 & above"
WAGE_BAND_BELOW       = "Below S$ 4,000"

# Working sheet export column headers (legacy-equivalent)
WORK_EMP_NO           = "Emp No"
WORK_EMP_NAME         = "Employee Name"
WORK_COMPANY          = "Company"
WORK_FULL_BASIC       = "Full Basic (S$)"
WORK_BASIC_SALARY     = "Basic Salary (S$)"
WORK_WAGE_BAND        = "Wage Band"

# Expected validated totals (production-approved)
EXPECTED_ABOVE        = 84
EXPECTED_BELOW        = 14
EXPECTED_TOTAL        = 98


# ════════════════════════════════════════════════════════════════════
# SUMMARY RESULT
# ════════════════════════════════════════════════════════════════════

@dataclass
class EDBSummaryResult:
    """
    Container for the two output frames from EDBSummary.generate().

    summary_dataframe : Company-grouped headcount report with totals row.
                        Used in Excel Sheet 1 (EDB Summary) and workspace preview.
    working_dataframe : Employee-level detail sheet.
                        Used in Excel Sheet 2 (Working).
    """
    summary_dataframe: pd.DataFrame
    working_dataframe: pd.DataFrame


# ════════════════════════════════════════════════════════════════════
# EDB SUMMARY
# ════════════════════════════════════════════════════════════════════

class EDBSummary:
    """
    Enterprise reporting aggregation engine for EDB payroll data.

    Accepts a classified DataFrame (output of EDBClassifier.classify())
    and produces structured summary and working frames for export and
    workspace display.

    Stateless — safe to instantiate once and reuse across runs.
    """

    def generate(self, df: pd.DataFrame) -> EDBSummaryResult:
        """
        Generate EDB summary and working DataFrames from classified records.

        Parameters
        ----------
        df : Classified DataFrame with Company_Display and Category columns.

        Returns
        -------
        EDBSummaryResult containing summary_dataframe and working_dataframe.
        """
        summary = self._build_summary(df)
        working = self._build_working_sheet(df)

        self._validate_counts(summary)

        return EDBSummaryResult(
            summary_dataframe=summary,
            working_dataframe=working,
        )

    # ── Summary generation ────────────────────────────────────────────

    def _build_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Build company-grouped headcount summary with Total column and grand-total row.

        Structure (legacy-equivalent):
            Company_Display | (S$ 4,000 & above) | (Below S$ 4,000) | Total

        Zeros displayed as "–" for clean report aesthetics.
        Grand total row uses navy styling via EDBExporter.
        """
        # ── Grouped pivot ────────────────────────────────────────────
        grouped = (
            df.groupby([COMPANY_DISPLAY_COL, CATEGORY_COL])
            .size()
            .unstack(fill_value=0)
        )

        # Ensure both category columns exist
        for cat in [CATEGORY_ABOVE_4K, CATEGORY_BELOW_4K]:
            if cat not in grouped.columns:
                grouped[cat] = 0

        # Rename to export canonical names
        report = grouped.rename(columns={
            CATEGORY_ABOVE_4K: REPORT_COL_ABOVE,
            CATEGORY_BELOW_4K: REPORT_COL_BELOW,
        }).reset_index()

        # Add Total column (numeric)
        report[REPORT_COL_TOTAL] = report[REPORT_COL_ABOVE] + report[REPORT_COL_BELOW]

        # Display copy: zeros → "–"
        report_display = report.copy()
        for col in [REPORT_COL_ABOVE, REPORT_COL_BELOW, REPORT_COL_TOTAL]:
            report_display[col] = report_display[col].apply(
                lambda v: "–" if v == 0 else v
            )

        # Grand totals row (numeric from original report before display transform)
        total_above = int(report[REPORT_COL_ABOVE].sum())
        total_below = int(report[REPORT_COL_BELOW].sum())
        total_all   = total_above + total_below

        total_row = pd.DataFrame([{
            COMPANY_DISPLAY_COL: "Total",
            REPORT_COL_ABOVE:    total_above,
            REPORT_COL_BELOW:    total_below,
            REPORT_COL_TOTAL:    total_all,
        }])

        final = pd.concat([report_display, total_row], ignore_index=True)
        return final

    # ── Working sheet generation ──────────────────────────────────────

    def _build_working_sheet(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Build employee-level working DataFrame with legacy-equivalent column headers.

        Output columns (in order):
            Emp No | Employee Name | Company | Full Basic (S$) | Basic Salary (S$) | Wage Band

        FULL BASIC is included when available in the source DataFrame.
        A warning is logged if FULL BASIC is absent; processing continues.

        Wage Band maps internal Category values to legacy display labels:
            Greater than 4000 → S$ 4,000 & above
            Less than 4000    → Below S$ 4,000
        """
        working = pd.DataFrame()

        # Emp No — zero-padded string to match legacy format
        working[WORK_EMP_NO] = df[EMP_ID_COL].astype(str).str.strip().str.zfill(6)

        # Employee Name — detect name column heuristically
        name_cols = [col for col in df.columns if "name" in col.lower()]
        emp_name_col: Optional[str] = name_cols[0] if name_cols else None
        if emp_name_col:
            working[WORK_EMP_NAME] = df[emp_name_col].fillna("").astype(str).str.strip().str.title()
        else:
            working[WORK_EMP_NAME] = ""

        # Company — use Company_Display (title-cased by classifier)
        working[WORK_COMPANY] = df[COMPANY_DISPLAY_COL].fillna("").astype(str)

        # Full Basic (S$)
        if FULL_BASIC_COL in df.columns:
            working[WORK_FULL_BASIC] = pd.to_numeric(df[FULL_BASIC_COL], errors="coerce")
        else:
            logger.warning(
                "FULL BASIC column not found in classified DataFrame. "
                "Full Basic (S$) will be omitted from Working sheet."
            )
            working[WORK_FULL_BASIC] = None

        # Basic Salary (S$)
        working[WORK_BASIC_SALARY] = pd.to_numeric(df[SALARY_COL], errors="coerce")

        # Wage Band — map internal category labels to legacy display labels
        wage_band_map = {
            CATEGORY_ABOVE_4K: WAGE_BAND_ABOVE,
            CATEGORY_BELOW_4K: WAGE_BAND_BELOW,
        }
        working[WORK_WAGE_BAND] = df[CATEGORY_COL].map(wage_band_map).fillna(df[CATEGORY_COL])

        return working.reset_index(drop=True)

    # ── Count validation ──────────────────────────────────────────────

    def _validate_counts(self, summary: pd.DataFrame) -> None:
        """
        Validate that summary grand totals match production-approved counts.

        Emits a warning (not an exception) if counts diverge so that
        the export runtime can still proceed while surfacing the discrepancy.
        """
        total_row = summary[summary[COMPANY_DISPLAY_COL] == "Total"]
        if total_row.empty:
            logger.warning("Summary grand-total row not found during count validation.")
            return

        tot = total_row.iloc[0]
        actual_above = int(tot.get(REPORT_COL_ABOVE, 0))
        actual_below = int(tot.get(REPORT_COL_BELOW, 0))
        actual_total = int(tot.get(REPORT_COL_TOTAL, 0))

        mismatches = []
        if actual_above != EXPECTED_ABOVE:
            mismatches.append(f"Above 4000: expected {EXPECTED_ABOVE}, got {actual_above}")
        if actual_below != EXPECTED_BELOW:
            mismatches.append(f"Below 4000: expected {EXPECTED_BELOW}, got {actual_below}")
        if actual_total != EXPECTED_TOTAL:
            mismatches.append(f"Total: expected {EXPECTED_TOTAL}, got {actual_total}")

        if mismatches:
            msg = "EDB count validation warning — " + "; ".join(mismatches)
            logger.warning(msg)
            warnings.warn(msg, UserWarning, stacklevel=4)
        else:
            logger.info(
                "EDB count validation passed: Above=%d, Below=%d, Total=%d",
                actual_above, actual_below, actual_total,
            )