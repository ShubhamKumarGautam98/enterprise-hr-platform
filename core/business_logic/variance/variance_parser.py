"""
core/business_logic/variance/variance_parser.py
─────────────────────────────────────────────────
Variance workbook parsing and normalization runtime.

Responsibilities
────────────────
- Parse uploaded Excel workbook (bytes or BytesIO)
- Identify company blocks via SHORT(FULL) header detection
- Skip metadata rows (ALL, Description, Print Date, etc.)
- Detect payroll data rows by column-position numeric values
- Consolidate duplicate pay-component items per company
- Handle single-entity fallback (files without SHORT(FULL) headers)
- Normalize into a clean {company_name: [row_dicts]} structure

Returns
───────
dict[str, list[dict]]
    {
        "COBALT (COBALT FASHION LTD)": [
            {"Item": "BASIC SALARY", "April": 12000.0, "May": 12500.0, "Variance": 500.0},
            ...
        ],
        ...
    }

NO Streamlit. NO UI. NO side effects.
"""

from __future__ import annotations

import io
from typing import Any

import pandas as pd


# ════════════════════════════════════════════════════════════════════
# CONSTANTS
# ════════════════════════════════════════════════════════════════════

# Rows whose first cell exactly matches these strings are metadata
_SKIP_EXACT: set[str] = {"ALL", "Description", "Month : Full Month"}

# Rows whose first cell contains any of these substrings are metadata
_SKIP_CONTAINS: tuple[str, ...] = (
    "PAYMENT VARIANCE",
    "Query :",
    "Print Date",
    "Month :",
)

# Column positions in the raw Excel sheet (0-indexed)
_COL_DESCRIPTION = 0
_COL_APRIL       = 4
_COL_MAY         = 5
_COL_VARIANCE    = 6


# ════════════════════════════════════════════════════════════════════
# PARSER
# ════════════════════════════════════════════════════════════════════

