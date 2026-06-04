"""
core/business_logic/cost_report/cost_models.py
───────────────────────────────────────────────
Enterprise result contract and domain models for the Cost Report module.

All dataclasses are immutable-by-convention: fields set once by the processor,
then read by the page runtime.  No business logic lives here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd


# ── Workflow state constants ───────────────────────────────────────────────────

class WorkflowState:
    VALIDATION_FAILED = "VALIDATION_FAILED"
    REVIEW_PENDING    = "REVIEW_PENDING"
    UNDER_REVIEW      = "UNDER_REVIEW"
    APPROVAL_PENDING  = "APPROVAL_PENDING"
    APPROVED          = "APPROVED"
    COMPLETED         = "COMPLETED"


# ── Validation model (mirrors EDB platform convention) ────────────────────────

@dataclass
class ValidationIssue:
    category: str
    message:  str
    suggested_action: str = ""
    column_name: str = ""
    row_number:  int = -1


@dataclass
class CostValidationResult:
    is_valid:      bool = True
    blocker_errors: list[ValidationIssue] = field(default_factory=list)
    critical_errors: list[ValidationIssue] = field(default_factory=list)
    warnings:      list[ValidationIssue] = field(default_factory=list)
    info_messages: list[str] = field(default_factory=list)

    def add_blocker(self, category: str, message: str, action: str = "") -> None:
        self.blocker_errors.append(ValidationIssue(category, message, action))
        self.is_valid = False

    def add_critical(self, category: str, message: str, action: str = "",
                     column: str = "", row: int = -1) -> None:
        self.critical_errors.append(
            ValidationIssue(category, message, action, column, row)
        )
        self.is_valid = False

    def add_warning(self, category: str, message: str, action: str = "") -> None:
        self.warnings.append(ValidationIssue(category, message, action))

    def add_info(self, message: str) -> None:
        self.info_messages.append(message)

    @property
    def has_blockers(self) -> bool:
        return bool(self.blocker_errors)

    @property
    def has_issues(self) -> bool:
        return bool(self.blocker_errors or self.critical_errors or self.warnings)

    @property
    def issue_summary(self) -> str:
        parts = []
        if self.blocker_errors:
            parts.append(f"{len(self.blocker_errors)} blocker(s)")
        if self.critical_errors:
            parts.append(f"{len(self.critical_errors)} critical")
        if self.warnings:
            parts.append(f"{len(self.warnings)} warning(s)")
        return " · ".join(parts) if parts else "All checks passed"


# ── Analytics model ───────────────────────────────────────────────────────────

@dataclass
class CostAnalyticsData:
    """Aggregated KPI figures derived from processing results."""
    total_companies:  int   = 0
    total_headcount:  int   = 0
    total_cost:       float = 0.0
    total_flags:      int   = 0
    missing_mpc:      int   = 0
    reconciled:       bool  = False
    periods_processed: int  = 0
    # Per-company breakdown for secondary display
    company_totals:   dict[str, float] = field(default_factory=dict)
    period_labels:    list[str]        = field(default_factory=list)


# ── Audit entry ───────────────────────────────────────────────────────────────

@dataclass
class AuditEntry:
    timestamp: str
    actor:     str
    action:    str
    detail:    str
    severity:  str = "info"   # info | warning | error | success

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "actor":     self.actor,
            "action":    self.action,
            "detail":    self.detail,
            "severity":  self.severity,
        }


# ── Master result contract ────────────────────────────────────────────────────

@dataclass
class CostReportResult:

    # Governance
    workflow_state: str = WorkflowState.VALIDATION_FAILED
    validation_result: CostValidationResult = field(
        default_factory=CostValidationResult
    )

    # Core runtime payload
    period_results: dict[str, Any] = field(default_factory=dict)

    # Flattened runtime access
    company_data: dict[str, pd.DataFrame] = field(default_factory=dict)

    # Preview runtime
    grand_summary_df: pd.DataFrame | None = None
    reconciliation_df: pd.DataFrame | None = None
    nett_recon_df: pd.DataFrame | None = None
    payroll_report_df: pd.DataFrame | None = None
    flag_report_df: pd.DataFrame | None = None
    accruals_df: pd.DataFrame | None = None

    # Accrual metadata
    accrual_formulas: dict = field(default_factory=dict)

    # Review runtime
    insights: list[ReviewInsight] = field(default_factory=list)
    review_summary: ReviewSummary | None = None

    # KPI runtime
    analytics: CostAnalyticsData = field(
        default_factory=CostAnalyticsData
    )

    # Export runtime
    export_file: bytes | None = None
    export_filename: str = "Cost_Report.xlsx"

    # Audit runtime
    audit_entries: list[AuditEntry] = field(default_factory=list)

    # Error runtime
    errors: list[str] = field(default_factory=list)

    # Runtime metadata
    periods: list[str] = field(default_factory=list)
    report_type: str = "Full Month"
    net_pay_col: str = "NETT WAGES"

    # Runtime state
    completed: bool = False