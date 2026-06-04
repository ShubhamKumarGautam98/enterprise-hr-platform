"""
core/business_logic/cost_report/cost_ui_contracts.py
──────────────────────────────────────────────────────
Standardized UI rendering payload contracts for the Cost Report module.

All dataclasses are pure data containers.
NO rendering logic.  NO Streamlit imports.
Consumed by component runtime files to drive st.* calls.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


# ── KPI ───────────────────────────────────────────────────────────────────────

@dataclass
class KPIItem:
    """Single KPI card payload."""
    title:    str
    value:    str
    icon:     str
    subtitle: str = ""
    trend:    str = ""          # "up" | "down" | "neutral" | ""
    status:   str = "neutral"   # "ok" | "warn" | "error" | "neutral"


# ── Review ────────────────────────────────────────────────────────────────────

@dataclass
class ReviewCard:
    """Single smart review finding payload."""
    id:             str
    title:          str
    category:       str
    severity:       str         # high | medium | low | info
    body:           str
    evidence:       str = ""
    recommendation: str = ""
    employee_id:    str = ""
    insight_type:   str = ""
    resolved:       bool = False


# ── Governance ────────────────────────────────────────────────────────────────

@dataclass
class GovernanceAlert:
    """Single governance issue payload."""
    category:        str
    message:         str
    suggested_action: str = ""
    severity:        str = "error"    # error | warning | info
    column_name:     str = ""
    row_number:      int = -1


@dataclass
class GovernanceSummary:
    """Aggregate governance state payload."""
    workflow_state:  str
    label:           str
    icon:            str
    css_class:       str
    description:     str
    blocker_count:   int = 0
    critical_count:  int = 0
    warning_count:   int = 0
    is_exportable:   bool = False
    issue_summary:   str = ""


# ── Export ────────────────────────────────────────────────────────────────────

@dataclass
class ExportArtifact:
    """Export workbook payload."""
    filename:       str
    file_bytes:     bytes | None
    period:         str
    report_type:    str
    company_count:  int = 0
    sheet_count:    int = 0
    mime:           str = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    is_ready:       bool = False
    error_message:  str = ""


# ── Audit ─────────────────────────────────────────────────────────────────────

@dataclass
class AuditTimelineItem:
    """Single audit timeline entry payload."""
    timestamp:  str
    actor:      str
    action:     str
    detail:     str
    severity:   str = "info"    # info | warning | error | success
    icon:       str = ""

    def __post_init__(self):
        if not self.icon:
            self.icon = {
                "info":    "ℹ️",
                "warning": "⚠️",
                "error":   "❌",
                "success": "✅",
            }.get(self.severity, "ℹ️")


# ── Preview ───────────────────────────────────────────────────────────────────

@dataclass
class PreviewPayload:
    """Structured payload for the preview runtime."""
    period:          str
    company:         str
    available_periods:  list[str] = field(default_factory=list)
    available_companies: list[str] = field(default_factory=list)
    has_matrix:      bool = False
    has_recon:       bool = False
    has_flags:       bool = False
    has_accruals:    bool = False
    meta_hc:         int  = 0
    meta_cc_hc:      float = 0.0


# ── Upload ────────────────────────────────────────────────────────────────────

@dataclass
class UploadPayload:
    """Structured payload returned by the upload runtime."""
    payroll_files:      list    = field(default_factory=list)
    pivot_file:         Any     = None
    mpc_file:           Any     = None
    report_type:        str     = "Full Month"
    net_pay_col:        str     = "NETT WAGES"
    pay_header_row:     int     = 6
    is_ready:           bool    = False     # True only when all required files present