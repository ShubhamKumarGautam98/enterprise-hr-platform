"""
headcount_validator.py
──────────────────────
Validates and standardises Payroll and MPC input DataFrames.

Responsibilities:
- Validate required columns (with alias resolution)
- Detect empty files
- Detect duplicate employee IDs
- Clean missing values
- Standardise column names to canonical form
"""

from __future__ import annotations

import logging
from typing import Dict, List

import pandas as pd

from .constants import (
    MPC_COLUMN_ALIASES,
    MPC_REQUIRED_COLUMNS,
    PAYROLL_COLUMN_ALIASES,
    PAYROLL_REQUIRED_COLUMNS,
)
from .exceptions import HeadcountValidationError
from .models import HeadcountValidationResult

logger = logging.getLogger(__name__)


# ── Internal helpers ──────────────────────────────────────────────────────────


def _normalise_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Strip whitespace and lowercase all column headers."""
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    return df


def _apply_aliases(df: pd.DataFrame, alias_map: Dict[str, str]) -> pd.DataFrame:
    """Rename columns that match known aliases to their canonical names."""
    rename = {col: alias_map[col] for col in df.columns if col in alias_map}
    if rename:
        logger.debug("Renaming columns via alias map: %s", rename)
    return df.rename(columns=rename)


def _check_required_columns(
    df: pd.DataFrame,
    required: List[str],
    file_label: str,
) -> List[str]:
    """Return a list of error messages for any missing required columns."""
    missing = [c for c in required if c not in df.columns]
    if missing:
        return [
            f"{file_label}: missing required column(s): {', '.join(missing)}. "
            f"Found columns: {list(df.columns)}"
        ]
    return []


def _check_empty(df: pd.DataFrame, file_label: str) -> List[str]:
    if df.empty:
        return [f"{file_label}: file contains no data rows."]
    return []


def _check_duplicate_ids(
    df: pd.DataFrame,
    id_col: str,
    file_label: str,
) -> List[str]:
    """Warn (not error) about duplicate employee IDs."""
    if id_col not in df.columns:
        return []
    dupes = df[id_col].duplicated(keep=False)
    n_dupes = int(dupes.sum())
    if n_dupes:
        dupe_ids = df.loc[dupes, id_col].unique()[:5].tolist()
        return [
            f"{file_label}: {n_dupes} duplicate employee ID row(s) detected "
            f"(sample: {dupe_ids}). Duplicates will be retained."
        ]
    return []


def _clean_employee_ids(df: pd.DataFrame, id_col: str = "employee_id") -> pd.DataFrame:
    """
    Standardise employee IDs:
    - Convert to string
    - Strip leading/trailing whitespace
    - Uppercase
    - Drop rows where ID is null / empty after cleaning

    LEGACY BEHAVIOUR — leading-zero preservation
    ────────────────────────────────────────────
    The approved legacy engine treated employee IDs as zero-padded strings.
    000045 ≠ 45.  When Excel stores an ID column as a number (dtype int/float),
    pandas reads it as 45.0; a plain .astype(str) then produces "45", which
    will never match the payroll string "000045" on the join key.

    Fix: detect purely numeric ID values and zero-pad them to six digits,
    matching the canonical format used in the legacy Payroll Report.
    This is the smallest possible change that restores legacy join behaviour
    without altering any business rule or KPI logic.
    """
    df = df.copy()
    if id_col not in df.columns:
        return df

    raw = df[id_col].astype(str).str.strip()

    # ── LEGACY ZERO-PADDING ──────────────────────────────────────────────────
    # If every non-null, non-empty value in the column is purely numeric
    # (i.e. the column came from Excel as integer/float), zero-pad each value
    # to six characters so that 45 → "000045", matching the payroll format.
    non_empty = raw[raw.notna() & (raw != "") & (raw.str.upper() != "NAN") & (raw.str.upper() != "NONE")]
    if non_empty.str.match(r"^\d+(\.\d+)?$").all() and len(non_empty) > 0:
        logger.info(
            "Employee ID column appears numeric; zero-padding to 6 digits to "
            "preserve leading zeros (legacy behaviour)."
        )
        raw = raw.apply(
            lambda v: str(int(float(v))).zfill(6)
            if (v not in ("", "nan", "NaN", "NAN", "none", "NONE", "None"))
            else v
        )

    df[id_col] = (
        raw
        .str.upper()
        .replace({"NAN": pd.NA, "NONE": pd.NA, "": pd.NA})
    )
    before = len(df)
    df = df.dropna(subset=[id_col])
    dropped = before - len(df)
    if dropped:
        logger.warning("Dropped %d row(s) with null employee IDs.", dropped)
    return df


def _clean_text_columns(df: pd.DataFrame, columns: List[str]) -> pd.DataFrame:
    """Strip whitespace from text columns that exist in the DataFrame."""
    df = df.copy()
    for col in columns:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()
    return df


# ── Public API ────────────────────────────────────────────────────────────────


def validate_payroll(df: pd.DataFrame) -> HeadcountValidationResult:
    """
    Validate and clean the Payroll Report DataFrame.

    Returns a HeadcountValidationResult. Raises HeadcountValidationError
    only on fatal structural issues (missing required columns or empty file).
    """
    label = "Payroll"
    errors: List[str] = []
    warnings: List[str] = []

    # Step 1 – normalise headers
    df = _normalise_column_names(df)
    df = _apply_aliases(df, PAYROLL_COLUMN_ALIASES)

    # Step 2 – check empty
    errors += _check_empty(df, label)

    # Step 3 – check required columns
    errors += _check_required_columns(df, PAYROLL_REQUIRED_COLUMNS, label)

    if errors:
        raise HeadcountValidationError(label, errors)

    # Step 4 – clean
    df = _clean_employee_ids(df)
    df = _clean_text_columns(df, ["employee_name"])

    # Step 5 – duplicate check (warning only)
    warnings += _check_duplicate_ids(df, "employee_id", label)

    result = HeadcountValidationResult(
        is_valid=True,
        file_label=label,
        row_count=len(df),
        column_names=list(df.columns),
        errors=errors,
        warnings=warnings,
        cleaned_df=df,
    )
    logger.info(
        "Payroll validation passed: %d rows, warnings=%d", result.row_count, len(warnings)
    )
    return result


def validate_mpc(df: pd.DataFrame) -> HeadcountValidationResult:
    """
    Validate and clean the MPC Report DataFrame.

    Returns a HeadcountValidationResult. Raises HeadcountValidationError
    only on fatal structural issues.
    """
    label = "MPC"
    errors: List[str] = []
    warnings: List[str] = []

    # Step 1 – normalise headers
    df = _normalise_column_names(df)
    df = _apply_aliases(df, MPC_COLUMN_ALIASES)

    # Step 2 – check empty
    errors += _check_empty(df, label)

    # Step 3 – check required columns
    errors += _check_required_columns(df, MPC_REQUIRED_COLUMNS, label)

    if errors:
        raise HeadcountValidationError(label, errors)

    # Step 4 – clean
    df = _clean_employee_ids(df)
    df = _clean_text_columns(df, ["operating_group"])

    # Step 5 – duplicate check (warning only)
    warnings += _check_duplicate_ids(df, "employee_id", label)

    result = HeadcountValidationResult(
        is_valid=True,
        file_label=label,
        row_count=len(df),
        column_names=list(df.columns),
        errors=errors,
        warnings=warnings,
        cleaned_df=df,
    )
    logger.info(
        "MPC validation passed: %d rows, warnings=%d", result.row_count, len(warnings)
    )
    return result