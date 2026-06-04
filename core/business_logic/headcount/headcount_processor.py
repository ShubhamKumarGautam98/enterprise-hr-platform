"""
headcount_processor.py
──────────────────────
Main orchestration engine for the Payroll Headcount Intelligence Engine.

Execution order:
  1. Validate Payroll Report
  2. Validate MPC Report
  3. Merge Payroll ↔ MPC (Employee ID standardisation + left join)
  4. Operating Group mapping + missing detection
  5. KPI calculation
  6. Excel workbook generation
  7. Return HeadcountRuntimeResult

Public surface used by the Streamlit UI layer:
  generate_headcount_report(payroll_df, mpc_df) → (detail_df, excel_bytes, metrics_dict)
  run_headcount_pipeline(payroll_df, mpc_df)    → HeadcountRuntimeResult
"""

from __future__ import annotations

import logging
from typing import Dict, Tuple

import pandas as pd

from .exceptions import HeadcountError
from .headcount_analytics import build_analytics_df, calculate_metrics
from .headcount_exporter import generate_excel_workbook
from .headcount_mapper import build_reconciliation
from .headcount_validator import validate_mpc, validate_payroll
from .models import HeadcountRuntimeResult

logger = logging.getLogger(__name__)


def run_headcount_pipeline(
    payroll_df: pd.DataFrame,
    mpc_df: pd.DataFrame,
) -> HeadcountRuntimeResult:
    """
    Full headcount reconciliation pipeline.

    Parameters
    ----------
    payroll_df : raw DataFrame loaded from the Payroll Report xlsx
    mpc_df     : raw DataFrame loaded from the MPC Report xlsx

    Returns
    -------
    HeadcountRuntimeResult – always returned; check .success and .errors.
    """
    warnings: list[str] = []

    # ── Step 1: Validate Payroll ──────────────────────────────────────────────
    logger.info("Step 1 — Validating Payroll Report …")
    try:
        payroll_val = validate_payroll(payroll_df)
    except HeadcountError as exc:
        logger.error("Payroll validation failed: %s", exc)
        return HeadcountRuntimeResult(success=False, errors=[str(exc)])

    warnings.extend(payroll_val.warnings)
    clean_payroll = payroll_val.cleaned_df

    # ── Step 2: Validate MPC ─────────────────────────────────────────────────
    logger.info("Step 2 — Validating MPC Report …")
    try:
        mpc_val = validate_mpc(mpc_df)
    except HeadcountError as exc:
        logger.error("MPC validation failed: %s", exc)
        return HeadcountRuntimeResult(success=False, errors=[str(exc)])

    warnings.extend(mpc_val.warnings)
    clean_mpc = mpc_val.cleaned_df

    # ── Step 3 & 4: Merge + Map ───────────────────────────────────────────────
    logger.info("Step 3/4 — Merging Payroll ↔ MPC and mapping Operating Groups …")
    try:
        reconciled_df, missing_df = build_reconciliation(clean_payroll, clean_mpc)
    except HeadcountError as exc:
        logger.error("Mapping step failed: %s", exc)
        return HeadcountRuntimeResult(success=False, errors=[str(exc)])

    # ── Step 5: KPI Calculation ───────────────────────────────────────────────
    logger.info("Step 5 — Calculating KPI metrics …")
    metrics = calculate_metrics(reconciled_df)
    analytics_df = build_analytics_df(metrics)

    # ── Step 6: Excel Export ──────────────────────────────────────────────────
    logger.info("Step 6 — Generating Excel workbook …")
    try:
        export_result = generate_excel_workbook(
            detail_df=reconciled_df,
            missing_df=missing_df,
            metrics=metrics,
            analytics_df=analytics_df,
        )
    except HeadcountError as exc:
        logger.error("Export step failed: %s", exc)
        return HeadcountRuntimeResult(
            success=False,
            detail_df=reconciled_df,
            missing_df=missing_df,
            metrics=metrics,
            errors=[str(exc)],
            warnings=warnings,
        )

    logger.info("Pipeline complete ✓")
    return HeadcountRuntimeResult(
        success=True,
        detail_df=reconciled_df,
        missing_df=missing_df,
        metrics=metrics,
        export=export_result,
        warnings=warnings,
    )


# ── Streamlit-friendly convenience wrapper ────────────────────────────────────


def generate_headcount_report(
    payroll_df: pd.DataFrame,
    mpc_df: pd.DataFrame,
) -> Tuple[pd.DataFrame, bytes, Dict[str, object]]:
    """
    Thin adapter for the Streamlit UI layer.

    Matches the call signature expected by the UI:

        detail_df, excel_bytes, metrics = generate_headcount_report(pay_df, mpc_df)

    Raises
    ------
    HeadcountError (or subclass) on pipeline failure so the UI can catch and
    surface a friendly error message.
    """
    result = run_headcount_pipeline(payroll_df, mpc_df)

    if not result.success:
        error_msg = " | ".join(result.errors) if result.errors else "Unknown pipeline error."
        raise HeadcountError(error_msg)

    # Guard: detail_df must be present on a successful pipeline run
    if result.detail_df is None:
        raise HeadcountError("Pipeline reported success but returned no detail DataFrame.")

    # Guard: excel export must have produced bytes
    if result.excel_bytes is None:
        raise HeadcountError("Pipeline reported success but Excel export returned no bytes.")

    # Build the UI-facing detail view (drop internal flag column)
    detail_df = result.detail_df.drop(
        columns=[c for c in ["mapped"] if c in result.detail_df.columns],
        errors="ignore",
    ).rename(
        columns={
            "employee_id": "Employee ID",
            "employee_name": "Employee Name",
            "operating_group": "Operating Group",
        }
    )

    excel_bytes: bytes = result.excel_bytes
    metrics_dict: Dict[str, object] = result.metrics_dict

    return detail_df, excel_bytes, metrics_dict