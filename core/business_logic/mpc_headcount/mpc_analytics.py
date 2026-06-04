"""
core/business_logic/mpc_headcount/mpc_analytics.py
────────────────────────────────────────────────────
Workforce analytics service for the MPC Head Count Runtime.

Derives KPI metrics from the completed pivot matrix.
No IO, no side effects — pure DataFrame → MPCMetrics transform.
"""

from __future__ import annotations

import pandas as pd

from .constants import GRAND_TOTAL_LABEL
from .models import MPCMetrics


def compute_metrics(pivot_df: pd.DataFrame) -> MPCMetrics:
    """
    Derive workforce analytics KPIs from the completed allocation pivot.

    Parameters
    ----------
    pivot_df : pd.DataFrame
        Output of mpc_allocation_engine.build_allocation_pivot().
        Must contain "Cost Allocation Cost Center" and "Grand Total" columns.

    Returns
    -------
    MPCMetrics
        total_headcount : grand total allocation value
        num_companies   : number of distinct company columns (excludes Grand Total)
        num_rows        : number of cost centre rows (excludes Grand Total row)
    """
    # ── Total headcount — Grand Total row, Grand Total column ─────────────────
    gt_mask = pivot_df["Cost Allocation Cost Center"] == GRAND_TOTAL_LABEL

    if gt_mask.any() and GRAND_TOTAL_LABEL in pivot_df.columns:
        grand_total_val = float(pivot_df.loc[gt_mask, GRAND_TOTAL_LABEL].values[0])
    else:
        grand_total_val = float(pivot_df[GRAND_TOTAL_LABEL].sum())

    # ── Company columns — all columns except Cost Allocation Cost Center & Grand Total ──
    excluded = {"Cost Allocation Cost Center", GRAND_TOTAL_LABEL}
    company_cols = [c for c in pivot_df.columns if c not in excluded]

    # ── Row count — excludes Grand Total row ─────────────────────────────────
    num_rows = int((~gt_mask).sum())

    return MPCMetrics(
        total_headcount=round(grand_total_val, 2),
        num_companies=len(company_cols),
        num_rows=num_rows,
    )
