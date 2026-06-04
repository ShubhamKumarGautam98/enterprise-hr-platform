"""
core/business_logic/mpc_headcount/mpc_processor.py
────────────────────────────────────────────────────
Orchestration layer for the MPC Head Count Runtime.

Runtime flow
────────────
1. Schema Detector  — load file, detect header, resolve column aliases
2. Validator        — assert non-empty data, required columns present
3. Allocation Engine— build pivot matrix with Grand Total
4. Analytics        — derive workforce KPI metrics
5. Exporter         — render corporate Excel workbook

The processor is the ONLY entry point for business logic.
All modules above are invoked through here — never called directly by UI.
"""

from __future__ import annotations

from typing import Any

from .models import MPCHeadCountResult, MPCMetrics
from .mpc_analytics import compute_metrics
from .mpc_allocation_engine import build_allocation_pivot
from .mpc_exporter import build_excel
from .mpc_schema_detector import detect_schema, load_mpc_file
from .mpc_validator import (
    validate_allocation_rows,
    validate_loaded_dataframe,
    validate_required_columns,
)


def process_mpc_headcount(file_obj: Any) -> MPCHeadCountResult:
    """
    Execute the full MPC Head Count runtime pipeline.

    Parameters
    ----------
    file_obj : file-like object
        Uploaded MPC report (.xlsx) with a .read() method.

    Returns
    -------
    MPCHeadCountResult
        pivot_df    — allocation matrix DataFrame
        excel_bytes — corporate-styled .xlsx workbook bytes
        metrics     — workforce KPI summary

    Raises
    ------
    MPCFileEmptyError
        If the file contains no usable data rows.
    MPCColumnNotFoundError
        If a required column cannot be detected.
    MPCExportError
        If Excel workbook generation fails.
    """
    # ── Step 1: Schema Detection ───────────────────────────────────────────────
    df     = load_mpc_file(file_obj)
    schema = detect_schema(df)

    # ── Step 2: Validation ─────────────────────────────────────────────────────
    validate_loaded_dataframe(df)
    validate_required_columns(df, schema)

    cacc_col    = schema["cost_allocation_cost_center"]
    company_col = schema["company"]
    alloc_col   = schema["allocation_value"]  # may be None — engine handles fallback

    # TODO: remove after allocation-column detection is confirmed in production
    print(f"Resolved allocation column: {alloc_col}")

    validate_allocation_rows(df, cacc_col)

    # ── Step 3: Allocation Engine ──────────────────────────────────────────────
    pivot_df = build_allocation_pivot(
        df=df,
        cacc_col=cacc_col,
        company_col=company_col,
        alloc_col=alloc_col,
    )

    # ── Step 4: Analytics ──────────────────────────────────────────────────────
    metrics = compute_metrics(pivot_df)

    # ── Step 5: Excel Export ───────────────────────────────────────────────────
    excel_bytes = build_excel(pivot_df)

    return MPCHeadCountResult(
        pivot_df=pivot_df,
        excel_bytes=excel_bytes,
        metrics=metrics,
    )