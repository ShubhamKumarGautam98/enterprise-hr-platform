"""
core/business_logic/cost_report/cost_validator.py
──────────────────────────────────────────────────
Enterprise validation layer for Cost Report inputs.

Wraps legacy/validators.py and maps results to the platform-standard
CostValidationResult contract.  No allocation logic lives here.
"""

from __future__ import annotations

import pandas as pd

from .cost_models import CostValidationResult
from .legacy.validators import (
    validate_upload_set,
    validate_payroll_frames,
    validate_mpc_df,
    validate_pivot_df,
)


class CostValidator:
    """
    Enterprise validation gateway.

    Responsibilities
    ────────────────
    - Validate file presence (upload set)
    - Validate structural integrity of each DataFrame
    - Map legacy ValidationResult → platform CostValidationResult
    - Surface actionable messages per platform governance conventions
    """

    def validate_uploads(
        self,
        pay_files,
        pivot_file,
        mpc_file,
    ) -> CostValidationResult:
        """Check that all required uploads are present."""
        result = CostValidationResult()
        legacy = validate_upload_set(pay_files, pivot_file, mpc_file)

        for err in legacy.errors:
            result.add_blocker(
                category="Upload",
                message=err,
                action="Attach the missing file and re-run.",
            )
        for warn in legacy.warnings:
            result.add_warning("Upload", warn)
        for info in legacy.info:
            result.add_info(info)

        return result

    def validate_payroll(self, frames: list[pd.DataFrame]) -> CostValidationResult:
        result = CostValidationResult()
        legacy = validate_payroll_frames(frames)

        for err in legacy.errors:
            result.add_blocker(
                category="Payroll",
                message=err,
                action="Ensure payroll file contains EMP NO column and correct header row.",
            )
        for info in legacy.info:
            result.add_info(info)
        return result

    def validate_mpc(self, mpc_df: pd.DataFrame) -> CostValidationResult:
        result = CostValidationResult()
        legacy = validate_mpc_df(mpc_df)

        for err in legacy.errors:
            result.add_blocker(
                category="MPC",
                message=err,
                action="Verify MPC file has Payroll ID, Cost Allocation Cost Center Code, and Percentage columns.",
            )
        for info in legacy.info:
            result.add_info(info)
        return result

    def validate_pivot(self, pivot_df: pd.DataFrame) -> CostValidationResult:
        result = CostValidationResult()
        legacy = validate_pivot_df(pivot_df)

        for err in legacy.errors:
            result.add_blocker(
                category="Pivot",
                message=err,
                action="Verify Pivot file (Data sheet) has Employee No, Cost Centre, and Cost Centre Allocation columns.",
            )
        for info in legacy.info:
            result.add_info(info)
        return result

    def merge_results(self, *results: CostValidationResult) -> CostValidationResult:
        """Merge multiple CostValidationResult objects into one."""
        merged = CostValidationResult()
        for r in results:
            merged.blocker_errors.extend(r.blocker_errors)
            merged.critical_errors.extend(r.critical_errors)
            merged.warnings.extend(r.warnings)
            merged.info_messages.extend(r.info_messages)
        merged.is_valid = not (merged.blocker_errors or merged.critical_errors)
        return merged