"""
core/validation/validation_result.py
──────────────────────────────────────
Standardized validation response system.

Defines reusable structures for:
  - ValidationError
  - ValidationWarning
  - StageResult        — outcome of one pipeline stage
  - ValidationResult   — full pipeline outcome
  - ValidationSummary  — aggregated display-ready summary

All structures are pure data. No I/O. No Streamlit coupling.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from core.validation.validation_constants import (
    ValidationStatus,
    Severity,
    ValidationType,
)


# ════════════════════════════════════════════════════════════════════
# VALIDATION ERROR
# ════════════════════════════════════════════════════════════════════

@dataclass
class ValidationError:
    """
    A single blocking validation finding.

    Severity is always ERROR. Errors prevent workflow progression.
    """
    rule_id:          str
    message:          str
    validation_type:  str                       = ValidationType.SCHEMA
    field_name:       Optional[str]             = None
    row_index:        Optional[int]             = None   # 0-based row in file
    column_name:      Optional[str]             = None
    actual_value:     Optional[Any]             = None
    expected_value:   Optional[Any]             = None
    severity:         str                       = Severity.ERROR
    metadata:         dict                      = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "rule_id":         self.rule_id,
            "message":         self.message,
            "validation_type": self.validation_type,
            "field_name":      self.field_name,
            "row_index":       self.row_index,
            "column_name":     self.column_name,
            "actual_value":    str(self.actual_value) if self.actual_value is not None else None,
            "expected_value":  str(self.expected_value) if self.expected_value is not None else None,
            "severity":        self.severity,
            "metadata":        self.metadata,
        }

    def __str__(self) -> str:
        parts = [f"[{self.rule_id}] {self.message}"]
        if self.column_name:
            parts.append(f"Column: {self.column_name}")
        if self.row_index is not None:
            parts.append(f"Row: {self.row_index + 1}")
        return " | ".join(parts)


# ════════════════════════════════════════════════════════════════════
# VALIDATION WARNING
# ════════════════════════════════════════════════════════════════════

@dataclass
class ValidationWarning:
    """
    A single non-blocking validation finding.

    Severity is WARNING or INFO. Warnings surface to the user
    but do not prevent workflow progression.
    """
    rule_id:          str
    message:          str
    validation_type:  str                       = ValidationType.SCHEMA
    field_name:       Optional[str]             = None
    row_index:        Optional[int]             = None
    column_name:      Optional[str]             = None
    actual_value:     Optional[Any]             = None
    severity:         str                       = Severity.WARNING
    metadata:         dict                      = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "rule_id":         self.rule_id,
            "message":         self.message,
            "validation_type": self.validation_type,
            "field_name":      self.field_name,
            "row_index":       self.row_index,
            "column_name":     self.column_name,
            "actual_value":    str(self.actual_value) if self.actual_value is not None else None,
            "severity":        self.severity,
            "metadata":        self.metadata,
        }

    def __str__(self) -> str:
        parts = [f"[{self.rule_id}] {self.message}"]
        if self.column_name:
            parts.append(f"Column: {self.column_name}")
        return " | ".join(parts)


# ════════════════════════════════════════════════════════════════════
# STAGE RESULT  — outcome of one pipeline stage
# ════════════════════════════════════════════════════════════════════

@dataclass
class StageResult:
    """
    The outcome of executing a single validation pipeline stage.

    Produced by each ValidationStep and collected by the pipeline.
    """
    stage_id:         str
    stage_name:       str
    status:           str                       = ValidationStatus.PASSED
    errors:           list[ValidationError]     = field(default_factory=list)
    warnings:         list[ValidationWarning]   = field(default_factory=list)
    rows_checked:     int                       = 0
    columns_checked:  int                       = 0
    duration_ms:      float                     = 0.0
    executed_at:      datetime                  = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata:         dict                      = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return self.status == ValidationStatus.PASSED

    @property
    def error_count(self) -> int:
        return len(self.errors)

    @property
    def warning_count(self) -> int:
        return len(self.warnings)

    @property
    def has_errors(self) -> bool:
        return bool(self.errors)

    @property
    def has_warnings(self) -> bool:
        return bool(self.warnings)

    def add_error(self, error: ValidationError) -> None:
        self.errors.append(error)
        self.status = ValidationStatus.FAILED

    def add_warning(self, warning: ValidationWarning) -> None:
        self.warnings.append(warning)
        if self.status == ValidationStatus.PASSED:
            self.status = ValidationStatus.WARNING

    def to_dict(self) -> dict:
        return {
            "stage_id":        self.stage_id,
            "stage_name":      self.stage_name,
            "status":          self.status,
            "error_count":     self.error_count,
            "warning_count":   self.warning_count,
            "rows_checked":    self.rows_checked,
            "columns_checked": self.columns_checked,
            "duration_ms":     self.duration_ms,
            "executed_at":     self.executed_at.isoformat(),
            "errors":          [e.to_dict() for e in self.errors],
            "warnings":        [w.to_dict() for w in self.warnings],
            "metadata":        self.metadata,
        }


# ════════════════════════════════════════════════════════════════════
# VALIDATION RESULT  — full pipeline outcome
# ════════════════════════════════════════════════════════════════════

@dataclass
class ValidationResult:
    """
    Complete outcome of running the full validation pipeline.

    Aggregates all StageResults from every pipeline stage.
    This is the top-level object returned to the workflow engine
    and UI layer after a validation run completes.
    """
    validation_id:    str
    pipeline_id:      str
    upload_id:        Optional[str]             = None
    workflow_id:      Optional[str]             = None
    contract_id:      Optional[str]             = None
    status:           str                       = ValidationStatus.PASSED
    stage_results:    list[StageResult]         = field(default_factory=list)
    started_at:       datetime                  = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at:     Optional[datetime]        = None
    total_rows:       int                       = 0
    total_columns:    int                       = 0
    metadata:         dict                      = field(default_factory=dict)

    # ── Computed aggregates ──────────────────────────────────────

    @property
    def all_errors(self) -> list[ValidationError]:
        errors: list[ValidationError] = []
        for sr in self.stage_results:
            errors.extend(sr.errors)
        return errors

    @property
    def all_warnings(self) -> list[ValidationWarning]:
        warnings: list[ValidationWarning] = []
        for sr in self.stage_results:
            warnings.extend(sr.warnings)
        return warnings

    @property
    def total_errors(self) -> int:
        return sum(sr.error_count for sr in self.stage_results)

    @property
    def total_warnings(self) -> int:
        return sum(sr.warning_count for sr in self.stage_results)

    @property
    def passed(self) -> bool:
        return self.status in (ValidationStatus.PASSED, ValidationStatus.WARNING)

    @property
    def failed(self) -> bool:
        return self.status == ValidationStatus.FAILED

    @property
    def stages_passed(self) -> int:
        return sum(1 for sr in self.stage_results if sr.passed)

    @property
    def stages_failed(self) -> int:
        return sum(1 for sr in self.stage_results if not sr.passed)

    @property
    def duration_ms(self) -> float:
        if self.completed_at:
            delta = self.completed_at - self.started_at
            return round(delta.total_seconds() * 1000, 2)
        return 0.0

    # ── Mutation helpers ─────────────────────────────────────────

    def add_stage_result(self, result: StageResult) -> None:
        self.stage_results.append(result)
        # Escalate top-level status if any stage failed
        if result.status == ValidationStatus.FAILED:
            self.status = ValidationStatus.FAILED
        elif result.status == ValidationStatus.WARNING and self.status == ValidationStatus.PASSED:
            self.status = ValidationStatus.WARNING

    def finalize(self) -> None:
        """Stamp completion timestamp."""
        self.completed_at = datetime.now(timezone.utc)

    def get_stage_result(self, stage_id: str) -> Optional[StageResult]:
        return next((sr for sr in self.stage_results if sr.stage_id == stage_id), None)

    def to_dict(self) -> dict:
        return {
            "validation_id":   self.validation_id,
            "pipeline_id":     self.pipeline_id,
            "upload_id":       self.upload_id,
            "workflow_id":     self.workflow_id,
            "contract_id":     self.contract_id,
            "status":          self.status,
            "total_errors":    self.total_errors,
            "total_warnings":  self.total_warnings,
            "stages_passed":   self.stages_passed,
            "stages_failed":   self.stages_failed,
            "total_rows":      self.total_rows,
            "total_columns":   self.total_columns,
            "duration_ms":     self.duration_ms,
            "started_at":      self.started_at.isoformat(),
            "completed_at":    self.completed_at.isoformat() if self.completed_at else None,
            "stage_results":   [sr.to_dict() for sr in self.stage_results],
            "metadata":        self.metadata,
        }


# ════════════════════════════════════════════════════════════════════
# VALIDATION SUMMARY  — aggregated display-ready summary
# ════════════════════════════════════════════════════════════════════

@dataclass
class ValidationSummary:
    """
    Display-ready summary derived from a ValidationResult.

    Consumed by UI components (status panels, steppers, badges).
    Built by ValidationEngine after a pipeline run completes.
    """
    validation_id:    str
    status:           str
    total_errors:     int                       = 0
    total_warnings:   int                       = 0
    stages_run:       int                       = 0
    stages_passed:    int                       = 0
    stages_failed:    int                       = 0
    total_rows:       int                       = 0
    total_columns:    int                       = 0
    duration_ms:      float                     = 0.0
    blocking_errors:  list[str]                 = field(default_factory=list)
    warning_messages: list[str]                 = field(default_factory=list)
    workflow_may_proceed: bool                  = False
    metadata:         dict                      = field(default_factory=dict)

    @classmethod
    def from_result(cls, result: ValidationResult) -> "ValidationSummary":
        """Build a display summary from a completed ValidationResult."""
        blocking = [str(e) for e in result.all_errors]
        warns    = [str(w) for w in result.all_warnings]

        return cls(
            validation_id        = result.validation_id,
            status               = result.status,
            total_errors         = result.total_errors,
            total_warnings       = result.total_warnings,
            stages_run           = len(result.stage_results),
            stages_passed        = result.stages_passed,
            stages_failed        = result.stages_failed,
            total_rows           = result.total_rows,
            total_columns        = result.total_columns,
            duration_ms          = result.duration_ms,
            blocking_errors      = blocking,
            warning_messages     = warns,
            workflow_may_proceed = result.passed,
            metadata             = result.metadata,
        )

    def to_dict(self) -> dict:
        return {
            "validation_id":        self.validation_id,
            "status":               self.status,
            "total_errors":         self.total_errors,
            "total_warnings":       self.total_warnings,
            "stages_run":           self.stages_run,
            "stages_passed":        self.stages_passed,
            "stages_failed":        self.stages_failed,
            "total_rows":           self.total_rows,
            "total_columns":        self.total_columns,
            "duration_ms":          self.duration_ms,
            "blocking_errors":      self.blocking_errors,
            "warning_messages":     self.warning_messages,
            "workflow_may_proceed": self.workflow_may_proceed,
            "metadata":             self.metadata,
        }