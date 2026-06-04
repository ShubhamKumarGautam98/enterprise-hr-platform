"""
core/preview/preview_formatter.py
───────────────────────────────────
Reusable formatting helpers for the preview runtime.

Converts raw staged record dicts and validation/workflow data into
display-ready structures consumed by enterprise tables, KPI cards,
and dashboard widgets.

Design principles
──────────────────
- Pure functions — no I/O, no Streamlit coupling, no side effects.
- All inputs are plain dicts (as stored in StagingBatch.records).
- All outputs are plain dicts / strings ready for HTML rendering.
- NO business calculations. NO payroll logic. NO reconciliation logic.
"""

from __future__ import annotations

from datetime import datetime, date
from typing import Any, Optional


# ════════════════════════════════════════════════════════════════════
# SCALAR FORMATTERS
# ════════════════════════════════════════════════════════════════════

def fmt_currency(
    value: Any,
    currency: str = "",
    decimal_places: int = 2,
) -> str:
    """
    Format a numeric value as a currency string.

    Examples
    --------
    fmt_currency(12345.6, "SGD")  →  "SGD 12,345.60"
    fmt_currency(None)             →  "—"
    """
    if value is None or value == "":
        return "—"
    try:
        num = float(value)
        formatted = f"{num:,.{decimal_places}f}"
        return f"{currency} {formatted}".strip() if currency else formatted
    except (TypeError, ValueError):
        return str(value)


def fmt_percentage(value: Any, decimal_places: int = 1) -> str:
    """
    Format a numeric value as a percentage string.

    Examples
    --------
    fmt_percentage(87.3)   →  "87.3%"
    fmt_percentage(None)   →  "—"
    """
    if value is None or value == "":
        return "—"
    try:
        return f"{float(value):.{decimal_places}f}%"
    except (TypeError, ValueError):
        return str(value)


def fmt_date(value: Any, fmt: str = "%d %b %Y") -> str:
    """
    Format an ISO date string, date, or datetime to a display string.

    Examples
    --------
    fmt_date("2024-07-15")  →  "15 Jul 2024"
    fmt_date(None)           →  "—"
    """
    if value is None or value == "":
        return "—"
    if isinstance(value, datetime):
        return value.strftime(fmt)
    if isinstance(value, date):
        return value.strftime(fmt)
    if isinstance(value, str):
        for iso_fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(value[:len(iso_fmt)], iso_fmt).strftime(fmt)
            except ValueError:
                continue
    return str(value)


def fmt_number(value: Any, decimal_places: int = 0) -> str:
    """
    Format a number with thousand separators.

    Examples
    --------
    fmt_number(12345)    →  "12,345"
    fmt_number(None)     →  "—"
    """
    if value is None or value == "":
        return "—"
    try:
        num = float(value)
        if decimal_places == 0:
            return f"{int(num):,}"
        return f"{num:,.{decimal_places}f}"
    except (TypeError, ValueError):
        return str(value)


def fmt_str(value: Any, fallback: str = "—") -> str:
    """Return str(value) or fallback if None/empty."""
    if value is None or value == "":
        return fallback
    return str(value).strip()


def fmt_status_badge(status: str) -> str:
    """
    Convert a raw status string to a badge-formatted string.

    Badge format understood by enterprise_table: "type:Label"

    Covers workflow, validation, staging, upload, and payroll statuses.
    """
    _MAP: dict[str, tuple[str, str]] = {
        # Workflow
        "not_started":     ("neutral", "Not Started"),
        "in_progress":     ("info",    "In Progress"),
        "completed":       ("success", "Completed"),
        "blocked":         ("danger",  "Blocked"),
        "review_required": ("warning", "Review Required"),
        "failed":          ("danger",  "Failed"),
        # Validation
        "passed":          ("success", "Passed"),
        "warning":         ("warning", "Warning"),
        "skipped":         ("neutral", "Skipped"),
        # Staging
        "pending":         ("neutral", "Pending"),
        "staging":         ("info",    "Staging"),
        "staged":          ("info",    "Staged"),
        "ready_for_preview": ("success", "Ready"),
        "expired":         ("neutral", "Expired"),
        # Upload
        "processing":      ("info",    "Processing"),
        "validated":       ("success", "Validated"),
        "archived":        ("neutral", "Archived"),
        # Payroll
        "draft":           ("neutral", "Draft"),
        "approved":        ("success", "Approved"),
        "processed":       ("info",    "Processed"),
        "paid":            ("success", "Paid"),
        "cancelled":       ("danger",  "Cancelled"),
        # Employee
        "active":          ("success", "Active"),
        "inactive":        ("neutral", "Inactive"),
        "terminated":      ("danger",  "Terminated"),
        "on_leave":        ("warning", "On Leave"),
        # Leave
        "rejected":        ("danger",  "Rejected"),
    }
    key = str(status).lower().strip()
    badge_type, label = _MAP.get(key, ("neutral", status.replace("_", " ").title()))
    return f"{badge_type}:{label}"


