"""
core/business_logic/mpc_headcount/models.py
─────────────────────────────────────────────
Typed data models for the MPC Head Count Runtime.

MPCHeadCountResult is the single output contract of the processor.
All UI and downstream consumers interact via this model.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd


@dataclass
class MPCMetrics:
    """
    Workforce analytics summary produced after pivot generation.

    Attributes
    ----------
    total_headcount : float
        Grand total allocation value across all companies and cost centres.
    num_companies : int
        Number of distinct company columns in the pivot matrix.
    num_rows : int
        Number of Cost Allocation Cost Center rows (excludes Grand Total row).
    """

    total_headcount: float = 0.0
    num_companies: int = 0
    num_rows: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "total_headcount": self.total_headcount,
            "num_companies":   self.num_companies,
            "num_rows":        self.num_rows,
        }


@dataclass
class MPCHeadCountResult:
    """
    Full runtime output of the MPC Head Count processor.

    Attributes
    ----------
    pivot_df : pd.DataFrame
        Finance-grade workforce allocation matrix:
        Cost Allocation Cost Center | Company A | … | Grand Total

    excel_bytes : bytes
        Corporate-styled Excel workbook (.xlsx) ready for download.

    metrics : MPCMetrics
        Workforce analytics KPI summary.
    """

    pivot_df:    pd.DataFrame = field(default_factory=pd.DataFrame)
    excel_bytes: bytes        = field(default_factory=bytes)
    metrics:     MPCMetrics   = field(default_factory=MPCMetrics)
