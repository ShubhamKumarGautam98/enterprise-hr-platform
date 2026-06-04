"""
core/business_logic/e_banking/ebanking_parser.py
──────────────────────────────────────────────────
PAYHISTORY worksheet parsing.

Responsibilities
────────────────
- Detect the header row containing EMP NAME, TERMINATION DATE, NETT WAGES.
- Detect the payroll period (YYYYMM) from sheet name or cell values.
- Resolve required column indices from detected headers.
- Return a typed EBankingParseMetadata model.

This module does NOT perform calculations, classifications, or I/O beyond
reading the openpyxl worksheet passed in from the processor.
"""

from __future__ import annotations

import re

from openpyxl.worksheet.worksheet import Worksheet

from .constants import HEADER_ALIASES, NET_WAGES_COMPONENTS
from .exceptions import (
    EBankingColumnMissingError,
    EBankingComponentMissingError,
    EBankingHeaderNotFoundError,
)
from .models import EBankingParseMetadata


# ─── Normalization ────────────────────────────────────────────────────────────

def normalize(value: object) -> str:
    """Uppercase-strip a cell value for alias matching."""
    return str(value or "").strip().upper()


# ─── Low-level Utilities ──────────────────────────────────────────────────────

def is_blank(value: object) -> bool:
    """Return True if the value is None or whitespace-only."""
    return value is None or str(value).strip() == ""


def safe_num(value: object) -> float:
    """Coerce a cell value to float, returning 0 on failure."""
    if value is None:
        return 0.0
    try:
        return float(str(value).replace(",", "").strip())
    except ValueError:
        return 0.0


# ─── Header Detection ────────────────────────────────────────────────────────

def find_header_row(ws: Worksheet, max_scan_rows: int = 25) -> int | None:
    """
    Scan the worksheet and return the 1-based row index of the payroll header row.

    The header row must contain all three of:
      - A NETT WAGES alias
      - A TERMINATION DATE alias
      - An EMP NAME alias

    Returns None if no qualifying row is found within max_scan_rows.
    """
    nett_aliases  = set(HEADER_ALIASES["nett"])
    term_aliases  = set(HEADER_ALIASES["termination"])
    name_aliases  = set(HEADER_ALIASES["name"])

    for row in range(1, min(ws.max_row, max_scan_rows) + 1):
        values = {
            normalize(ws.cell(row, col).value)
            for col in range(1, ws.max_column + 1)
        }
        has_nett = bool(values & nett_aliases)
        has_term = bool(values & term_aliases)
        has_name = bool(values & name_aliases)
        if has_nett and has_term and has_name:
            return row

    return None


# ─── Column Resolution ────────────────────────────────────────────────────────

def _find_column(headers: dict[str, int], aliases: list[str]) -> int | None:
    """Return the column index for the first matching alias, or None."""
    for alias in aliases:
        if alias in headers:
            return headers[alias]
    return None


# ─── Period Detection ─────────────────────────────────────────────────────────

def detect_period(ws: Worksheet, sheet_name: str) -> str:
    """
    Derive the payroll period (YYYYMM) from:
      1. An exact 6-digit sheet name (e.g. "202504").
      2. A cell value matching the pattern 20YYMM within the first 10 rows/cols.
      3. Falls back to "YYYYMM" placeholder.
    """
    if re.fullmatch(r"\d{6}", str(sheet_name)):
        return str(sheet_name)

    for row in range(1, min(ws.max_row, 10) + 1):
        for col in range(1, min(ws.max_column, 10) + 1):
            value = ws.cell(row, col).value
            match = re.search(r"\b(20\d{4})\b", str(value or ""))
            if match:
                return match.group(1)

    return "YYYYMM"


# ─── Public API ───────────────────────────────────────────────────────────────

def parse_payhistory(ws: Worksheet, sheet_name: str) -> EBankingParseMetadata:
    """
    Parse a PAYHISTORY worksheet and return structured metadata.

    Parameters
    ----------
    ws : openpyxl Worksheet
        The active source worksheet from the uploaded workbook.
    sheet_name : str
        Name of the sheet (used for period detection).

    Returns
    -------
    EBankingParseMetadata

    Raises
    ------
    EBankingHeaderNotFoundError
        If the header row cannot be located.
    EBankingColumnMissingError
        If required identity columns are missing.
    EBankingComponentMissingError
        If no salary component columns are found.
    """
    # ── 1. Locate header row ─────────────────────────────────────
    header_row = find_header_row(ws)
    if header_row is None:
        raise EBankingHeaderNotFoundError(
            "Could not find EMP NAME, TERMINATION DATE, and NETT WAGES headers "
            f"in the first 25 rows of sheet '{sheet_name}'."
        )

    # ── 2. Build normalised header → column index map ────────────
    headers: dict[str, int] = {
        normalize(ws.cell(header_row, col).value): col
        for col in range(1, ws.max_column + 1)
        if ws.cell(header_row, col).value is not None
    }

    # ── 3. Resolve required identity columns ─────────────────────
    nett_col    = _find_column(headers, HEADER_ALIASES["nett"])
    name_col    = _find_column(headers, HEADER_ALIASES["name"])
    company_col = _find_column(headers, HEADER_ALIASES["company"])

    missing = []
    if nett_col is None:
        missing.append("NETT WAGES")
    if name_col is None:
        missing.append("EMP NAME")
    if company_col is None:
        missing.append("COMPANYDESC")

    if missing:
        raise EBankingColumnMissingError(
            f"Required columns not found: {', '.join(missing)}."
        )

    # ── 4. Resolve salary component columns ─────────────────────
    component_cols = [headers[col] for col in NET_WAGES_COMPONENTS if col in headers]
    if not component_cols:
        raise EBankingComponentMissingError(
            "Could not find any configured salary component columns. "
            "Net Wages cannot be calculated."
        )

    # ── 5. Detect period ─────────────────────────────────────────
    period = detect_period(ws, sheet_name)

    return EBankingParseMetadata(
        sheet_name=sheet_name,
        header_row=header_row,
        nett_col=nett_col,
        name_col=name_col,
        company_col=company_col,
        component_cols=component_cols,
        period=period,
    )
