"""
core/business_logic/cost_report/cost_audit.py
──────────────────────────────────────────────
Enterprise Audit Runtime Engine for Cost Report.

Responsibilities
────────────────
- Build structured AuditEntry records for processing events
- Build export audit trail
- Build workflow transition audit trail
- Provide builder helpers for all standard runtime events

NO Streamlit.  NO rendering.  NO business logic.
All audit records are immutable after creation.
"""

from __future__ import annotations

from datetime import datetime, timezone

from .cost_models import AuditEntry
from .cost_ui_contracts import AuditTimelineItem


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


class CostAuditEngine:
    """
    Enterprise audit builder.

    Builds AuditEntry records and converts them to AuditTimelineItem
    payloads for the audit runtime renderer.

    Usage
    ─────
        audit = CostAuditEngine()
        entries = audit.build_processing_audit(result)
        timeline = audit.to_timeline_items(entries)
    """

    def __init__(self, actor: str = "CostReportRuntime") -> None:
        self._actor = actor

    # ── Event logging ─────────────────────────────────────────────────────────

    def log_event(
        self,
        action:   str,
        detail:   str,
        severity: str = "info",
        actor:    str | None = None,
    ) -> AuditEntry:
        """Create a single timestamped AuditEntry."""
        return AuditEntry(
            timestamp = _now(),
            actor     = actor or self._actor,
            action    = action,
            detail    = detail,
            severity  = severity,
        )

    # ── Processing audit ──────────────────────────────────────────────────────

    def build_processing_audit(self, result) -> list[AuditEntry]:
        """
        Extract and return the audit trail embedded in a CostReportResult.
        Supplements with computed summary entries.
        """
        entries: list[AuditEntry] = list(result.audit_entries)

        # Append a summary entry
        if result.periods:
            entries.append(self.log_event(
                action   = "Processing Summary",
                detail   = (
                    f"Periods processed: {len(result.periods)} | "
                    f"Companies: {result.analytics.total_companies} | "
                    f"Total cost: {result.analytics.total_cost:,.2f}"
                ),
                severity = "success" if result.analytics.reconciled else "warning",
            ))

        return entries

    # ── Export audit ──────────────────────────────────────────────────────────

    def build_export_audit(
        self,
        filename:     str,
        period:       str,
        report_type:  str,
        success:      bool,
        error_msg:    str = "",
    ) -> list[AuditEntry]:
        """Build export lifecycle audit entries."""
        entries: list[AuditEntry] = []

        entries.append(self.log_event(
            action   = "Export Initiated",
            detail   = f"Building workbook: {filename} | Period: {period} | Type: {report_type}",
            severity = "info",
        ))

        if success:
            entries.append(self.log_event(
                action   = "Export Completed",
                detail   = f"Workbook ready for download: {filename}",
                severity = "success",
            ))
        else:
            entries.append(self.log_event(
                action   = "Export Failed",
                detail   = error_msg or "Export construction failed.",
                severity = "error",
            ))

        return entries

    # ── Workflow audit ────────────────────────────────────────────────────────

    def build_workflow_audit(
        self,
        from_state: str,
        to_state:   str,
        reason:     str = "",
    ) -> AuditEntry:
        """Record a workflow state transition."""
        severity = (
            "error"   if to_state == "VALIDATION_FAILED"  else
            "warning" if to_state in ("REVIEW_PENDING", "UNDER_REVIEW") else
            "success"
        )
        return self.log_event(
            action   = "Workflow Transition",
            detail   = f"{from_state} → {to_state}" + (f" | {reason}" if reason else ""),
            severity = severity,
        )

    # ── Upload audit ──────────────────────────────────────────────────────────

    def build_upload_audit(
        self,
        payroll_count: int,
        has_pivot:     bool,
        has_mpc:       bool,
        report_type:   str,
    ) -> AuditEntry:
        """Record upload runtime intake."""
        detail = (
            f"Payroll files: {payroll_count} | "
            f"Pivot: {'✓' if has_pivot else '✗'} | "
            f"MPC: {'✓' if has_mpc else '✗'} | "
            f"Report type: {report_type}"
        )
        return self.log_event(
            action   = "Upload Runtime",
            detail   = detail,
            severity = "info" if (has_pivot and has_mpc and payroll_count > 0) else "warning",
        )

    # ── Conversion ────────────────────────────────────────────────────────────

    @staticmethod
    def to_timeline_items(entries: list[AuditEntry]) -> list[AuditTimelineItem]:
        """Convert AuditEntry records to AuditTimelineItem rendering payloads."""
        return [
            AuditTimelineItem(
                timestamp = e.timestamp,
                actor     = e.actor,
                action    = e.action,
                detail    = e.detail,
                severity  = e.severity,
            )
            for e in entries
        ]