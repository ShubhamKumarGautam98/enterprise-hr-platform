"""
headcount_analytics.py
──────────────────────
Generates KPI metrics from the reconciled headcount dataset.

Responsibilities:
- Total Employees
- Employees Mapped
- Missing Org Group count
- Mapping Percentage
- Total Headcount
- Operating Group distribution
"""

from __future__ import annotations

import logging

import pandas as pd

from .constants import MISSING_ORG_LABEL
from .models import HeadcountMetrics

logger = logging.getLogger(__name__)


def calculate_metrics(reconciled_df: pd.DataFrame) -> HeadcountMetrics:
    """
    Derive KPI metrics from the reconciled employee-level DataFrame.

    Parameters
    ----------
    reconciled_df : output of headcount_mapper.build_reconciliation()

    Returns
    -------
    HeadcountMetrics dataclass instance
    """
    if reconciled_df is None or reconciled_df.empty:
        logger.warning("Analytics called with empty reconciled dataset.")
        return HeadcountMetrics()

    total: int = len(reconciled_df)

    mapped_mask = reconciled_df["operating_group"] != MISSING_ORG_LABEL
    employees_mapped: int = int(mapped_mask.sum())
    missing_org_group: int = total - employees_mapped

    mapping_pct: float = (employees_mapped / total * 100) if total > 0 else 0.0

    og_distribution: dict[str, int] = (
        reconciled_df[mapped_mask]["operating_group"]
        .value_counts()
        .to_dict()
    )

    metrics = HeadcountMetrics(
        total_employees=total,
        employees_mapped=employees_mapped,
        missing_org_group=missing_org_group,
        mapping_percentage=round(mapping_pct, 2),
        total_headcount=total,
        operating_group_distribution=og_distribution,
    )

    logger.info(
        "KPIs → total=%d | mapped=%d | missing=%d | mapping_pct=%.1f%%",
        total,
        employees_mapped,
        missing_org_group,
        mapping_pct,
    )
    return metrics


def build_analytics_df(metrics: HeadcountMetrics) -> pd.DataFrame:
    """
    Convert HeadcountMetrics into a flat DataFrame suitable for
    writing to an Excel analytics sheet.
    """
    kpi_rows = [
        ("Total Employees", metrics.total_employees, "Records from Payroll Report"),
        ("Employees Mapped", metrics.employees_mapped, "Matched to Operating Group"),
        ("Missing Org Group", metrics.missing_org_group, "No MPC match — Unassigned"),
        ("Mapping Percentage", f"{metrics.mapping_percentage:.1f}%", "% of payroll mapped to MPC"),
        ("Total Headcount", metrics.total_headcount, "Verified headcount total"),
    ]

    kpi_df = pd.DataFrame(kpi_rows, columns=["Metric", "Value", "Description"])

    og_rows = [
        (og, count) for og, count in sorted(
            metrics.operating_group_distribution.items(), key=lambda x: -x[1]
        )
    ]
    og_df = pd.DataFrame(og_rows, columns=["Operating Group", "Headcount"])

    # Return as a merged analytics frame (KPIs on top, OG distribution below)
    spacer = pd.DataFrame([["", "", ""]], columns=kpi_df.columns)
    header = pd.DataFrame(
        [["Operating Group Distribution", "", ""]],
        columns=kpi_df.columns,
    )
    og_padded = og_df.rename(
        columns={"Operating Group": "Metric", "Headcount": "Value"}
    ).assign(Description="")

    analytics_df = pd.concat(
        [kpi_df, spacer, header, og_padded], ignore_index=True
    )
    return analytics_df
