"""
Cost Report Module – Validators
File validation, structural checks, and readiness checks.
No business transformations live here.
"""

from dataclasses import dataclass, field
from typing import Optional

import pandas as pd


@dataclass
class ValidationResult:
    ok: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    info: list[str] = field(default_factory=list)

    def add_error(self, msg: str):
        self.errors.append(msg)
        self.ok = False

    def add_warning(self, msg: str):
        self.warnings.append(msg)

    def add_info(self, msg: str):
        self.info.append(msg)


def validate_upload_set(pay_files, pivot_file, mpc_file) -> ValidationResult:
    """Check that all required uploads are present."""
    vr = ValidationResult()
    if not pay_files:
        vr.add_error("Payroll file(s) are required.")
    if not pivot_file:
        vr.add_error("Pivot Report file is required.")
    if not mpc_file:
        vr.add_error("MPC Percentage file is required.")
    if vr.ok:
        n = len(pay_files) if pay_files else 0
        vr.add_info(f"{n} payroll file(s) uploaded.")
    return vr


def validate_payroll_frames(frames: list[pd.DataFrame]) -> ValidationResult:
    """Validate parsed payroll DataFrames."""
    vr = ValidationResult()
    if not frames:
        vr.add_error("No valid payroll sheets found. Ensure EMP NO column exists.")
        return vr
    total = sum(len(f) for f in frames)
    vr.add_info(f"{len(frames)} sheet(s) loaded — {total:,} rows total.")
    return vr


def validate_mpc_df(df: pd.DataFrame) -> ValidationResult:
    """Validate MPC DataFrame has required columns."""
    vr = ValidationResult()
    required = ["Payroll ID", "Cost Allocation Cost Center Code", "Percentage"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        vr.add_error(f"MPC file missing required columns: {missing}")
    else:
        vr.add_info(f"MPC loaded — {len(df):,} allocation rows.")
    return vr


def validate_pivot_df(df: pd.DataFrame) -> ValidationResult:
    """Validate Pivot DataFrame has required columns."""
    vr = ValidationResult()
    required = ["Employee No", "Cost Centre", "Cost Centre Allocation"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        vr.add_error(f"Pivot file missing required columns: {missing}")
    else:
        vr.add_info(f"Pivot loaded — {len(df):,} rows.")
    return vr
