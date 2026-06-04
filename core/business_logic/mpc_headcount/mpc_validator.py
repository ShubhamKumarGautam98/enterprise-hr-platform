"""
core/business_logic/mpc_headcount/mpc_validator.py
────────────────────────────────────────────────────
Validation service for the MPC Head Count Runtime.

Validates:
- Loaded DataFrame is not empty
- Required columns are present (cost_allocation_cost_center, company)
- Detected allocation column presence (with fallback note)

Raises typed exceptions from .exceptions for all failure cases.
Does NOT raise generic ValueError.
"""

from __future__ import annotations

import pandas as pd

from .exceptions import MPCColumnNotFoundError, MPCFileEmptyError


def validate_loaded_dataframe(df: pd.DataFrame) -> None:
    """
    Assert that the loaded DataFrame contains at least one data row.

    Raises
    ------
    MPCFileEmptyError
        If the DataFrame is empty after loading and cleaning.
    """
    if df.empty:
        raise MPCFileEmptyError(
            "MPC file loaded successfully but contains no data rows."
        )


def validate_required_columns(
    df: pd.DataFrame,
    schema: dict[str, str | None],
) -> None:
    """
    Assert that mandatory column aliases resolved to actual columns.

    Required columns
    ────────────────
    - cost_allocation_cost_center  (primary row hierarchy — never synthetic)
    - company                      (pivot column dimension)

    allocation_value is optional: the engine falls back to 1.0 FTE per row
    if it cannot be detected.

    Parameters
    ----------
    df     : the loaded MPC DataFrame
    schema : resolved schema dict from mpc_schema_detector.detect_schema()

    Raises
    ------
    MPCColumnNotFoundError
        If either mandatory column is missing.
    """
    available = list(df.columns)

    if schema["cost_allocation_cost_center"] is None:
        raise MPCColumnNotFoundError(
            "Cost Allocation Cost Center",
            available,
        )

    if schema["company"] is None:
        raise MPCColumnNotFoundError(
            "Company",
            available,
        )


def validate_allocation_rows(df: pd.DataFrame, row_field_col: str) -> None:
    """
    Assert that at least one valid Cost Allocation Cost Center label exists
    after filtering empty/null values.

    Parameters
    ----------
    df            : the loaded MPC DataFrame
    row_field_col : the resolved column name for Cost Allocation Cost Center

    Raises
    ------
    MPCFileEmptyError
        If all Cost Allocation Cost Center values are null or blank.
    """
    non_empty = df[df[row_field_col].notna() & (df[row_field_col].str.strip() != "")]
    if non_empty.empty:
        raise MPCFileEmptyError(
            f"Column '{row_field_col}' exists but contains no non-empty values. "
            "Cannot generate allocation pivot."
        )
