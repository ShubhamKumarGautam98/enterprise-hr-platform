"""
core/preview/preview_summary.py
─────────────────────────────────
Aggregated preview summary generators.

Consumes staged record dicts, validation result dicts, workflow state dicts,
and upload record dicts to produce display-ready summary structures.

All outputs target:
  - KPI card grids (via render_kpi_grid)
  - Dashboard metric panels
  - Upload review pages
  - Operational status summaries

Design principles
──────────────────
- Pure functions — no I/O, no Streamlit, no side effects.
- All inputs are plain dicts (serialised domain model snapshots).
- NO business calculations. NO payroll logic. NO reconciliation logic.
- Counts, groupings, and existence checks only.
"""

from __future__ import annotations

from typing import Any, Optional

from core.preview.preview_formatter import (
    fmt_currency,
    fmt_number,
    fmt_percentage,
    fmt_payroll_cycle,
    fmt_file_size,
    fmt_status_badge,
    format_kpi_card,
)


# ════════════════════════════════════════════════════════════════════
# UPLOAD SUMMARIES
# ════════════════════════════════════════════════════════════════════

def build_upload_summary(upload_records: list[dict]) -> dict:
    """
    Aggregate a list of UploadRecord dicts into a summary dict.

    Returns
    -------
    {
        total_files        : int,
        total_size_bytes   : int,
        total_rows         : int,
        total_errors       : int,
        by_status          : dict[status → count],
        by_file_type       : dict[extension → count],
        validated_count    : int,
        failed_count       : int,
        pending_count      : int,
        validation_rate_pct: float,
    }
    """
    total_files  = len(upload_records)
    total_bytes  = sum(r.get("file_size_bytes", 0) or 0 for r in upload_records)
    total_rows   = sum(r.get("row_count", 0) or 0 for r in upload_records)
    total_errors = sum(r.get("error_count", 0) or 0 for r in upload_records)

    by_status: dict[str, int] = {}
    by_type:   dict[str, int] = {}

    for r in upload_records:
        st = r.get("upload_status", "pending")
        by_status[st] = by_status.get(st, 0) + 1
        ft = r.get("file_type", "").lower()
        by_type[ft] = by_type.get(ft, 0) + 1

    validated = by_status.get("validated", 0)
    failed    = by_status.get("failed", 0)
    pending   = total_files - validated - failed

    rate = round((validated / total_files) * 100, 1) if total_files else 0.0

    return {
        "total_files":         total_files,
        "total_size_bytes":    total_bytes,
        "total_rows":          total_rows,
        "total_errors":        total_errors,
        "by_status":           by_status,
        "by_file_type":        by_type,
        "validated_count":     validated,
        "failed_count":        failed,
        "pending_count":       max(0, pending),
        "validation_rate_pct": rate,
    }


def build_upload_kpi_cards(upload_summary: dict) -> list[dict]:
    """
    Build a KPI card list from an upload summary dict.

    Returns a list ready for render_kpi_grid(cards=...).
    """
    total    = upload_summary.get("total_files", 0)
    valid    = upload_summary.get("validated_count", 0)
    failed   = upload_summary.get("failed_count", 0)
    rows     = upload_summary.get("total_rows", 0)
    errors   = upload_summary.get("total_errors", 0)
    rate     = upload_summary.get("validation_rate_pct", 0.0)
    size     = fmt_file_size(upload_summary.get("total_size_bytes", 0))

    return [
        format_kpi_card("Total Files",       fmt_number(total),  icon="📁"),
        format_kpi_card("Validated",          fmt_number(valid),  icon="✅",
                        badge_label="OK" if failed == 0 else None, badge_type="success"),
        format_kpi_card("Failed",             fmt_number(failed), icon="❌",
                        badge_label="Action Required" if failed else None, badge_type="danger"),
        format_kpi_card("Total Rows",         fmt_number(rows),   icon="📋"),
        format_kpi_card("Validation Rate",    fmt_percentage(rate), icon="📊",
                        subtitle="Validated / Total"),
        format_kpi_card("Total Size",         size,               icon="💾"),
        format_kpi_card("Validation Errors",  fmt_number(errors), icon="⚠️",
                        badge_label="Clean" if errors == 0 else f"{errors} issues",
                        badge_type="success" if errors == 0 else "danger"),
    ]


