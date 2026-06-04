"""
core/business_logic/edb/edb_validator.py
─────────────────────────────────────────
Enterprise EDB Governance Validation Layer.

Responsibility
──────────────
Execute all structural and business-rule validations against the uploaded
payroll DataFrame before it enters the classification and aggregation
pipeline. Returns a strongly-typed EDBValidationResult that the
EDBProcessor uses to route workflow state.

Validation pipeline (ordered)
──────────────────────────────
1. Empty DataFrame check            → BLOCKER
2. Required column presence         → BLOCKER
3. Payroll total row exclusion      → (silent drop — phantom rows have no EMP NO,
                                       EMP NAME, or COMPANYDESC simultaneously)
4. Employee ID population check     → CRITICAL
5. Salary numeric coercion check    → CRITICAL
6. Company description population   → WARNING

Design rules
────────────
- NO Streamlit imports or references.
- NO side effects — pure function-style validator.
- All DataFrame mutations return new frames; originals are not modified.
- Issue IDs are deterministic (category + row) for audit deduplication.

Phantom row handling (FIX — 2026-06)
─────────────────────────────────────
PAYHISTORY exports append a payroll-total summary row at the bottom.
This row has a blank BASIC SALARY total (e.g. 1,063,925.43) but has
NO EMP NO, NO EMP NAME, and NO COMPANYDESC.  It is NOT an employee.

Because the source file is read with dtype=str (pandas 3.x StringDtype),
missing cells are stored as pd.NA — which .astype(str).str.strip().isin(…)
does NOT detect as 'nan'.  The pd.isna() check must be used instead.

The exclusion rule is: drop rows where EMP NO is pd.NA/null AND
COMPANYDESC is pd.NA/null (belt-and-suspenders guard against false drops).

Future extensibility
────────────────────
- Add `contract: EDBUploadContract` parameter for schema-driven validation.
- Add duplicate employee ID detection as a CRITICAL rule.
- Add salary range plausibility check as a WARNING rule.
"""

from __future__ import annotations

from typing import List

import pandas as pd

from core.business_logic.edb.models import (
    EDBValidationResult,
    ValidationIssue,
    IssueSeverity,
)


# ════════════════════════════════════════════════════════════════════
# REQUIRED COLUMN DEFINITIONS
# ════════════════════════════════════════════════════════════════════

REQUIRED_COLUMNS: list[str] = [
    "COMPANYDESC",
    "BASIC SALARY",
    "EMP NO",
]

COMPANY_COL = "COMPANYDESC"
SALARY_COL  = "BASIC SALARY"
EMP_ID_COL  = "EMP NO"
EMP_NAME_COL = "EMP NAME"


# ════════════════════════════════════════════════════════════════════
# EDB VALIDATOR
# ════════════════════════════════════════════════════════════════════