class VarianceParser:
    """
    Stateless workbook parser.

    Usage
    -----
    parser = VarianceParser()
    normalized = parser.parse(file_bytes)
    """

    # ────────────────────────────────────────────────────────────────
    # PUBLIC API
    # ────────────────────────────────────────────────────────────────

    def parse(self, source: bytes | io.BytesIO) -> dict[str, list[dict]]:
        """
        Parse a variance Excel workbook and return normalized company data.

        Parameters
        ----------
        source : bytes or BytesIO
            Raw Excel file content.

        Returns
        -------
        dict[str, list[dict]]
            Normalized {company_name: [row_dicts]} mapping.
            Empty dict if no companies or data rows are detected.
        """
        if isinstance(source, bytes):
            source = io.BytesIO(source)

        raw = pd.read_excel(source, sheet_name=0, header=None)
        companies = self._extract_companies(raw)

        if not companies:
            companies = self._single_entity_fallback(raw)

        return self._consolidate_duplicates(companies)

    # ────────────────────────────────────────────────────────────────
    # MULTI-ENTITY EXTRACTION
    # ────────────────────────────────────────────────────────────────

    def _extract_companies(
        self, raw: pd.DataFrame
    ) -> list[tuple[str, list[dict]]]:
        """
        Extract company blocks separated by SHORT(FULL NAME) headers.

        A company header row is identified by:
        - Non-empty first cell
        - Not a metadata row
        - Contains parentheses: SHORT (FULL LEGAL NAME)
        - Prefix before '(' is uppercase, ≤ 2 words, ≤ 12 chars
        - Column 4 is not numeric (it's the header row, not a data row)
        """
        companies: list[tuple[str, list[dict]]] = []
        current_company: str | None = None
        current_rows: list[dict] = []

        for _, row in raw.iterrows():
            cell0 = self._cell_str(row, _COL_DESCRIPTION)
            val4  = self._cell_num(row, _COL_APRIL)
            val5  = self._cell_num(row, _COL_MAY)
            val6  = self._cell_num(row, _COL_VARIANCE)

            if not cell0:
                continue

            if self._is_company_header(cell0, val4):
                if current_company:
                    companies.append((current_company, current_rows))
                current_company = cell0
                current_rows = []
                continue

            if current_company and cell0 and val4 is not None:
                current_rows.append(self._make_row(cell0, val4, val5, val6))

        if current_company:
            companies.append((current_company, current_rows))

        return companies

    # ────────────────────────────────────────────────────────────────
    # SINGLE-ENTITY FALLBACK
    # ────────────────────────────────────────────────────────────────

    def _single_entity_fallback(
        self, raw: pd.DataFrame
    ) -> list[tuple[str, list[dict]]]:
        """
        Handle files that contain a single entity without a SHORT(FULL) header.

        The first non-metadata, non-numeric text cell is treated as the
        legal entity name. An abbreviated short code is auto-generated.
        """
        legal_name = ""
        data_rows: list[dict] = []

        for _, row in raw.iterrows():
            cell0 = self._cell_str(row, _COL_DESCRIPTION)
            val4  = self._cell_num(row, _COL_APRIL)
            val5  = self._cell_num(row, _COL_MAY)
            val6  = self._cell_num(row, _COL_VARIANCE)

            if not cell0:
                continue

            if not legal_name and val4 is None and not self._is_metadata(cell0):
                legal_name = cell0
                continue

            if legal_name and val4 is not None:
                data_rows.append(self._make_row(cell0, val4, val5, val6))

        if not legal_name:
            return []

        short = "".join(
            w[0] for w in legal_name.split() if w and w[0].isupper()
        )[:8]
        company_key = f"{short} ({legal_name})"
        return [(company_key, data_rows)]

    # ────────────────────────────────────────────────────────────────
    # DUPLICATE CONSOLIDATION
    # ────────────────────────────────────────────────────────────────

    def _consolidate_duplicates(
        self, companies: list[tuple[str, list[dict]]]
    ) -> dict[str, list[dict]]:
        """
        Merge duplicate pay-component entries within each company.

        When the same Item appears more than once (e.g. split data rows),
        numeric values are summed. Preserves original insertion order.
        """
        result: dict[str, list[dict]] = {}

        for company, rows in companies:
            seen: dict[str, dict] = {}
            ordered: list[dict] = []

            for r in rows:
                key = r["Item"]
                if key in seen:
                    seen[key]["April"]    += r["April"]
                    seen[key]["May"]      += r["May"]
                    seen[key]["Variance"] += r["Variance"]
                else:
                    entry = dict(r)
                    seen[key] = entry
                    ordered.append(entry)

            result[company] = ordered

        return result

    # ────────────────────────────────────────────────────────────────
    # HELPERS
    # ────────────────────────────────────────────────────────────────

    @staticmethod
    def _cell_str(row: pd.Series, col: int) -> str:
        val = row.get(col)
        return str(val).strip() if pd.notna(val) else ""

    @staticmethod
    def _cell_num(row: pd.Series, col: int) -> float | None:
        val = row.get(col)
        if pd.notna(val) and isinstance(val, (int, float)):
            return float(val)
        return None

    @staticmethod
    def _make_row(
        item: str,
        april: float,
        may: float | None,
        variance: float | None,
    ) -> dict:
        return {
            "Item":     item.strip(),
            "April":    april,
            "May":      may if may is not None else 0.0,
            "Variance": variance if variance is not None else 0.0,
        }

    @staticmethod
    def _is_metadata(cell: str) -> bool:
        return cell in _SKIP_EXACT or any(s in cell for s in _SKIP_CONTAINS)

    @classmethod
    def _is_company_header(cls, cell: str, val4: float | None) -> bool:
        """
        Detect a SHORT(FULL LEGAL NAME) company header row.

        Rules:
        - col4 must NOT be numeric (header rows have no numeric data)
        - Must not be a metadata row
        - Must contain balanced parentheses
        - Prefix before '(' must be all-uppercase, ≤ 2 words, ≤ 12 chars
        """
        if val4 is not None:
            return False
        if cls._is_metadata(cell):
            return False
        first = cell.find("(")
        last  = cell.rfind(")")
        if first <= 0 or last <= first:
            return False
        prefix = cell[:first].strip()
        return prefix.isupper() and len(prefix.split()) <= 2 and len(prefix) <= 12
