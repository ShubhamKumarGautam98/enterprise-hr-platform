"""
countries/singapore/payroll/adapters/talenox_adapter.py
────────────────────────────────────────────────────────
Enterprise Talenox payroll normalization adapter.

Responsibilities
────────────────
* Detect the real payroll header row inside report-style exports that
  embed metadata rows (report title, print date, blank rows) before the
  actual column headers.
* Reconstruct payroll rows using the detected headers so that downstream
  runtimes always receive properly-keyed dicts.
* Normalize Talenox export column names to canonical snake_case keys.
* Strip empty columns and blank rows produced by sparse provider exports.
* Clean cell values (whitespace, empty-string → None).
* Map well-known Talenox column labels to canonical payroll field names.
* Return a runtime-safe list[dict] for downstream ValidationRuntime,
  StagingRuntime, PreviewRuntime, and WorkflowRuntime.

NOT responsible for
────────────────────
* Business validation
* Payroll calculations
* CPF contribution logic
* Workflow state management
* Preview generation
"""

from __future__ import annotations

import re
from typing import Any

# ─────────────────────────────────────────────────────────────────────────────
# Canonical column map
#
# Keys   → every known Talenox export label (post-basic-normalisation).
# Values → canonical enterprise payroll field name.
#
# Extend this map as new Talenox report variants are encountered.
# ─────────────────────────────────────────────────────────────────────────────
_CANONICAL_MAP: dict[str, str] = {
    # ── Employee identity ────────────────────────────────────────────────────
    "employee_no":                   "employee_id",
    "employee_number":               "employee_id",
    "emp_no":                        "employee_id",
    "emp_id":                        "employee_id",
    "staff_id":                      "employee_id",
    "staff_no":                      "employee_id",
    "employee_name":                 "employee_name",
    "emp_name":                      "employee_name",
    "full_name":                     "employee_name",
    "name":                          "employee_name",
    # ── Organisation ─────────────────────────────────────────────────────────
    "department":                    "department",
    "dept":                          "department",
    "department_name":               "department",
    "cost_centre":                   "cost_centre",
    "cost_center":                   "cost_centre",
    "division":                      "division",
    "team":                          "team",
    "job_title":                     "job_title",
    "designation":                   "job_title",
    "position":                      "job_title",
    # ── Employment metadata ──────────────────────────────────────────────────
    "employment_type":               "employment_type",
    "emp_type":                      "employment_type",
    "contract_type":                 "employment_type",
    "date_joined":                   "date_joined",
    "join_date":                     "date_joined",
    "commencement_date":             "date_joined",
    "date_of_resignation":           "date_of_resignation",
    "resignation_date":              "date_of_resignation",
    "last_day_of_work":              "last_day_of_work",
    "nationality":                   "nationality",
    "nric_fin":                      "nric_fin",
    "nric":                          "nric_fin",
    "fin":                           "nric_fin",
    "passport_no":                   "passport_number",
    # ── Payroll period ───────────────────────────────────────────────────────
    "payroll_cycle":                 "payroll_cycle",
    "payroll_period":                "payroll_cycle",
    "pay_period":                    "payroll_cycle",
    "period":                        "payroll_cycle",
    "pay_date":                      "pay_date",
    "payment_date":                  "pay_date",
    # ── Earnings ─────────────────────────────────────────────────────────────
    "basic_salary":                  "basic_salary",
    "basic_pay":                     "basic_salary",
    "basic":                         "basic_salary",
    "gross_salary":                  "gross_salary",
    "gross_pay":                     "gross_salary",
    "gross":                         "gross_salary",
    "net_salary":                    "net_salary",
    "net_pay":                       "net_salary",
    "net":                           "net_salary",
    "total_earnings":                "total_earnings",
    "total_allowances":              "allowances",
    "allowances":                    "allowances",
    "allowance":                     "allowances",
    "overtime_pay":                  "overtime",
    "ot_pay":                        "overtime",
    "overtime":                      "overtime",
    "bonus":                         "bonus",
    "bonus_pay":                     "bonus",
    "commission":                    "commission",
    "commission_pay":                "commission",
    "transport_allowance":           "transport_allowance",
    "transport":                     "transport_allowance",
    "meal_allowance":                "meal_allowance",
    "meal":                          "meal_allowance",
    "housing_allowance":             "housing_allowance",
    "housing":                       "housing_allowance",
    # ── Deductions ───────────────────────────────────────────────────────────
    "total_deductions":              "deductions",
    "deductions":                    "deductions",
    "no_pay_leave":                  "no_pay_leave",
    "npl":                           "no_pay_leave",
    "unpaid_leave":                  "no_pay_leave",
    # ── CPF ──────────────────────────────────────────────────────────────────
    "employee_cpf":                  "employee_cpf",
    "employee_cpf_contribution":     "employee_cpf",
    "cpf_employee":                  "employee_cpf",
    "employer_cpf":                  "employer_cpf",
    "employer_cpf_contribution":     "employer_cpf",
    "cpf_employer":                  "employer_cpf",
    "cpf_wages":                     "cpf_wages",
    "ordinary_wages":                "cpf_ordinary_wages",
    "ow":                            "cpf_ordinary_wages",
    "additional_wages":              "cpf_additional_wages",
    "aw":                            "cpf_additional_wages",
    "total_cpf":                     "cpf_total",
    "cpf_total":                     "cpf_total",
    # ── IR8A / tax ───────────────────────────────────────────────────────────
    "ir8a":                          "ir8a_amount",
    "ir8a_amount":                   "ir8a_amount",
    "tax_borne_by_employer":         "tax_borne_by_employer",
    # ── Leave balances (informational) ───────────────────────────────────────
    "annual_leave_balance":          "annual_leave_balance",
    "al_balance":                    "annual_leave_balance",
    "sick_leave_balance":            "sick_leave_balance",
    "sl_balance":                    "sick_leave_balance",
    # ── Bank / payment ───────────────────────────────────────────────────────
    "bank_account":                  "bank_account",
    "bank_account_no":               "bank_account",
    "bank_name":                     "bank_name",
    "payment_mode":                  "payment_mode",
    "pay_mode":                      "payment_mode",
}