# ════════════════════════════════════════════════════════════════════
# VALIDATION SUMMARIES
# ════════════════════════════════════════════════════════════════════

def build_validation_summary(validation_dict: dict) -> dict:
    """
    Produce a normalised validation summary dict from a stored
    ValidationResult dict (as returned by load_validation_result_dict).

    Returns
    -------
    {
        validation_id       : str,
        status              : str,
        total_errors        : int,
        total_warnings      : int,
        stages_passed       : int,
        stages_failed       : int,
        stages_skipped      : int,
        total_rows          : int,
        total_columns       : int,
        duration_ms         : float,
        may_proceed         : bool,
        stage_breakdown     : list[dict],   — one entry per stage
        error_list          : list[dict],   — first 20 errors
        warning_list        : list[dict],   — first 20 warnings
    }
    """
    if not validation_dict:
        return _empty_validation_summary()

    stage_results = validation_dict.get("stage_results", [])

    stages_passed  = sum(1 for s in stage_results if s.get("status") == "passed")
    stages_failed  = sum(1 for s in stage_results if s.get("status") == "failed")
    stages_skipped = sum(1 for s in stage_results if s.get("status") == "skipped")

    all_errors   = []
    all_warnings = []
    for s in stage_results:
        all_errors.extend(s.get("errors", []))
        all_warnings.extend(s.get("warnings", []))

    status = validation_dict.get("status", "failed")

    return {
        "validation_id":   validation_dict.get("validation_id", ""),
        "status":          status,
        "total_errors":    validation_dict.get("total_errors", len(all_errors)),
        "total_warnings":  validation_dict.get("total_warnings", len(all_warnings)),
        "stages_passed":   stages_passed,
        "stages_failed":   stages_failed,
        "stages_skipped":  stages_skipped,
        "total_rows":      validation_dict.get("total_rows", 0),
        "total_columns":   validation_dict.get("total_columns", 0),
        "duration_ms":     validation_dict.get("duration_ms", 0.0),
        "may_proceed":     status in ("passed", "warning"),
        "stage_breakdown": stage_results,
        "error_list":      all_errors[:20],
        "warning_list":    all_warnings[:20],
    }


def _empty_validation_summary() -> dict:
    return {
        "validation_id":  "",
        "status":         "pending",
        "total_errors":   0,
        "total_warnings": 0,
        "stages_passed":  0,
        "stages_failed":  0,
        "stages_skipped": 0,
        "total_rows":     0,
        "total_columns":  0,
        "duration_ms":    0.0,
        "may_proceed":    False,
        "stage_breakdown": [],
        "error_list":      [],
        "warning_list":    [],
    }


def build_validation_kpi_cards(validation_summary: dict) -> list[dict]:
    """Build a KPI card list from a validation summary dict."""
    status   = validation_summary.get("status", "pending")
    errors   = validation_summary.get("total_errors", 0)
    warnings = validation_summary.get("total_warnings", 0)
    passed   = validation_summary.get("stages_passed", 0)
    failed   = validation_summary.get("stages_failed", 0)
    rows     = validation_summary.get("total_rows", 0)
    cols     = validation_summary.get("total_columns", 0)
    ms       = validation_summary.get("duration_ms", 0.0)

    is_pass = status in ("passed", "warning")

    return [
        format_kpi_card(
            "Validation Status", status.replace("_", " ").title(),
            icon="✅" if is_pass else "❌",
            badge_label="Pass" if is_pass else "Fail",
            badge_type="success" if is_pass else "danger",
        ),
        format_kpi_card("Errors",         fmt_number(errors),
                        icon="❌", badge_label=f"{errors} blocking" if errors else "None",
                        badge_type="danger" if errors else "success"),
        format_kpi_card("Warnings",       fmt_number(warnings),
                        icon="⚠️", badge_label=f"{warnings} advisory" if warnings else "None",
                        badge_type="warning" if warnings else "neutral"),
        format_kpi_card("Stages Passed",  fmt_number(passed),  icon="✓"),
        format_kpi_card("Stages Failed",  fmt_number(failed),  icon="✕",
                        badge_type="danger" if failed else "neutral"),
        format_kpi_card("Total Rows",     fmt_number(rows),    icon="📋"),
        format_kpi_card("Total Columns",  fmt_number(cols),    icon="⊞"),
        format_kpi_card("Duration",       f"{ms:.0f} ms",      icon="⏱"),
    ]


