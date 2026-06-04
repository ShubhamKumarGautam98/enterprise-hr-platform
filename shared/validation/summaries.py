"""
shared/validation/summaries.py
────────────────────────────────
Reusable validation summary structures and display helpers.

Provides higher-level summary views built on top of ValidationResult
and ValidationSummary for use by UI components, status panels,
workflow steppers, and dashboard widgets.

NO Streamlit coupling. Pure data transformation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from core.validation.validation_constants import (
    ValidationStatus,
    Severity,
    ValidationType,
    VALIDATION_STATUS_BADGE_MAP,
    SEVERITY_BADGE_MAP,
    SEVERITY_ICON_MAP,
)
from core.validation.validation_result import (
    ValidationResult,
    ValidationSummary,
    StageResult,
    ValidationError,
    ValidationWarning,
)


# ════════════════════════════════════════════════════════════════════
# STAGE DISPLAY SUMMARY  — UI-ready view of a single pipeline stage
# ════════════════════════════════════════════════════════════════════

@dataclass
class StageSummary:
    """
    Display-ready summary for a single pipeline stage.
    Consumed by the validation stepper component.
    """
    stage_id:      str
    stage_name:    str
    status:        str
    badge_class:   str
    icon:          str
    error_count:   int
    warning_count: int
    duration_ms:   float
    errors:        list[str]   = field(default_factory=list)
    warnings:      list[str]   = field(default_factory=list)
    skipped:       bool        = False

    @classmethod
    def from_stage_result(cls, sr: StageResult) -> "StageSummary":
        skipped    = sr.status == ValidationStatus.SKIPPED
        badge      = VALIDATION_STATUS_BADGE_MAP.get(sr.status, "neutral")
        icon_map   = {
            ValidationStatus.PASSED:  "✓",
            ValidationStatus.FAILED:  "✕",
            ValidationStatus.WARNING: "⚠",
            ValidationStatus.SKIPPED: "–",
        }
        return cls(
            stage_id      = sr.stage_id,
            stage_name    = sr.stage_name,
            status        = sr.status,
            badge_class   = badge,
            icon          = icon_map.get(sr.status, "○"),
            error_count   = sr.error_count,
            warning_count = sr.warning_count,
            duration_ms   = sr.duration_ms,
            errors        = [str(e) for e in sr.errors],
            warnings      = [str(w) for w in sr.warnings],
            skipped       = skipped,
        )

    def to_dict(self) -> dict:
        return {
            "stage_id":      self.stage_id,
            "stage_name":    self.stage_name,
            "status":        self.status,
            "badge_class":   self.badge_class,
            "icon":          self.icon,
            "error_count":   self.error_count,
            "warning_count": self.warning_count,
            "duration_ms":   self.duration_ms,
            "errors":        self.errors,
            "warnings":      self.warnings,
            "skipped":       self.skipped,
        }


# ════════════════════════════════════════════════════════════════════
# UPLOAD VALIDATION SUMMARY  — full display-ready view for upload step
# ════════════════════════════════════════════════════════════════════

@dataclass
class UploadValidationDisplaySummary:
    """
    Complete display-ready summary for the upload validation step UI.

    Consumed by the validation status panel and file card components.
    """
    validation_id:    str
    status:           str
    badge_class:      str
    status_label:     str
    total_errors:     int
    total_warnings:   int
    stages:           list[StageSummary]
    total_rows:       int
    total_columns:    int
    duration_ms:      float
    may_proceed:      bool
    blocking_messages: list[str]
    info_messages:    list[str]

    @classmethod
    def from_result(cls, result: ValidationResult) -> "UploadValidationDisplaySummary":
        badge  = VALIDATION_STATUS_BADGE_MAP.get(result.status, "neutral")
        label  = result.status.replace("_", " ").title()
        stages = [StageSummary.from_stage_result(sr) for sr in result.stage_results]

        blocking = [str(e) for e in result.all_errors]
        info     = [str(w) for w in result.all_warnings]

        return cls(
            validation_id     = result.validation_id,
            status            = result.status,
            badge_class       = badge,
            status_label      = label,
            total_errors      = result.total_errors,
            total_warnings    = result.total_warnings,
            stages            = stages,
            total_rows        = result.total_rows,
            total_columns     = result.total_columns,
            duration_ms       = result.duration_ms,
            may_proceed       = result.passed,
            blocking_messages = blocking,
            info_messages     = info,
        )

    def to_dict(self) -> dict:
        return {
            "validation_id":     self.validation_id,
            "status":            self.status,
            "badge_class":       self.badge_class,
            "status_label":      self.status_label,
            "total_errors":      self.total_errors,
            "total_warnings":    self.total_warnings,
            "total_rows":        self.total_rows,
            "total_columns":     self.total_columns,
            "duration_ms":       self.duration_ms,
            "may_proceed":       self.may_proceed,
            "blocking_messages": self.blocking_messages,
            "info_messages":     self.info_messages,
            "stages":            [s.to_dict() for s in self.stages],
        }


# ════════════════════════════════════════════════════════════════════
# OPERATIONS DASHBOARD SUMMARY  — aggregate across multiple runs
# ════════════════════════════════════════════════════════════════════

@dataclass
class ValidationDashboardSummary:
    """
    Aggregate summary of multiple validation runs.

    Used by the operations dashboard to show overall validation health
    across uploads, workflows, or payroll cycles.
    """
    total_runs:         int   = 0
    passed_runs:        int   = 0
    failed_runs:        int   = 0
    warning_runs:       int   = 0
    total_errors:       int   = 0
    total_warnings:     int   = 0
    pass_rate_pct:      float = 0.0
    avg_duration_ms:    float = 0.0
    most_common_errors: list[str] = field(default_factory=list)

    @classmethod
    def from_summaries(cls, summaries: list[dict]) -> "ValidationDashboardSummary":
        """
        Build an aggregate dashboard summary from a list of raw summary dicts
        (as returned by get_validation_summary_dict()).
        """
        if not summaries:
            return cls()

        passed  = sum(1 for s in summaries if ValidationStatus.is_passing(s.get("status", "")))
        failed  = sum(1 for s in summaries if s.get("status") == ValidationStatus.FAILED)
        warning = sum(1 for s in summaries if s.get("status") == ValidationStatus.WARNING)

        total_errors   = sum(s.get("total_errors", 0) for s in summaries)
        total_warnings = sum(s.get("total_warnings", 0) for s in summaries)
        total_dur      = sum(s.get("duration_ms", 0.0) for s in summaries)

        pass_rate   = round((passed / len(summaries)) * 100, 1) if summaries else 0.0
        avg_dur     = round(total_dur / len(summaries), 1) if summaries else 0.0

        return cls(
            total_runs       = len(summaries),
            passed_runs      = passed,
            failed_runs      = failed,
            warning_runs     = warning,
            total_errors     = total_errors,
            total_warnings   = total_warnings,
            pass_rate_pct    = pass_rate,
            avg_duration_ms  = avg_dur,
        )

    def to_dict(self) -> dict:
        return {
            "total_runs":         self.total_runs,
            "passed_runs":        self.passed_runs,
            "failed_runs":        self.failed_runs,
            "warning_runs":       self.warning_runs,
            "total_errors":       self.total_errors,
            "total_warnings":     self.total_warnings,
            "pass_rate_pct":      self.pass_rate_pct,
            "avg_duration_ms":    self.avg_duration_ms,
            "most_common_errors": self.most_common_errors,
        }


# ════════════════════════════════════════════════════════════════════
# ERROR TABLE SUMMARY  — flat row-per-error for data table rendering
# ════════════════════════════════════════════════════════════════════

def build_error_table_rows(errors: list[ValidationError]) -> list[dict]:
    """
    Convert a list of ValidationErrors into flat dicts for table display.

    Suitable for use with st.dataframe or any HTML table renderer.
    """
    rows = []
    for e in errors:
        rows.append({
            "severity":    SEVERITY_ICON_MAP.get(e.severity, "✕") + " " + e.severity.upper(),
            "rule":        e.rule_id,
            "type":        e.validation_type,
            "column":      e.column_name or "—",
            "row":         str(e.row_index + 1) if e.row_index is not None else "—",
            "message":     e.message,
            "badge_class": SEVERITY_BADGE_MAP.get(e.severity, "danger"),
        })
    return rows


def build_warning_table_rows(warnings: list[ValidationWarning]) -> list[dict]:
    """
    Convert a list of ValidationWarnings into flat dicts for table display.
    """
    rows = []
    for w in warnings:
        rows.append({
            "severity":    SEVERITY_ICON_MAP.get(w.severity, "⚠") + " " + w.severity.upper(),
            "rule":        w.rule_id,
            "type":        w.validation_type,
            "column":      w.column_name or "—",
            "row":         str(w.row_index + 1) if w.row_index is not None else "—",
            "message":     w.message,
            "badge_class": SEVERITY_BADGE_MAP.get(w.severity, "warning"),
        })
    return rows


# ════════════════════════════════════════════════════════════════════
# WORKFLOW STEPPER INTEGRATION
# ════════════════════════════════════════════════════════════════════

def get_validation_stepper_state(result: ValidationResult) -> list[dict]:
    """
    Return a stepper-compatible list of stage states for the validation
    progress component. Format mirrors workflow_engine.get_ui_steps().

    Each dict: label, description, icon, state
    where 'state' is one of: completed | active | pending | blocked
    """
    completed_ids = {sr.stage_id for sr in result.stage_results if sr.passed}
    failed_ids    = {sr.stage_id for sr in result.stage_results if not sr.passed and not sr.status == ValidationStatus.SKIPPED}
    skipped_ids   = {sr.stage_id for sr in result.stage_results if sr.status == ValidationStatus.SKIPPED}

    # Find the "current" stage — last non-skipped stage result
    current_id = None
    for sr in reversed(result.stage_results):
        if sr.status != ValidationStatus.SKIPPED:
            current_id = sr.stage_id
            break

    from core.validation.validation_constants import PipelineStage
    stage_labels = {
        PipelineStage.UPLOAD:            "Upload",
        PipelineStage.FILE_STRUCTURE:    "File Structure",
        PipelineStage.REQUIRED_COLUMNS:  "Required Columns",
        PipelineStage.DATATYPE:          "Data Types",
        PipelineStage.SCHEMA:            "Schema",
        PipelineStage.PREVIEW_READINESS: "Preview Ready",
    }

    steps = []
    for stage_id in PipelineStage.ordered():
        if stage_id in failed_ids:
            stepper_state = "blocked"
        elif stage_id in skipped_ids:
            stepper_state = "pending"
        elif stage_id in completed_ids:
            stepper_state = "completed"
        elif stage_id == current_id:
            stepper_state = "active"
        else:
            stepper_state = "pending"

        steps.append({
            "label":       stage_labels.get(stage_id, stage_id),
            "description": f"Validation stage: {stage_id}",
            "icon":        {
                "completed": "✓",
                "active":    "●",
                "pending":   "○",
                "blocked":   "✕",
            }.get(stepper_state, "○"),
            "state":       stepper_state,
        })

    return steps