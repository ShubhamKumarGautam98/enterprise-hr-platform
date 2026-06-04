"""
core/business/payroll_reconciliation/validation_engine.py
──────────────────────────────────────────────────────────
Upload and structural validation for the Payroll Reconciliation module.

Validates:
  • File uploaded (both periods)
  • Payroll header detected (HEADER_ROW present)
  • Employee identifier found (EMP NO column)
  • Required payroll components found
  • Period field identified
  • Duplicate employees
  • Structural integrity (parseable, non-empty)

Returns structured ValidationResult dicts.
No st.exception() / st.error() calls — the page layer handles display.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from core.business_logic.payroll_reconciliation.constants import (
    HEADER_ROW,
    NUMERIC_COLUMNS,
    SUPPORTED_EXTENSIONS,
)
from core.business_logic.payroll_reconciliation.state import (
    append_audit_event,
    append_governance_finding,
)

# Minimum required columns that MUST exist after header detection
_REQUIRED_COLUMNS: list[str] = [
    "EMP NO",
    "EMP NAME",
    "GROSS WAGES",
    "NETT WAGES",
    "WORKING DAY",
    "PERIOD",
]


# ════════════════════════════════════════════════════════════════════
# RESULT TYPES
# ════════════════════════════════════════════════════════════════════

@dataclass
class ValidationIssue:
    severity:         str    # INFO | WARNING | ERROR | CRITICAL
    category:         str    # e.g. "Structure", "Duplicate", "Header"
    message:          str
    suggested_action: str = ""
    column_name:      str = ""
    row_number:       int = -1


@dataclass
class ValidationResult:
    passed:          bool                   = False
    blocker_errors:  list[ValidationIssue]  = field(default_factory=list)
    critical_errors: list[ValidationIssue]  = field(default_factory=list)
    warnings:        list[ValidationIssue]  = field(default_factory=list)
    infos:           list[ValidationIssue]  = field(default_factory=list)

    @property
    def has_blockers(self) -> bool:
        return bool(self.blocker_errors)

    @property
    def total_issues(self) -> int:
        return (
            len(self.blocker_errors)
            + len(self.critical_errors)
            + len(self.warnings)
            + len(self.infos)
        )

    def as_dict(self) -> dict:
        """Serialise to a plain dict for state storage."""
        return {
            "passed":          self.passed,
            "blocker_errors":  [v.__dict__ for v in self.blocker_errors],
            "critical_errors": [v.__dict__ for v in self.critical_errors],
            "warnings":        [v.__dict__ for v in self.warnings],
            "infos":           [v.__dict__ for v in self.infos],
        }


# ════════════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ════════════════════════════════════════════════════════════════════

def _load_raw(
    file_obj: Any, label: str
) -> tuple[pd.DataFrame | None, str | None]:
    """
    Parse an uploaded file into a DataFrame.

    Returns (DataFrame, None) on success, (None, error_message) on failure.
    File position is reset before reading.
    """
    name: str = getattr(file_obj, "name", "unknown")
    ext  = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""

    if ext not in SUPPORTED_EXTENSIONS:
        return None, (
            f"{label}: unsupported file type '{ext}'. "
            f"Accepted: {', '.join(SUPPORTED_EXTENSIONS)}"
        )

    try:
        file_obj.seek(0)
        if ext in (".xlsx", ".xls"):
            df = pd.read_excel(
                file_obj,
                header=HEADER_ROW,
                dtype={"EMP NO": str},
            )
        else:  # csv
            file_obj.seek(0)
            df = pd.read_csv(file_obj, dtype={"EMP NO": str})
        return df, None
    except Exception as exc:
        return None, f"{label}: failed to parse file — {exc}"


def _check_required_columns(
    df: pd.DataFrame,
    label: str,
    result: ValidationResult,
) -> bool:
    """Return True if all required columns are present."""
    missing = [c for c in _REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        result.blocker_errors.append(
            ValidationIssue(
                severity="CRITICAL",
                category="Header",
                message=f"{label}: required column(s) not found — {', '.join(missing)}",
                suggested_action=(
                    "Verify the file is a PAY HISTORY BY EMPLOYEE export "
                    "with the standard header row."
                ),
            )
        )
        return False
    return True


def _check_emp_no(
    df: pd.DataFrame,
    label: str,
    result: ValidationResult,
) -> pd.DataFrame:
    """Drop rows where EMP NO is null; warn if any were dropped."""
    before = len(df)
    df     = df[df["EMP NO"].notna()].copy()
    dropped = before - len(df)
    if dropped:
        result.warnings.append(
            ValidationIssue(
                severity="WARNING",
                category="Employee Identifier",
                message=f"{label}: {dropped} row(s) dropped — EMP NO was blank.",
                suggested_action=(
                    "Check the source file for footer/summary rows "
                    "without an employee number."
                ),
            )
        )
    if df.empty:
        result.blocker_errors.append(
            ValidationIssue(
                severity="CRITICAL",
                category="Employee Identifier",
                message=(
                    f"{label}: no valid employee records found after "
                    f"filtering blank EMP NO."
                ),
                suggested_action="Confirm the correct sheet / file was uploaded.",
            )
        )
    return df


def _check_duplicates(
    df: pd.DataFrame,
    label: str,
    result: ValidationResult,
) -> None:
    dupes = df[df.duplicated(subset=["EMP NO"], keep=False)]
    if not dupes.empty:
        ids = dupes["EMP NO"].unique().tolist()[:10]
        result.critical_errors.append(
            ValidationIssue(
                severity="ERROR",
                category="Duplicate Employees",
                message=(
                    f"{label}: {len(dupes)} duplicate EMP NO rows detected — "
                    f"{ids}{'...' if len(ids) == 10 else ''}"
                ),
                suggested_action=(
                    "Remove duplicate rows from the source file before re-uploading."
                ),
            )
        )


def _check_period(
    df: pd.DataFrame,
    label: str,
    result: ValidationResult,
) -> None:
    if "PERIOD" not in df.columns or df["PERIOD"].isna().all():
        result.warnings.append(
            ValidationIssue(
                severity="WARNING",
                category="Period",
                message=f"{label}: PERIOD column is missing or entirely blank.",
                suggested_action=(
                    "Ensure the payroll export includes the PERIOD field "
                    "for proration validation."
                ),
            )
        )


def _check_numeric_columns(
    df: pd.DataFrame,
    label: str,
    result: ValidationResult,
) -> None:
    present = [c for c in NUMERIC_COLUMNS if c in df.columns]
    for col in present:
        non_numeric = pd.to_numeric(df[col], errors="coerce").isna().sum()
        if non_numeric > 0:
            result.warnings.append(
                ValidationIssue(
                    severity="WARNING",
                    category="Structure",
                    message=(
                        f"{label}: column '{col}' has {non_numeric} non-numeric "
                        f"value(s) — treated as 0."
                    ),
                    suggested_action=(
                        "Review the source data for unexpected text in "
                        "numeric pay columns."
                    ),
                    column_name=col,
                )
            )


# ════════════════════════════════════════════════════════════════════
# PUBLIC API
# ════════════════════════════════════════════════════════════════════

def validate_uploads(
    prior_file: Any,
    current_file: Any,
) -> tuple[ValidationResult, pd.DataFrame | None, pd.DataFrame | None]:
    """
    Validate both uploaded payroll files.

    Parameters
    ----------
    prior_file   : st.UploadedFile for the previous payroll period.
    current_file : st.UploadedFile for the current payroll period.

    Returns
    -------
    result       : ValidationResult with all findings.
    prior_df     : Parsed DataFrame (or None if validation blocked it).
    current_df   : Parsed DataFrame (or None if validation blocked it).
    """
    result = ValidationResult()

    # ── Presence check ───────────────────────────────────────────────
    if prior_file is None:
        result.blocker_errors.append(
            ValidationIssue(
                severity="CRITICAL",
                category="Upload",
                message="Previous payroll period file is required.",
                suggested_action=(
                    "Upload the prior period PAY HISTORY BY EMPLOYEE export."
                ),
            )
        )
    if current_file is None:
        result.blocker_errors.append(
            ValidationIssue(
                severity="CRITICAL",
                category="Upload",
                message="Current payroll period file is required.",
                suggested_action=(
                    "Upload the current period PAY HISTORY BY EMPLOYEE export."
                ),
            )
        )
    if result.has_blockers:
        append_audit_event("VALIDATION_FAILED", "Missing upload(s).", "ERROR")
        return result, None, None

    # ── Parse ────────────────────────────────────────────────────────
    prior_df,   prior_err   = _load_raw(prior_file,   "Prior Period")
    current_df, current_err = _load_raw(current_file, "Current Period")

    if prior_err:
        result.blocker_errors.append(
            ValidationIssue(
                severity="CRITICAL", category="Parse", message=prior_err,
                suggested_action="Re-export the file from the payroll system.",
            )
        )
    if current_err:
        result.blocker_errors.append(
            ValidationIssue(
                severity="CRITICAL", category="Parse", message=current_err,
                suggested_action="Re-export the file from the payroll system.",
            )
        )
    if result.has_blockers:
        append_audit_event("VALIDATION_FAILED", "File parse error.", "ERROR")
        return result, None, None

    # ── Column checks ────────────────────────────────────────────────
    for df, label in [(prior_df, "Prior Period"), (current_df, "Current Period")]:
        _check_required_columns(df, label, result)

    if result.has_blockers:
        append_audit_event("VALIDATION_FAILED", "Required columns missing.", "ERROR")
        return result, None, None

    # ── Employee ID / integrity checks ───────────────────────────────
    prior_df   = _check_emp_no(prior_df,   "Prior Period",   result)
    current_df = _check_emp_no(current_df, "Current Period", result)

    for df, label in [(prior_df, "Prior Period"), (current_df, "Current Period")]:
        _check_duplicates(df, label, result)
        _check_period(df, label, result)
        _check_numeric_columns(df, label, result)

    # ── Governance telemetry ─────────────────────────────────────────
    for finding in result.blocker_errors + result.critical_errors:
        append_governance_finding(finding.category, finding.message, finding.severity)
    for finding in result.warnings:
        append_governance_finding(finding.category, finding.message, "WARNING")

    # ── Final verdict ────────────────────────────────────────────────
    result.passed = not result.has_blockers
    if result.passed:
        append_audit_event(
            "VALIDATION_PASSED",
            f"Prior: {len(prior_df)} employees · Current: {len(current_df)} employees.",
            "INFO",
        )
    else:
        append_audit_event("VALIDATION_FAILED", "Blocker errors detected.", "ERROR")

    return result, prior_df, current_df