# ════════════════════════════════════════════════════════════════════
# STAGING BATCH SUMMARIES
# ════════════════════════════════════════════════════════════════════

def build_batch_summary(batch_dict: dict) -> dict:
    """
    Produce a normalised batch summary dict from a StagingBatch.to_dict()
    snapshot.

    Returns
    -------
    {
        batch_id         : str,
        dataset_type_id  : str,
        label            : str,
        workflow_id      : str,
        payroll_cycle    : str,
        company_id       : str,
        country          : str,
        record_count     : int,
        status           : str,
        is_preview_ready : bool,
        staged_at        : str,
        validation_summary: dict,
    }
    """
    return {
        "batch_id":          batch_dict.get("batch_id", ""),
        "dataset_type_id":   batch_dict.get("dataset_type_id", ""),
        "label":             batch_dict.get("label", ""),
        "workflow_id":       batch_dict.get("workflow_id", ""),
        "payroll_cycle":     fmt_payroll_cycle(batch_dict.get("payroll_cycle")),
        "company_id":        batch_dict.get("company_id", ""),
        "country":           batch_dict.get("country", ""),
        "record_count":      batch_dict.get("record_count", 0),
        "status":            batch_dict.get("status", "pending"),
        "is_preview_ready":  batch_dict.get("status") == "ready_for_preview",
        "staged_at":         batch_dict.get("staged_at") or "—",
        "validation_summary": batch_dict.get("validation_summary", {}),
    }


def build_batch_kpi_cards(batch_summary: dict, validation_summary: dict) -> list[dict]:
    """Build a KPI card list for a staged batch review panel."""
    records     = batch_summary.get("record_count", 0)
    status      = batch_summary.get("status", "pending")
    is_ready    = batch_summary.get("is_preview_ready", False)
    errors      = validation_summary.get("total_errors", 0)
    warnings    = validation_summary.get("total_warnings", 0)
    rows        = validation_summary.get("total_rows", 0)
    cycle       = batch_summary.get("payroll_cycle", "—")
    company     = batch_summary.get("company_id", "—")

    return [
        format_kpi_card("Staged Records",  fmt_number(records), icon="📦",
                        badge_label="Preview Ready" if is_ready else status.replace("_", " ").title(),
                        badge_type="success" if is_ready else "info"),
        format_kpi_card("Validation Errors",   fmt_number(errors),
                        icon="❌", badge_type="danger" if errors else "success",
                        badge_label="Clean" if not errors else f"{errors} issues"),
        format_kpi_card("Validation Warnings", fmt_number(warnings),
                        icon="⚠️", badge_type="warning" if warnings else "neutral"),
        format_kpi_card("Source Rows",     fmt_number(rows),    icon="📋"),
        format_kpi_card("Payroll Cycle",   cycle,               icon="📅"),
        format_kpi_card("Company",         company,             icon="🏢"),
    ]


# ════════════════════════════════════════════════════════════════════
# WORKFLOW SUMMARIES
# ════════════════════════════════════════════════════════════════════