class EDBValidator:
    """
    Enterprise governance validation engine for EDB payroll files.

    Each validation rule is implemented as a private method that appends
    to the shared issue lists. The `validate()` entry point runs the
    full ordered pipeline and returns an EDBValidationResult.

    Stateless — safe to instantiate once and reuse across runs.
    """

    # ── Entry point ──────────────────────────────────────────────────

    def validate(self, df: pd.DataFrame) -> EDBValidationResult:
        """
        Execute the full governance validation pipeline.

        Parameters
        ----------
        df : Raw DataFrame from the upload intake layer.

        Returns
        -------
        EDBValidationResult — always returned; check `.is_valid` and
        `.blocker_errors` before allowing pipeline continuation.
        """
        warnings:        List[ValidationIssue] = []
        critical_errors: List[ValidationIssue] = []
        blocker_errors:  List[ValidationIssue] = []

        # ── Stage 1: Empty DataFrame ────────────────────────────────
        if self._check_empty(df, blocker_errors):
            return EDBValidationResult(
                is_valid          = False,
                warnings          = warnings,
                critical_errors   = critical_errors,
                blocker_errors    = blocker_errors,
                cleaned_dataframe = None,
            )

        # ── Stage 2: Required columns ───────────────────────────────
        missing_cols = self._check_required_columns(df, blocker_errors)
        if missing_cols:
            return EDBValidationResult(
                is_valid          = False,
                warnings          = warnings,
                critical_errors   = critical_errors,
                blocker_errors    = blocker_errors,
                cleaned_dataframe = None,
            )

        # ── Normalise column whitespace ──────────────────────────────
        cleaned = df.copy()
        cleaned.columns = cleaned.columns.str.strip()

        # ── Stage 3: Exclude phantom payroll total rows ──────────────
        # PAYHISTORY appends a grand-total row with no employee identity.
        # These rows must be removed before any further validation or
        # classification.  pd.isna() is required because pandas 3.x
        # StringDtype stores missing as pd.NA, not the string 'nan'.
        cleaned = self._exclude_phantom_total_rows(cleaned)

        # ── Stage 4: Employee ID population ─────────────────────────
        self._check_employee_ids(cleaned, critical_errors)

        # ── Stage 5: Salary numeric coercion ────────────────────────
        cleaned = self._check_and_coerce_salary(cleaned, critical_errors)

        # ── Stage 6: Company description population ──────────────────
        self._check_company_population(cleaned, warnings)

        # ── Determine validity ───────────────────────────────────────
        is_valid = (len(blocker_errors) == 0 and len(critical_errors) == 0)

        return EDBValidationResult(
            is_valid          = is_valid,
            warnings          = warnings,
            critical_errors   = critical_errors,
            blocker_errors    = blocker_errors,
            cleaned_dataframe = cleaned,
        )

    # ── Stage 1: Empty check ─────────────────────────────────────────

    def _check_empty(
        self,
        df: pd.DataFrame,
        blocker_errors: List[ValidationIssue],
    ) -> bool:
        """Return True (and append issue) if DataFrame is empty."""
        if df.empty:
            blocker_errors.append(ValidationIssue(
                issue_id         = self._make_id("EMPTY", -1),
                severity         = IssueSeverity.BLOCKER,
                category         = "SCHEMA",
                message          = "Uploaded file contains no data rows.",
                row_number       = -1,
                column_name      = "",
                suggested_action = (
                    "Verify the source PAYHISTORY file is not empty. "
                    "For Excel files, ensure header row is at row 6 (index 5)."
                ),
            ))
            return True
        return False

    # ── Stage 2: Required columns ────────────────────────────────────

    def _check_required_columns(
        self,
        df: pd.DataFrame,
        blocker_errors: List[ValidationIssue],
    ) -> list[str]:
        """
        Check all required columns are present. Returns list of missing columns.
        Appends one BLOCKER issue per missing column.
        """
        normalised_cols = [c.strip() for c in df.columns]
        missing = [col for col in REQUIRED_COLUMNS if col not in normalised_cols]

        for col in missing:
            blocker_errors.append(ValidationIssue(
                issue_id         = self._make_id("MISSING_COL", -1, col),
                severity         = IssueSeverity.BLOCKER,
                category         = "SCHEMA",
                message          = f"Required column not found: '{col}'.",
                row_number       = -1,
                column_name      = col,
                suggested_action = (
                    f"Ensure the source file contains a column named exactly '{col}'. "
                    "Check for leading/trailing spaces in column headers."
                ),
            ))
        return missing

    # ── Stage 3: Phantom payroll total row exclusion ─────────────────

    def _exclude_phantom_total_rows(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Remove payroll grand-total rows that are not employee records.

        PAYHISTORY exports include a summary row at the bottom with:
          - EMP NO     : blank / pd.NA
          - COMPANYDESC: blank / pd.NA
          - BASIC SALARY: sum of all salaries (large number)

        These rows must be dropped before classification and aggregation.

        Root cause: pandas 3.x StringDtype stores missing values as pd.NA.
        .astype(str).str.strip().isin(['nan', ...]) does NOT catch pd.NA —
        only pd.isna() reliably detects these values.

        Exclusion criterion: EMP NO is null AND COMPANYDESC is null.
        (Belt-and-suspenders: both must be null to avoid false exclusions.)
        """
        emp_no_null = df[EMP_ID_COL].apply(pd.isna)
        company_null = df[COMPANY_COL].apply(pd.isna)
        phantom_mask = emp_no_null & company_null

        phantom_count = phantom_mask.sum()
        if phantom_count > 0:
            import logging
            logger = logging.getLogger(__name__)
            logger.info(
                "Rows with blank employee identifiers (payroll total rows excluded): %s",
                phantom_count,
            )

        return df[~phantom_mask].copy().reset_index(drop=True)

    # ── Stage 4: Employee ID validation ──────────────────────────────

    def _check_employee_ids(
        self,
        df: pd.DataFrame,
        critical_errors: List[ValidationIssue],
    ) -> None:
        """
        Detect null or empty Employee ID values. Appends CRITICAL per offending row.
        Caps reporting at 20 issues to prevent UI overflow on large corrupt files.

        Uses pd.isna() in addition to string-based checks to handle both
        pandas 3.x pd.NA values and legacy string representations of null.
        """
        is_null = df[EMP_ID_COL].apply(pd.isna)
        is_empty_str = df[EMP_ID_COL].astype(str).str.strip().isin(["", "nan", "None", "NaN"])
        mask = is_null | is_empty_str
        bad_idx = df.index[mask].tolist()

        for row_num in bad_idx[:20]:
            critical_errors.append(ValidationIssue(
                issue_id         = self._make_id("EMP_ID_NULL", row_num),
                severity         = IssueSeverity.CRITICAL,
                category         = "EMPLOYEE_ID",
                message          = f"Row {row_num}: Employee ID is missing or empty.",
                row_number       = int(row_num),
                column_name      = EMP_ID_COL,
                suggested_action = (
                    "Populate Employee ID for all records. "
                    "Records without Employee IDs cannot be included in EDB reporting."
                ),
            ))

        if len(bad_idx) > 20:
            critical_errors.append(ValidationIssue(
                issue_id         = self._make_id("EMP_ID_OVERFLOW", -1),
                severity         = IssueSeverity.CRITICAL,
                category         = "EMPLOYEE_ID",
                message          = (
                    f"{len(bad_idx)} records have missing Employee IDs. "
                    "First 20 rows reported above."
                ),
                suggested_action = "Perform a bulk Employee ID audit on the source PAYHISTORY export.",
            ))

    # ── Stage 5: Salary coercion ─────────────────────────────────────

    def _check_and_coerce_salary(
        self,
        df: pd.DataFrame,
        critical_errors: List[ValidationIssue],
    ) -> pd.DataFrame:
        """
        Coerce BASIC SALARY to numeric. Rows that cannot be coerced generate
        CRITICAL issues. Returns DataFrame with salary column as float64.
        """
        original    = df[SALARY_COL].copy()
        coerced     = pd.to_numeric(original, errors="coerce")
        bad_mask    = coerced.isna() & original.notna()
        bad_idx     = df.index[bad_mask].tolist()

        for row_num in bad_idx[:20]:
            raw_val = original.iloc[df.index.get_loc(row_num)]
            critical_errors.append(ValidationIssue(
                issue_id         = self._make_id("SALARY_INVALID", row_num),
                severity         = IssueSeverity.CRITICAL,
                category         = "SALARY",
                message          = (
                    f"Row {row_num}: BASIC SALARY value '{raw_val}' "
                    "cannot be converted to a numeric amount."
                ),
                row_number       = int(row_num),
                column_name      = SALARY_COL,
                suggested_action = (
                    "Remove non-numeric characters (commas, currency symbols, spaces) "
                    "from BASIC SALARY values in the source file."
                ),
            ))

        df = df.copy()
        df[SALARY_COL] = coerced
        return df

    # ── Stage 6: Company population ──────────────────────────────────

    def _check_company_population(
        self,
        df: pd.DataFrame,
        warnings: List[ValidationIssue],
    ) -> None:
        """
        Detect null or empty COMPANYDESC values. Appends WARNING per row.
        Records without company descriptions will appear as blank in the summary.

        Uses pd.isna() in addition to string-based checks for pandas 3.x
        pd.NA compatibility.
        """
        is_null = df[COMPANY_COL].apply(pd.isna)
        is_empty_str = df[COMPANY_COL].astype(str).str.strip().isin(["", "nan", "None", "NaN"])
        mask = is_null | is_empty_str
        bad_idx = df.index[mask].tolist()

        if bad_idx:
            warnings.append(ValidationIssue(
                issue_id         = self._make_id("COMPANY_MISSING", -1),
                severity         = IssueSeverity.WARNING,
                category         = "COMPANY",
                message          = (
                    f"{len(bad_idx)} record(s) have a missing COMPANYDESC value. "
                    "These will appear as blank company entries in the EDB summary."
                ),
                row_number       = -1,
                column_name      = COMPANY_COL,
                suggested_action = (
                    "Populate COMPANYDESC for all records. "
                    "Affected rows: " + ", ".join(str(r) for r in bad_idx[:10])
                    + ("…" if len(bad_idx) > 10 else ".")
                ),
            ))

    # ── Helpers ──────────────────────────────────────────────────────

    @staticmethod
    def _make_id(category: str, row: int, column: str = "") -> str:
        """Produce a deterministic issue ID for deduplication and audit linkage."""
        base = f"{category}::{row}::{column}"
        return f"EDB-{abs(hash(base)) % 100000:05d}"