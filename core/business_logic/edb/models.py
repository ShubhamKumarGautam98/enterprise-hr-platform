"""
core/business_logic/edb/models.py
───────────────────────────────────
Enterprise result contracts for the EDB Processing Runtime.

These dataclasses form the typed boundary layer between the business logic
tier and the orchestration/presentation tiers. They are NOT loose dicts —
they enforce structure, enable static analysis, and serve as documented
runtime contracts throughout the payroll governance pipeline.

Design principles
─────────────────
- All fields explicitly typed for IDE tooling and runtime safety.
- Optional fields carry sensible defaults; required fields are explicit.
- `.to_dict()` methods provide serialisation for session persistence
  and audit trail construction without coupling to any UI framework.
- Models are immutable-by-convention; replace rather than mutate.

Future extensibility
────────────────────
- ValidationIssue  → extend `metadata: dict` for rule-engine details.
- ValidationResult → add `schema_version` for multi-contract support.
- EDBProcessingResult → add `audit_trail`, `approver_id`, `run_id`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, List
import pandas as pd


# ════════════════════════════════════════════════════════════════════
# SEVERITY CONSTANTS
# ════════════════════════════════════════════════════════════════════

class IssueSeverity:
    """Enumerated severity levels for EDB validation governance."""
    WARNING  = "WARNING"
    CRITICAL = "CRITICAL"
    BLOCKER  = "BLOCKER"


# ════════════════════════════════════════════════════════════════════
# VALIDATION ISSUE
# ════════════════════════════════════════════════════════════════════

@dataclass
class ValidationIssue:
    """
    A single governance issue identified during EDB validation.

    Carries full context for downstream audit trail construction and
    UI governance panel rendering.

    Fields
    ──────
    issue_id         : Unique identifier for deduplication and audit linkage.
    severity         : IssueSeverity constant (WARNING / CRITICAL / BLOCKER).
    category         : Logical grouping (e.g. "SCHEMA", "EMPLOYEE_ID", "SALARY").
    message          : Human-readable description surfaced in governance panel.
    row_number       : Source row index (0-based); -1 for file-level issues.
    column_name      : Affected column name; empty string for row-level issues.
    suggested_action : Remediation instruction for payroll operations team.
    """
    issue_id:         str
    severity:         str
    category:         str
    message:          str
    row_number:       int  = -1
    column_name:      str  = ""
    suggested_action: str  = ""

    def to_dict(self) -> dict:
        return {
            "issue_id":         self.issue_id,
            "severity":         self.severity,
            "category":         self.category,
            "message":          self.message,
            "row_number":       self.row_number,
            "column_name":      self.column_name,
            "suggested_action": self.suggested_action,
        }


# ════════════════════════════════════════════════════════════════════
# VALIDATION RESULT
# ════════════════════════════════════════════════════════════════════

@dataclass
class EDBValidationResult:
    """
    Aggregate governance outcome returned by EDBValidator.

    The `is_valid` flag drives workflow state routing in EDBProcessor.
    The three issue lists are separated by severity so the governance
    panel can render them in distinct UI zones.

    Fields
    ──────
    is_valid          : True only when no BLOCKER or CRITICAL errors exist.
    warnings          : Non-blocking advisory issues.
    critical_errors   : Errors requiring review before approval.
    blocker_errors    : Errors that halt the workflow entirely.
    cleaned_dataframe : Normalised DataFrame with coerced types, ready for
                        downstream classification and aggregation.
    """
    is_valid:           bool
    warnings:           List[ValidationIssue] = field(default_factory=list)
    critical_errors:    List[ValidationIssue] = field(default_factory=list)
    blocker_errors:     List[ValidationIssue] = field(default_factory=list)
    cleaned_dataframe:  Optional[pd.DataFrame] = field(default=None, repr=False)

    def to_dict(self) -> dict:
        return {
            "is_valid":        self.is_valid,
            "warnings":        [i.to_dict() for i in self.warnings],
            "critical_errors": [i.to_dict() for i in self.critical_errors],
            "blocker_errors":  [i.to_dict() for i in self.blocker_errors],
            "warning_count":   len(self.warnings),
            "critical_count":  len(self.critical_errors),
            "blocker_count":   len(self.blocker_errors),
        }


# ════════════════════════════════════════════════════════════════════
# EDB PROCESSING RESULT
# ════════════════════════════════════════════════════════════════════

@dataclass
class EDBProcessingResult:
    """
    Top-level runtime result contract returned by EDBProcessor.execute().

    This is the single structured object consumed by the operational
    workspace page. It carries all KPI data, validated frames, the
    export artifact, and the workflow routing state.

    Fields
    ──────
    total_records     : Raw record count from uploaded file.
    eligible_records  : Records passing all validation gates.
    excluded_records  : Records excluded due to validation failures.
    validation_result : Full EDBValidationResult from governance layer.
    summary_dataframe : Company-grouped summary with totals row.
    working_dataframe : Employee-level working sheet for export.
    export_file       : BytesIO Excel workbook ready for download.
    workflow_state    : Runtime routing state:
                        VALIDATION_FAILED | REVIEW_PENDING | APPROVAL_PENDING.
    """
    total_records:     int
    eligible_records:  int
    excluded_records:  int
    validation_result: EDBValidationResult
    summary_dataframe: Optional[pd.DataFrame]   = field(default=None, repr=False)
    working_dataframe: Optional[pd.DataFrame]   = field(default=None, repr=False)
    export_file:       Optional[object]          = field(default=None, repr=False)
    workflow_state:    str                       = "VALIDATION_FAILED"

    def to_dict(self) -> dict:
        return {
            "total_records":    self.total_records,
            "eligible_records": self.eligible_records,
            "excluded_records": self.excluded_records,
            "workflow_state":   self.workflow_state,
            "validation":       self.validation_result.to_dict(),
        }
