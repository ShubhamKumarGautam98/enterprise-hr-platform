"""
core/business_logic/mpc_headcount/mpc_allocation_engine.py
────────────────────────────────────────────────────────────
Workforce allocation pivot engine for the MPC Head Count Runtime.

Responsibilities
────────────────
- Apply allocation value column (or 1.0 FTE fallback)
- Generate pivot matrix: Cost Allocation Cost Center × Company
- Append Grand Total column (row-wise sums)
- Append Grand Total row (column-wise sums)
- Sort: data rows alphabetically, Grand Total row last

Output contract
───────────────
Returns a fully reset DataFrame with:
    Cost Allocation Cost Center | Company A | … | Grand Total

The "Cost Allocation Cost Center" column is sourced DIRECTLY from the
MPC file. No synthetic or reconstructed hierarchy labels are generated.
"""

from __future__ import annotations

import pandas as pd

from .constants import (
    ALLOCATION_ROUND_PRECISION,
    FALLBACK_ALLOCATION_VALUE,
    GRAND_TOTAL_LABEL,
)


def build_allocation_pivot(
    df: pd.DataFrame,
    cacc_col: str,
    company_col: str,
    alloc_col: str | None,
) -> pd.DataFrame:
    """
    Generate a finance-grade workforce allocation pivot matrix.

    Parameters
    ----------
    df          : sanitised MPC DataFrame (post-validation)
    cacc_col    : resolved Cost Allocation Cost Center column name
    company_col : resolved Company column name
    alloc_col   : resolved allocation value column name, or None for FTE fallback

    Returns
    -------
    pd.DataFrame
        Allocation pivot with Grand Total column and Grand Total row,
        sorted alphabetically by cost centre (Grand Total last),
        index reset with "Cost Allocation Cost Center" as a plain column.
    """
    # ── Step 1: Filter rows with valid hierarchy label ─────────────────────────
    df = df[df[cacc_col].notna() & (df[cacc_col].str.strip() != "")].copy()

    # ── Step 1b: Exclude companies outside Singapore Head Count scope ──────────
    # Business rule: GFS Global Freight Services (Singapore) Pte. Ltd rows must
    # be removed before pivot generation so they do not contribute to any
    # company column, cost centre total, Grand Total, KPI metrics, or export.
    # Matching is case-insensitive and whitespace-safe; NaN/blank values are
    # coerced to empty string before comparison to prevent runtime failures.
    EXCLUDED_COMPANIES = {
        "gfs global freight services (singapore) pte. ltd"
    }

    df = df[
        ~df[company_col]
            .fillna("")
            .str.strip()
            .str.lower()
            .isin(EXCLUDED_COMPANIES)
    ].copy()

    # ── Step 2: Resolve allocation value ──────────────────────────────────────
    if alloc_col is None:
        df["_allocation_value"] = FALLBACK_ALLOCATION_VALUE
        alloc_col = "_allocation_value"
    else:
        df[alloc_col] = pd.to_numeric(df[alloc_col], errors="coerce").fillna(0.0)

    # ── Step 3: Build pivot ───────────────────────────────────────────────────
    pivot_df = pd.pivot_table(
        df,
        index=cacc_col,
        columns=company_col,
        values=alloc_col,
        aggfunc="sum",
        fill_value=0.0,
    )

    pivot_df.columns.name = None
    pivot_df.index.name   = "Cost Allocation Cost Center"

    # Round for presentation consistency
    pivot_df = pivot_df.round(ALLOCATION_ROUND_PRECISION)

    # ── Step 4: Grand Total column ────────────────────────────────────────────
    company_cols = list(pivot_df.columns)
    pivot_df[GRAND_TOTAL_LABEL] = pivot_df[company_cols].sum(axis=1).round(
        ALLOCATION_ROUND_PRECISION
    )

    # ── Step 5: Grand Total row ───────────────────────────────────────────────
    total_row      = pivot_df[company_cols + [GRAND_TOTAL_LABEL]].sum().round(
        ALLOCATION_ROUND_PRECISION
    )
    total_row.name = GRAND_TOTAL_LABEL
    pivot_df       = pd.concat([pivot_df, total_row.to_frame().T])

    # ── Step 6: Reset index ───────────────────────────────────────────────────
    pivot_df = pivot_df.reset_index()
    pivot_df.rename(columns={"index": "Cost Allocation Cost Center"}, inplace=True)

    # ── Step 7: Sort — data rows alphabetically, Grand Total last ─────────────
    data_rows  = pivot_df[
        pivot_df["Cost Allocation Cost Center"] != GRAND_TOTAL_LABEL
    ].sort_values("Cost Allocation Cost Center")

    total_rows = pivot_df[
        pivot_df["Cost Allocation Cost Center"] == GRAND_TOTAL_LABEL
    ]

    pivot_df = pd.concat([data_rows, total_rows], ignore_index=True)

    return pivot_df