# ─────────────────────────────────────────────────────────────────────────────
# Header detection markers
#
# Normalised cell values that, when found in any column of a row, indicate
# that the row is the true payroll header row rather than a metadata row.
# Add further markers as new Talenox report layouts are encountered.
# ─────────────────────────────────────────────────────────────────────────────
_HEADER_MARKERS: frozenset[str] = frozenset(
    {
        "emp no",
        "emp name",
        "employee no",
        "employee name",
        "employee number",
        "staff id",
        "staff no",
    }
)


class TalenoxAdapter:
    """
    Payroll normalisation adapter for Talenox provider exports.

    Accepts ``rows: list[dict]`` from UploadRuntime and returns a
    normalised ``list[dict]`` that is schema-stable and runtime-safe.
    """

    provider_name: str = "Talenox"

    # ─────────────────────────────────────────────────────────────────────────
    # PUBLIC API
    # ─────────────────────────────────────────────────────────────────────────

    def normalize(self, rows: list[dict]) -> list[dict]:
        """
        Primary entrypoint.  Delegates to ``normalize_payroll_batch``.

        Parameters
        ----------
        rows:
            Raw payroll rows from UploadRuntime.

        Returns
        -------
        list[dict]
            Normalised, canonical payroll rows.
        """
        return self.normalize_payroll_batch(rows)

    def normalize_payroll_batch(self, rows: list[dict]) -> list[dict]:
        """
        Full normalisation pipeline for a Talenox payroll export batch.

        Supports both clean tabular exports and enterprise report-style
        exports that embed metadata rows before the real payroll headers.

        Steps
        -----
        1. Detect the true payroll header row index.
        2. If the header is not row 0, reconstruct the payroll table using
           the detected header labels (skipping all metadata rows above it).
        3. Build a canonical column mapping from the payroll headers.
        4. Identify and remove empty columns (all-None / all-blank).
        5. For each payroll row:
           a. Skip blank / empty rows.
           b. Clean every cell value.
           c. Remap keys to canonical names.
        6. Return the normalised list[dict].

        Parameters
        ----------
        rows:
            Raw list[dict] from the Talenox export, as delivered by
            UploadRuntime (e.g. parsed from CSV/Excel without pandas).
            Rows may be keyed by real column names (clean CSV) or by
            integer positional indices (report-style Excel export).

        Returns
        -------
        list[dict]
            Canonical payroll rows ready for ValidationRuntime.
        """
        if not rows:
            return []

        # ── Step 1: detect the true payroll header row ────────────────────────
        header_idx: int = self._find_header_row_index(rows)

        # ── Step 2: rebuild the payroll table when metadata rows are present ──
        if header_idx > 0:
            rows = self._reconstruct_rows(rows, header_idx)

        if not rows:
            return []

        # ── Step 3: discover payroll column names ─────────────────────────────
        raw_columns: list[str] = list(rows[0].keys())

        # ── Step 4: build normalised-key → canonical-key mapping ──────────────
        col_map: dict[str, str] = self._build_column_map(raw_columns)

        # ── Step 5: identify empty columns to drop ────────────────────────────
        empty_cols: set[str] = self._find_empty_columns(rows, raw_columns)

        # ── Step 6: normalise each row ────────────────────────────────────────
        normalised: list[dict] = []
        for raw_row in rows:
            if self._is_empty_row(raw_row):
                continue

            canonical_row: dict[str, Any] = {}
            for raw_key, raw_value in raw_row.items():
                # Drop columns identified as entirely empty across the batch.
                if raw_key in empty_cols:
                    continue

                canonical_key = col_map.get(raw_key, self._normalize_column_name(raw_key))
                cleaned_value = self._clean_value(raw_value)
                canonical_row[canonical_key] = cleaned_value

            normalised.append(canonical_row)

        return normalised

    # ─────────────────────────────────────────────────────────────────────────
    # HELPERS
    # ─────────────────────────────────────────────────────────────────────────

    @staticmethod
    def _find_header_row_index(rows: list[dict]) -> int:
        """
        Locate the index of the true payroll header row within a
        report-style export.

        Enterprise Talenox PAY HISTORY and similar report exports embed
        several metadata rows at the top of the file before the actual
        column headers appear.  This method scans each row's *values*
        (not its keys, which may already be positional integers) and
        returns the index of the first row that contains one or more of
        the well-known header marker strings defined in ``_HEADER_MARKERS``.

        Detection logic
        ───────────────
        For each row (in order):
          1. Collect every cell value that is a non-empty string.
          2. Strip and lowercase each value.
          3. If any normalised value appears in ``_HEADER_MARKERS``,
             this row is the payroll header row.

        Fallback
        ────────
        Returns ``0`` if no marker is found, preserving backwards-compatible
        behaviour for clean tabular exports where ``rows[0]`` already holds
        the real headers.

        Parameters
        ----------
        rows:
            Raw list[dict] as delivered by UploadRuntime.

        Returns
        -------
        int
            Zero-based index of the detected payroll header row.
        """
        for idx, row in enumerate(rows):
            for value in row.values():
                if not isinstance(value, str):
                    continue
                normalised_value = value.strip().lower()
                if normalised_value in _HEADER_MARKERS:
                    return idx
        # No marker found — treat row 0 as the header (clean tabular export).
        return 0

    @staticmethod
    def _reconstruct_rows(rows: list[dict], header_idx: int) -> list[dict]:
        """
        Rebuild the payroll table using the header labels found at
        ``header_idx``, discarding all metadata rows above it.

        When UploadRuntime parses an Excel report it typically produces rows
        keyed by positional integers (0, 1, 2, …) because the file has no
        true header row in the conventional sense.  After ``_find_header_row_index``
        identifies which row carries the real column labels, this method:

        1. Extracts the ordered list of column labels from ``rows[header_idx]``
           (values, in column order).
        2. Skips the header row itself and all rows above it.
        3. Re-keys every subsequent row using those labels, producing properly
           named dicts ready for canonical normalisation.

        Columns whose header label is ``None`` or blank are assigned a
        synthetic key of the form ``_col_{n}`` so they can still be caught
        by the empty-column removal step without raising key errors.

        Parameters
        ----------
        rows:
            Full raw list[dict] from UploadRuntime, including metadata rows.
        header_idx:
            Zero-based index of the true payroll header row.

        Returns
        -------
        list[dict]
            Reconstructed payroll rows keyed by real column labels,
            with metadata rows removed.
        """
        header_row = rows[header_idx]
        # Extract column labels in positional order from the header row values.
        raw_labels: list[str] = []
        for pos, value in enumerate(header_row.values()):
            if value is None or (isinstance(value, str) and not value.strip()):
                raw_labels.append(f"_col_{pos}")
            else:
                raw_labels.append(str(value).strip())

        reconstructed: list[dict] = []
        for row in rows[header_idx + 1:]:
            values = [
                row.get(key)
                for key in header_row.keys()
            ]
            rebuilt: dict[str, Any] = {}
            for col_idx, label in enumerate(raw_labels):
                rebuilt[label] = (
                    values[col_idx]
                    if col_idx < len(values)
                    else None
                )
            reconstructed.append(rebuilt)
        return reconstructed


    @staticmethod
    def _normalize_column_name(raw: str) -> str:
        """
        Convert an arbitrary provider column label into a canonical
        snake_case key.

        Rules applied in order
        ──────────────────────
        1. Cast to str and strip surrounding whitespace.
        2. Lowercase.
        3. Replace common separators (space, hyphen, period, slash) with ``_``.
        4. Strip any character that is not alphanumeric or ``_``.
        5. Collapse consecutive underscores into one.
        6. Strip leading / trailing underscores.

        Examples
        ────────
        "Employee No"       → "employee_no"
        "Basic Salary (SGD)"→ "basic_salary_sgd"
        "  Net Pay  "       → "net_pay"
        "CPF (EE)"          → "cpf_ee"
        """
        name = str(raw).strip().lower()
        # Replace common word-separating characters with underscore.
        name = re.sub(r"[\s\-./\\]+", "_", name)
        # Remove characters that are not word chars or underscores.
        name = re.sub(r"[^\w_]", "", name)
        # Collapse duplicate underscores.
        name = re.sub(r"_+", "_", name)
        # Remove leading/trailing underscores.
        name = name.strip("_")
        return name

    @staticmethod
    def _clean_value(value: Any) -> Any:
        """
        Normalise a single cell value.

        * Strings → stripped; empty string → ``None``.
        * Numbers and dates are returned as-is (no aggressive casting).
        * ``None`` is returned as-is.

        Parameters
        ----------
        value:
            Raw cell value from the provider export.

        Returns
        -------
        Any
            Cleaned value, or ``None`` for blank/empty cells.
        """
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            return stripped if stripped else None
        # Preserve ints, floats, date/datetime objects, booleans, etc.
        return value

    @staticmethod
    def _is_empty_row(row: dict) -> bool:
        """
        Return ``True`` when every value in the row is blank or ``None``.

        A row is considered empty when:
        * All values are ``None``, or
        * All values are empty / whitespace-only strings, or
        * Any mix of the above.

        Parameters
        ----------
        row:
            A single raw payroll row.
        """
        for value in row.values():
            if value is None:
                continue
            if isinstance(value, str) and not value.strip():
                continue
            # Found at least one meaningful value.
            return False
        return True

    def _build_column_map(self, raw_columns: list[str]) -> dict[str, str]:
        """
        Build a mapping of raw column name → canonical payroll field name.

        For each raw column:
        1. Compute the normalised snake_case key.
        2. Look up the normalised key in ``_CANONICAL_MAP``.
        3. If found, map raw → canonical; otherwise map raw → normalised.

        This means unmapped columns are still normalised to snake_case
        and preserved in the output row.

        Parameters
        ----------
        raw_columns:
            List of raw column names as they appear in the provider export.

        Returns
        -------
        dict[str, str]
            ``{raw_column_name: canonical_field_name}``
        """
        col_map: dict[str, str] = {}
        for raw in raw_columns:
            if not raw or not str(raw).strip():
                # Empty column header — will be captured by empty-col removal.
                continue
            normalised = self._normalize_column_name(raw)
            canonical = _CANONICAL_MAP.get(normalised, normalised)
            col_map[raw] = canonical
        return col_map

    @staticmethod
    def _find_empty_columns(rows: list[dict], raw_columns: list[str]) -> set[str]:
        """
        Identify columns that are entirely empty across all rows.

        A column is empty when:
        * Its header key is blank/empty, or
        * Every row value for that column is ``None`` or a blank string.

        Parameters
        ----------
        rows:
            Full list of raw payroll rows.
        raw_columns:
            Column names from the provider export header.

        Returns
        -------
        set[str]
            Set of raw column names to be excluded from normalised output.
        """
        empty: set[str] = set()

        for col in raw_columns:
            # Drop columns with empty/blank headers immediately.
            if not col or not str(col).strip():
                empty.add(col)
                continue

            # Check whether every row value for this column is blank.
            all_empty = True
            for row in rows:
                value = row.get(col)
                if value is None:
                    continue
                if isinstance(value, str) and not value.strip():
                    continue
                all_empty = False
                break

            if all_empty:
                empty.add(col)

        return empty