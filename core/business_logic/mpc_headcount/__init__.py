"""
core/business_logic/mpc_headcount/__init__.py
──────────────────────────────────────────────
Enterprise public API for the MPC Head Count Runtime.

Usage
─────
    from core.business_logic.mpc_headcount import generate_mpc_headcount_report

    result = generate_mpc_headcount_report(mpc_file)
    # result.pivot_df      — allocation matrix DataFrame
    # result.excel_bytes   — .xlsx workbook bytes
    # result.metrics       — MPCMetrics KPI summary

This is the ONLY import consumers (pages, tests, external modules) should use.
Internal modules (processor, engine, exporter, etc.) are implementation detail.
"""

from __future__ import annotations

from .models import MPCHeadCountResult, MPCMetrics
from .mpc_processor import process_mpc_headcount


def generate_mpc_headcount_report(file_obj) -> MPCHeadCountResult:
    """
    Generate a finance-grade workforce allocation pivot matrix from an MPC file.

    Parameters
    ----------
    file_obj : file-like object
        Uploaded MPC report (.xlsx).

    Returns
    -------
    MPCHeadCountResult
        .pivot_df    — Cost Allocation Cost Center × Company allocation matrix
        .excel_bytes — Corporate-styled Excel workbook ready for download
        .metrics     — Workforce KPI summary (total_headcount, num_companies, num_rows)

    Raises
    ------
    MPCFileEmptyError        — file has no usable data rows
    MPCColumnNotFoundError   — required column cannot be detected
    MPCExportError           — Excel workbook generation failed
    """
    return process_mpc_headcount(file_obj)


__all__ = [
    "generate_mpc_headcount_report",
    "MPCHeadCountResult",
    "MPCMetrics",
]