def build_workflow_summary(workflow_records: list[dict]) -> dict:
    """
    Aggregate a list of WorkflowRecord dicts into an operational summary.

    Returns
    -------
    {
        total            : int,
        completed        : int,
        in_progress      : int,
        blocked          : int,
        failed           : int,
        not_started      : int,
        completion_rate  : float,
        avg_progress_pct : float,
        by_status        : dict[status → count],
        by_workflow_type : dict[workflow_id → count],
    }
    """
    total = len(workflow_records)
    if not total:
        return {
            "total": 0, "completed": 0, "in_progress": 0,
            "blocked": 0, "failed": 0, "not_started": 0,
            "completion_rate": 0.0, "avg_progress_pct": 0.0,
            "by_status": {}, "by_workflow_type": {},
        }

    by_status: dict[str, int] = {}
    by_type:   dict[str, int] = {}
    progress_total = 0.0

    for r in workflow_records:
        st = r.get("status", "not_started")
        by_status[st] = by_status.get(st, 0) + 1
        wt = r.get("workflow_id", "unknown")
        by_type[wt] = by_type.get(wt, 0) + 1
        progress_total += r.get("progress_percent", 0.0)

    completed   = by_status.get("completed", 0)
    rate        = round((completed / total) * 100, 1)
    avg_prog    = round(progress_total / total, 1)

    return {
        "total":            total,
        "completed":        completed,
        "in_progress":      by_status.get("in_progress", 0),
        "blocked":          by_status.get("blocked", 0),
        "failed":           by_status.get("failed", 0),
        "not_started":      by_status.get("not_started", 0),
        "completion_rate":  rate,
        "avg_progress_pct": avg_prog,
        "by_status":        by_status,
        "by_workflow_type": by_type,
    }


def build_workflow_kpi_cards(workflow_summary: dict) -> list[dict]:
    """Build a KPI card list from a workflow summary dict."""
    total    = workflow_summary.get("total", 0)
    done     = workflow_summary.get("completed", 0)
    active   = workflow_summary.get("in_progress", 0)
    blocked  = workflow_summary.get("blocked", 0)
    failed   = workflow_summary.get("failed", 0)
    rate     = workflow_summary.get("completion_rate", 0.0)
    avg_prog = workflow_summary.get("avg_progress_pct", 0.0)

    return [
        format_kpi_card("Total Workflows",  fmt_number(total),  icon="⚙️"),
        format_kpi_card("Completed",        fmt_number(done),   icon="✅",
                        badge_type="success"),
        format_kpi_card("In Progress",      fmt_number(active), icon="🔄",
                        badge_type="info"),
        format_kpi_card("Blocked",          fmt_number(blocked),icon="🚫",
                        badge_label="Action Required" if blocked else None,
                        badge_type="danger"),
        format_kpi_card("Failed",           fmt_number(failed), icon="❌",
                        badge_type="danger" if failed else "neutral"),
        format_kpi_card("Completion Rate",  fmt_percentage(rate), icon="📊"),
        format_kpi_card("Avg Progress",     fmt_percentage(avg_prog), icon="📈"),
    ]


# ════════════════════════════════════════════════════════════════════
# FIELD MAPPING SUMMARY
# ════════════════════════════════════════════════════════════════════

def build_field_mapping_summary(
    source_columns: list[str],
    mapped_columns: list[str],
    required_columns: list[str],
) -> dict:
    """
    Produce a field mapping coverage summary.

    Parameters
    ----------
    source_columns   : Columns present in the uploaded file.
    mapped_columns   : Columns successfully mapped to internal fields.
    required_columns : Columns required by the contract.

    Returns
    -------
    {
        source_count        : int,
        mapped_count        : int,
        unmapped_count      : int,
        required_count      : int,
        required_present    : int,
        required_missing    : list[str],
        extra_columns       : list[str],
        mapping_coverage_pct: float,
    }
    """
    source_set   = set(source_columns)
    mapped_set   = set(mapped_columns)
    required_set = set(required_columns)

    unmapped          = source_set - mapped_set
    required_present  = required_set & source_set
    required_missing  = required_set - source_set
    extra             = source_set - required_set - mapped_set

    coverage = round((len(mapped_set) / len(source_set)) * 100, 1) if source_set else 0.0

    return {
        "source_count":         len(source_set),
        "mapped_count":         len(mapped_set),
        "unmapped_count":       len(unmapped),
        "required_count":       len(required_set),
        "required_present":     len(required_present),
        "required_missing":     sorted(required_missing),
        "extra_columns":        sorted(extra),
        "mapping_coverage_pct": coverage,
    }


