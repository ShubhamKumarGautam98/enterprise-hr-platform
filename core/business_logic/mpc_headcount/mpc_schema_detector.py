"""
core/business_logic/mpc_headcount/mpc_schema_detector.py
──────────────────────────────────────────────────────────
Schema detection service for MPC report files.

Responsibilities
────────────────
- Normalise column name text for alias matching
- Detect true header row position in Excel files with offset headers
- Resolve column aliases to actual DataFrame column names
- Load and sanitise raw Excel bytes into a clean DataFrame

No business logic (pivots, metrics, exports) lives here.
"""

from __future__ import annotations

import re
from io import BytesIO
from typing import Any

import pandas as pd

from .constants import COLUMN_ALIASES, MAX_HEADER_SCAN_ROWS


# ── Text normalisation ─────────────────────────────────────────────────────────

def normalise(text: Any) -> str:
    """Lowercase, strip, and collapse internal whitespace."""
    return re.sub(r"\s+", " ", str(text).strip().lower())


# ── Column alias resolution ────────────────────────────────────────────────────

def find_column(df: pd.DataFrame, alias_key: str) -> str | None:
    """
    Return the first DataFrame column whose normalised name matches
    any registered alias for the given key.

    Resolution order
    ────────────────
    1. Exact normalised match against the alias list.
    2. Substring match (alias contained within column name).

    Parameters
    ----------
    df        : DataFrame to search
    alias_key : one of the keys defined in COLUMN_ALIASES

    Returns
    -------
    str | None — matched column name, or None if not found
    """
    # ── Allocation column priority resolution ─────────────────────────────────
    # The MPC file contains both "FTE" and "FTE Adjusted Percentage" columns.
    # Standard alias matching resolves "FTE" first (shorter alias wins the race),
    # producing integer employee counts instead of allocation-weighted values.
    # This block enforces explicit priority order before alias matching runs,
    # ensuring percentage-based columns are always preferred over raw FTE counts.
    if alias_key == "allocation_value":
        preferred_columns = [
            "FTE Adjusted Percentage",
            "Percentage",
        ]
        for preferred in preferred_columns:
            for col in df.columns:
                if normalise(col) == normalise(preferred):
                    return col

    aliases = [normalise(a) for a in COLUMN_ALIASES[alias_key]]

    # 1. Exact match
    for col in df.columns:
        if normalise(col) in aliases:
            return col

    # 2. Substring match
    for col in df.columns:
        nc = normalise(col)
        if any(a in nc for a in aliases):
            return col

    return None


# ── Header row detection ───────────────────────────────────────────────────────

def detect_header_row(file_bytes: bytes, max_scan: int = MAX_HEADER_SCAN_ROWS) -> int:
    """
    Scan the first `max_scan` rows to find the true header row.

    Heuristic: the row with the highest combined score of
    non-null cells and cells that contain at least one letter.
    This correctly handles MPC files where metadata rows appear
    above the actual column header.

    Parameters
    ----------
    file_bytes : raw Excel file bytes
    max_scan   : number of rows to inspect (default: MAX_HEADER_SCAN_ROWS)

    Returns
    -------
    int — zero-based row index of the detected header
    """
    try:
        raw = pd.read_excel(BytesIO(file_bytes), header=None, nrows=max_scan, dtype=str)
    except Exception:
        return 0

    best_row, best_score = 0, -1
    for i, row in raw.iterrows():
        non_null    = row.notna().sum()
        has_letters = sum(1 for v in row if re.search(r"[a-zA-Z]", str(v)))
        score = non_null + has_letters
        if score > best_score:
            best_score = score
            best_row   = int(str(i))

    return best_row


# ── File loader ────────────────────────────────────────────────────────────────

def load_mpc_file(file_obj: Any) -> pd.DataFrame:
    """
    Robustly load an Excel MPC file into a clean DataFrame.

    Processing steps
    ────────────────
    1. Read raw bytes and auto-detect header row position.
    2. Parse Excel with the correct header offset.
    3. Strip column name whitespace.
    4. Drop unnamed columns (openpyxl artefacts from merged headers).
    5. Drop fully-null rows and columns.
    6. Strip string cell values.

    Parameters
    ----------
    file_obj : file-like object with a .read() method

    Returns
    -------
    pd.DataFrame — sanitised MPC data ready for validation and processing
    """
    raw_bytes  = file_obj.read()
    header_row = detect_header_row(raw_bytes)

    df = pd.read_excel(BytesIO(raw_bytes), header=header_row, dtype=str)

    # Normalise column names
    df.columns = [str(c).strip() for c in df.columns]

    # Drop unnamed columns (artefacts from merged Excel headers)
    df = df.loc[:, ~df.columns.str.match(r"^Unnamed")]

    # Drop fully null rows and columns
    df = df.dropna(how="all").dropna(axis=1, how="all")

    # Strip string values
    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].str.strip()

    df.reset_index(drop=True, inplace=True)
    return df


# ── Detected schema result ─────────────────────────────────────────────────────

def detect_schema(df: pd.DataFrame) -> dict[str, str | None]:
    """
    Resolve all required MPC column aliases to their actual DataFrame
    column names.

    Returns
    -------
    dict with keys:
        "cost_allocation_cost_center" → str | None
        "company"                     → str | None
        "allocation_value"            → str | None
    """
    return {
        "cost_allocation_cost_center": find_column(df, "cost_allocation_cost_center"),
        "company":                     find_column(df, "company"),
        "allocation_value":            find_column(df, "allocation_value"),
    }