def fmt_payroll_cycle(value: Any) -> str:
    """
    Format YYYY-MM payroll cycle to human label.

    Examples
    --------
    fmt_payroll_cycle("2024-07")  →  "Jul 2024"
    """
    if not value:
        return "—"
    s = str(value).strip()
    try:
        dt = datetime.strptime(s, "%Y-%m")
        return dt.strftime("%b %Y")
    except ValueError:
        return s


def fmt_file_size(size_bytes: Any) -> str:
    """
    Format a byte count to a human-readable size string.

    Examples
    --------
    fmt_file_size(1048576)  →  "1.0 MB"
    """
    if size_bytes is None:
        return "—"
    try:
        b = int(size_bytes)
    except (TypeError, ValueError):
        return str(size_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if b < 1024:
            return f"{b:.1f} {unit}" if unit != "B" else f"{b} B"
        b //= 1024
    return f"{b:.1f} TB"


# ════════════════════════════════════════════════════════════════════
# RECORD ROW FORMATTERS
# ════════════════════════════════════════════════════════════════════

def format_payroll_row(record: dict, currency: str = "") -> dict[str, str]:
    """
    Format a PayrollRecord dict into a display-ready table row dict.

    Returns a flat dict of string values keyed by column name,
    ready for render_enterprise_table() rows.
    """
    currency = currency or record.get("currency", "")
    return {
        "employee_id":    fmt_str(record.get("employee_id")),
        "payroll_cycle":  fmt_payroll_cycle(record.get("payroll_cycle")),
        "basic_salary":   fmt_currency(record.get("basic_salary"),   currency),
        "gross_salary":   fmt_currency(record.get("gross_salary"),   currency),
        "net_salary":     fmt_currency(record.get("net_salary"),     currency),
        "deductions":     fmt_currency(record.get("deductions_total"), currency),
        "allowances":     fmt_currency(record.get("allowances_total"), currency),
        "overtime":       fmt_currency(record.get("overtime_pay"),   currency),
        "bonus":          fmt_currency(record.get("bonus"),          currency),
        "income_tax":     fmt_currency(record.get("income_tax"),     currency),
        "employee_cpf":   fmt_currency(record.get("employee_cpf"),   currency),
        "employer_cpf":   fmt_currency(record.get("employer_cpf"),   currency),
        "payment_date":   fmt_date(record.get("payment_date")),
        "payment_method": fmt_str(record.get("payment_method")),
        "status":         fmt_status_badge(record.get("payroll_status", "")),
        "provider":       fmt_str(record.get("payroll_provider")),
    }


def format_employee_row(record: dict) -> dict[str, str]:
    """
    Format an EmployeeRecord dict into a display-ready table row dict.
    """
    return {
        "employee_id":       fmt_str(record.get("employee_id")),
        "full_name":         fmt_str(record.get("full_name")),
        "department":        fmt_str(record.get("department")),
        "job_title":         fmt_str(record.get("job_title")),
        "employment_status": fmt_status_badge(record.get("employment_status", "")),
        "employment_type":   fmt_str(record.get("employment_type", "")).replace("_", " ").title(),
        "hire_date":         fmt_date(record.get("hire_date")),
        "work_country":      fmt_str(record.get("work_country")),
        "currency":          fmt_str(record.get("currency")),
        "bank_code":         fmt_str(record.get("bank_code")),
        "national_id":       fmt_str(record.get("national_id")),
    }


def format_leave_row(record: dict) -> dict[str, str]:
    """
    Format a LeaveRecord dict into a display-ready table row dict.
    """
    return {
        "employee_id":   fmt_str(record.get("employee_id")),
        "leave_type":    fmt_str(record.get("leave_type", "")).replace("_", " ").title(),
        "leave_status":  fmt_status_badge(record.get("leave_status", "")),
        "start_date":    fmt_date(record.get("start_date")),
        "end_date":      fmt_date(record.get("end_date")),
        "days_taken":    fmt_number(record.get("days_taken"), decimal_places=1),
        "is_unpaid":     "Yes" if record.get("is_unpaid") else "No",
        "payroll_cycle": fmt_payroll_cycle(record.get("payroll_cycle")),
        "applied_by":    fmt_str(record.get("applied_by")),
        "approved_by":   fmt_str(record.get("approved_by")),
    }


def format_workflow_row(record: dict) -> dict[str, str]:
    """
    Format a WorkflowRecord dict into a display-ready table row dict.
    """
    return {
        "workflow_title":   fmt_str(record.get("workflow_title")),
        "company_id":       fmt_str(record.get("company_id")),
        "country":          fmt_str(record.get("country")),
        "payroll_cycle":    fmt_payroll_cycle(record.get("payroll_cycle")),
        "status":           fmt_status_badge(record.get("status", "")),
        "current_step":     fmt_str(record.get("current_step_id", "")).replace("_", " ").title(),
        "progress":         fmt_percentage(record.get("progress_percent")),
        "started_at":       fmt_date(record.get("started_at")),
        "completed_at":     fmt_date(record.get("completed_at")),
        "initiated_by":     fmt_str(record.get("initiated_by")),
    }


def format_upload_row(record: dict) -> dict[str, str]:
    """
    Format an UploadRecord dict into a display-ready table row dict.
    """
    return {
        "filename":         fmt_str(record.get("original_filename") or record.get("filename")),
        "file_type":        fmt_str(record.get("file_type", "")).upper(),
        "file_size":        fmt_file_size(record.get("file_size_bytes")),
        "upload_status":    fmt_status_badge(record.get("upload_status", "")),
        "workflow_id":      fmt_str(record.get("workflow_id")),
        "payroll_cycle":    fmt_payroll_cycle(record.get("payroll_cycle")),
        "company_id":       fmt_str(record.get("company_id")),
        "provider":         fmt_str(record.get("payroll_provider")),
        "row_count":        fmt_number(record.get("row_count")),
        "error_count":      fmt_number(record.get("error_count")),
        "upload_time":      fmt_date(record.get("upload_time")),
        "uploaded_by":      fmt_str(record.get("uploaded_by")),
    }


# ════════════════════════════════════════════════════════════════════
# VALIDATION RESULT FORMATTERS
# ════════════════════════════════════════════════════════════════════

def format_validation_error_row(error: dict) -> dict[str, str]:
    """Format a ValidationError dict into a table row."""
    return {
        "rule_id":    fmt_str(error.get("rule_id")),
        "message":    fmt_str(error.get("message")),
        "column":     fmt_str(error.get("column_name")),
        "row":        fmt_number(error.get("row_index")) if error.get("row_index") is not None else "—",
        "severity":   fmt_status_badge(error.get("severity", "error")),
        "type":       fmt_str(error.get("validation_type", "")).title(),
    }


def format_stage_result_row(stage: dict) -> dict[str, str]:
    """Format a StageResult dict into a table row."""
    return {
        "stage":       fmt_str(stage.get("stage_id", "")).replace("_", " ").title(),
        "status":      fmt_status_badge(stage.get("status", "")),
        "errors":      fmt_number(stage.get("error_count")),
        "warnings":    fmt_number(stage.get("warning_count")),
        "duration_ms": f"{stage.get('duration_ms', 0):.0f} ms",
    }


# ════════════════════════════════════════════════════════════════════
# BATCH-LEVEL FORMATTERS
# ════════════════════════════════════════════════════════════════════

_ROW_FORMATTERS = {
    "PAYROLL_INPUT_RECORDS":        format_payroll_row,
    "PAYROLL_RECONCILIATION_RECORDS": format_payroll_row,
    "EMPLOYEE_MASTER_RECORDS":      format_employee_row,
    "LEAVE_RECORDS":                format_leave_row,
    "WORKFLOW_AUDIT_RECORDS":       format_workflow_row,
}


def format_batch_preview_rows(
    records: list[dict],
    dataset_type_id: str,
    limit: int = 20,
    currency: str = "",
) -> list[dict[str, str]]:
    """
    Format up to `limit` records from a staged batch into display-ready rows.

    Automatically selects the correct row formatter based on dataset_type_id.
    Falls back to a passthrough formatter for unknown types.

    Parameters
    ----------
    records         : Raw record dicts from StagingBatch.records.
    dataset_type_id : Determines which formatter to apply.
    limit           : Maximum rows to return (default 20).
    currency        : Optional currency override for monetary columns.
    """
    formatter = _ROW_FORMATTERS.get(dataset_type_id)
    if formatter is None:
        # Passthrough: stringify all values
        return [
            {k: fmt_str(v) for k, v in row.items()}
            for row in records[:limit]
        ]

    formatted = []
    for row in records[:limit]:
        if dataset_type_id in ("PAYROLL_INPUT_RECORDS", "PAYROLL_RECONCILIATION_RECORDS") and currency:
            formatted.append(formatter(row, currency=currency))
        else:
            formatted.append(formatter(row))
    return formatted


# ════════════════════════════════════════════════════════════════════
# COLUMN DEFINITION HELPERS
# ════════════════════════════════════════════════════════════════════

# Pre-built column definitions for each dataset type, ready for
# render_enterprise_table(columns=...).

PAYROLL_PREVIEW_COLUMNS: list[dict] = [
    {"key": "employee_id",  "label": "Employee ID",    "cell_type": "text",   "width": "120px"},
    {"key": "payroll_cycle","label": "Cycle",           "cell_type": "text",   "width": "100px"},
    {"key": "basic_salary", "label": "Basic Salary",   "cell_type": "number", "width": "130px"},
    {"key": "gross_salary", "label": "Gross Salary",   "cell_type": "number", "width": "130px"},
    {"key": "deductions",   "label": "Deductions",     "cell_type": "number", "width": "120px"},
    {"key": "net_salary",   "label": "Net Salary",     "cell_type": "number", "width": "130px"},
    {"key": "income_tax",   "label": "Income Tax",     "cell_type": "number", "width": "120px"},
    {"key": "payment_date", "label": "Payment Date",   "cell_type": "date",   "width": "120px"},
    {"key": "status",       "label": "Status",         "cell_type": "badge",  "width": "120px", "align": "center"},
]

EMPLOYEE_PREVIEW_COLUMNS: list[dict] = [
    {"key": "employee_id",       "label": "Employee ID",  "cell_type": "text",  "width": "120px"},
    {"key": "full_name",         "label": "Name",         "cell_type": "text"},
    {"key": "department",        "label": "Department",   "cell_type": "text"},
    {"key": "job_title",         "label": "Job Title",    "cell_type": "text"},
    {"key": "employment_status", "label": "Status",       "cell_type": "badge", "width": "120px", "align": "center"},
    {"key": "employment_type",   "label": "Type",         "cell_type": "text",  "width": "110px"},
    {"key": "hire_date",         "label": "Hire Date",    "cell_type": "date",  "width": "120px"},
    {"key": "work_country",      "label": "Country",      "cell_type": "text",  "width": "90px"},
]

LEAVE_PREVIEW_COLUMNS: list[dict] = [
    {"key": "employee_id",  "label": "Employee ID",  "cell_type": "text",   "width": "120px"},
    {"key": "leave_type",   "label": "Leave Type",   "cell_type": "text",   "width": "140px"},
    {"key": "leave_status", "label": "Status",       "cell_type": "badge",  "width": "120px", "align": "center"},
    {"key": "start_date",   "label": "Start Date",   "cell_type": "date",   "width": "120px"},
    {"key": "end_date",     "label": "End Date",     "cell_type": "date",   "width": "120px"},
    {"key": "days_taken",   "label": "Days",         "cell_type": "number", "width": "80px"},
    {"key": "is_unpaid",    "label": "Unpaid",       "cell_type": "text",   "width": "80px"},
    {"key": "payroll_cycle","label": "Cycle",        "cell_type": "text",   "width": "100px"},
]

WORKFLOW_PREVIEW_COLUMNS: list[dict] = [
    {"key": "workflow_title", "label": "Workflow",     "cell_type": "text"},
    {"key": "company_id",     "label": "Company",      "cell_type": "text",   "width": "130px"},
    {"key": "payroll_cycle",  "label": "Cycle",        "cell_type": "text",   "width": "100px"},
    {"key": "status",         "label": "Status",       "cell_type": "badge",  "width": "140px", "align": "center"},
    {"key": "current_step",   "label": "Current Step", "cell_type": "text",   "width": "140px"},
    {"key": "progress",       "label": "Progress",     "cell_type": "number", "width": "90px"},
    {"key": "started_at",     "label": "Started",      "cell_type": "date",   "width": "120px"},
    {"key": "initiated_by",   "label": "Initiated By", "cell_type": "text",   "width": "160px"},
]

UPLOAD_PREVIEW_COLUMNS: list[dict] = [
    {"key": "filename",      "label": "File",         "cell_type": "text"},
    {"key": "file_type",     "label": "Type",         "cell_type": "text",  "width": "70px"},
    {"key": "file_size",     "label": "Size",         "cell_type": "text",  "width": "90px"},
    {"key": "upload_status", "label": "Status",       "cell_type": "badge", "width": "130px", "align": "center"},
    {"key": "row_count",     "label": "Rows",         "cell_type": "number","width": "80px"},
    {"key": "error_count",   "label": "Errors",       "cell_type": "number","width": "80px"},
    {"key": "payroll_cycle", "label": "Cycle",        "cell_type": "text",  "width": "100px"},
    {"key": "upload_time",   "label": "Uploaded",     "cell_type": "date",  "width": "130px"},
    {"key": "uploaded_by",   "label": "By",           "cell_type": "text",  "width": "160px"},
]

VALIDATION_ERROR_COLUMNS: list[dict] = [
    {"key": "rule_id",  "label": "Rule",     "cell_type": "text",   "width": "200px"},
    {"key": "message",  "label": "Message",  "cell_type": "text"},
    {"key": "column",   "label": "Column",   "cell_type": "text",   "width": "140px"},
    {"key": "row",      "label": "Row",      "cell_type": "number", "width": "70px"},
    {"key": "severity", "label": "Severity", "cell_type": "badge",  "width": "110px", "align": "center"},
    {"key": "type",     "label": "Type",     "cell_type": "text",   "width": "110px"},
]

STAGE_RESULT_COLUMNS: list[dict] = [
    {"key": "stage",       "label": "Stage",    "cell_type": "text"},
    {"key": "status",      "label": "Status",   "cell_type": "badge",  "width": "120px", "align": "center"},
    {"key": "errors",      "label": "Errors",   "cell_type": "number", "width": "80px"},
    {"key": "warnings",    "label": "Warnings", "cell_type": "number", "width": "90px"},
    {"key": "duration_ms", "label": "Duration", "cell_type": "text",   "width": "100px"},
]


_COLUMNS_BY_TYPE: dict[str, list[dict]] = {
    "PAYROLL_INPUT_RECORDS":          PAYROLL_PREVIEW_COLUMNS,
    "PAYROLL_RECONCILIATION_RECORDS": PAYROLL_PREVIEW_COLUMNS,
    "EMPLOYEE_MASTER_RECORDS":        EMPLOYEE_PREVIEW_COLUMNS,
    "LEAVE_RECORDS":                  LEAVE_PREVIEW_COLUMNS,
    "WORKFLOW_AUDIT_RECORDS":         WORKFLOW_PREVIEW_COLUMNS,
}


def get_preview_columns(dataset_type_id: str) -> list[dict]:
    """Return the correct column definition list for a dataset type."""
    return _COLUMNS_BY_TYPE.get(dataset_type_id, [])


# ════════════════════════════════════════════════════════════════════
# KPI CARD FORMATTERS
# ════════════════════════════════════════════════════════════════════

def format_kpi_card(
    title: str,
    value: Any,
    *,
    delta: Optional[str] = None,
    delta_positive: Optional[bool] = None,
    icon: Optional[str] = None,
    badge_label: Optional[str] = None,
    badge_type: str = "neutral",
    subtitle: Optional[str] = None,
) -> dict:
    """
    Build a dict ready for render_kpi_card(**card).

    Centralises KPI card construction so all preview surfaces
    use a consistent API.
    """
    card: dict = {"title": title, "value": str(value)}
    if delta is not None:
        card["delta"] = delta
        card["delta_positive"] = delta_positive
    if icon:
        card["icon"] = icon
    if badge_label:
        card["badge_label"] = badge_label
        card["badge_type"] = badge_type
    if subtitle:
        card["subtitle"] = subtitle
    return card