def build_field_mapping_kpi_cards(mapping_summary: dict) -> list[dict]:
    """Build a KPI card list from a field mapping summary."""
    src     = mapping_summary.get("source_count", 0)
    mapped  = mapping_summary.get("mapped_count", 0)
    missing = mapping_summary.get("required_missing", [])
    cov     = mapping_summary.get("mapping_coverage_pct", 0.0)

    return [
        format_kpi_card("Source Columns",  fmt_number(src),    icon="⊞"),
        format_kpi_card("Mapped Columns",  fmt_number(mapped), icon="🔗",
                        badge_type="success" if not missing else "warning"),
        format_kpi_card("Missing Required",fmt_number(len(missing)), icon="⚠️",
                        badge_label="All Present" if not missing else f"{len(missing)} missing",
                        badge_type="success" if not missing else "danger"),
        format_kpi_card("Mapping Coverage",fmt_percentage(cov), icon="📊"),
    ]


# ════════════════════════════════════════════════════════════════════
# OPERATIONS DASHBOARD SUMMARY
# ════════════════════════════════════════════════════════════════════

def build_operations_summary(
    workflow_summary:   dict,
    upload_summary:     dict,
    validation_summary: dict,
) -> dict:
    """
    Combine workflow, upload, and validation summaries into a single
    operations dashboard dict.

    Returns a flat summary dict for the dashboard header panel.
    """
    return {
        # Workflow
        "workflows_total":      workflow_summary.get("total", 0),
        "workflows_completed":  workflow_summary.get("completed", 0),
        "workflows_blocked":    workflow_summary.get("blocked", 0),
        "workflow_completion_rate": workflow_summary.get("completion_rate", 0.0),
        # Upload
        "files_total":          upload_summary.get("total_files", 0),
        "files_validated":      upload_summary.get("validated_count", 0),
        "files_failed":         upload_summary.get("failed_count", 0),
        "total_rows_ingested":  upload_summary.get("total_rows", 0),
        # Validation
        "validation_errors":    validation_summary.get("total_errors", 0),
        "validation_warnings":  validation_summary.get("total_warnings", 0),
        "validation_passed":    validation_summary.get("may_proceed", False),
    }


def build_operations_kpi_cards(ops_summary: dict) -> list[dict]:
    """Build the top-level operations dashboard KPI card grid."""
    return [
        format_kpi_card("Workflows Total",
                        fmt_number(ops_summary.get("workflows_total", 0)), icon="⚙️"),
        format_kpi_card("Completed",
                        fmt_number(ops_summary.get("workflows_completed", 0)),
                        icon="✅", badge_type="success"),
        format_kpi_card("Completion Rate",
                        fmt_percentage(ops_summary.get("workflow_completion_rate", 0.0)),
                        icon="📊"),
        format_kpi_card("Blocked Workflows",
                        fmt_number(ops_summary.get("workflows_blocked", 0)),
                        icon="🚫",
                        badge_label="Action Required" if ops_summary.get("workflows_blocked") else None,
                        badge_type="danger"),
        format_kpi_card("Files Ingested",
                        fmt_number(ops_summary.get("files_total", 0)), icon="📁"),
        format_kpi_card("Rows Processed",
                        fmt_number(ops_summary.get("total_rows_ingested", 0)), icon="📋"),
        format_kpi_card("Validation Errors",
                        fmt_number(ops_summary.get("validation_errors", 0)),
                        icon="❌",
                        badge_label="Clean" if not ops_summary.get("validation_errors") else None,
                        badge_type="success" if not ops_summary.get("validation_errors") else "danger"),
    ]
