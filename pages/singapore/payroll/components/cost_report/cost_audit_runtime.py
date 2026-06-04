"""
pages/singapore/payroll/components/cost_report/cost_audit_runtime.py
──────────────────────────────────────────────────────────────────────
Enterprise Audit Timeline Runtime for Cost Report Generation.

Responsibilities
────────────────
- Render immutable processing audit trail
- Render workflow transition events
- Render export events
- Chronological timeline with severity-coded icons

Rendering only.  Audit data sourced from result.audit_entries.
Uses render_content_container() for enterprise workspace consistency.
"""

from __future__ import annotations

import streamlit as st

from components.layout.content_container import render_content_container
from core.business_logic.cost_report.cost_models import CostReportResult
from core.business_logic.cost_report.cost_audit import CostAuditEngine
from core.business_logic.cost_report.cost_ui_contracts import AuditTimelineItem


_audit_engine = CostAuditEngine()


def render_audit_runtime(result: CostReportResult) -> None:
    """
    Render the complete audit timeline panel.

    Displays all runtime events from result.audit_entries in
    reverse-chronological order (most recent first).
    """
    entries  = _audit_engine.build_processing_audit(result)
    timeline = _audit_engine.to_timeline_items(entries)

    # Reverse for most-recent-first display
    timeline_display = list(reversed(timeline))

    st.html(render_content_container(
        _audit_header_html(len(timeline_display)),
        title    = "Audit Timeline",
        subtitle = "Immutable runtime action history",
    ))

    if not timeline_display:
        st.html(_empty_audit_html())
        return

    st.html(_timeline_html(timeline_display))


def render_idle_audit_runtime() -> None:
    """Render placeholder audit timeline before processing runs."""
    st.html(render_content_container(
        _idle_audit_html(),
        title    = "Audit Timeline",
        subtitle = "Immutable runtime action history",
    ))


# ── HTML builders ─────────────────────────────────────────────────────────────

def _audit_header_html(count: int) -> str:
    return f"""
    <div style="display:flex;align-items:center;gap:14px;padding:2px 0 10px;">
        <div style="font-size:1.6rem;line-height:1;flex-shrink:0;">📋</div>
        <div>
            <div style="font-size:13px;font-weight:700;color:#0f172a;margin-bottom:2px;">
                {count} runtime event(s) recorded.
            </div>
            <div style="font-size:12px;color:#64748b;">
                All events are immutable and timestamped at UTC.
                Displayed in reverse-chronological order.
            </div>
        </div>
    </div>
    """


def _timeline_html(items: list[AuditTimelineItem]) -> str:
    rows = ""
    for item in items:
        rows += _timeline_row_html(item)
    return f'<div style="display:flex;flex-direction:column;gap:0;">{rows}</div>'


def _timeline_row_html(item: AuditTimelineItem) -> str:
    bg, border, text = _severity_style(item.severity)
    return f"""
    <div style="display:flex;gap:14px;padding:10px 0;
                border-bottom:1px solid #f1f5f9;align-items:flex-start;">

        <!-- Icon + line -->
        <div style="display:flex;flex-direction:column;align-items:center;
                    flex-shrink:0;width:28px;">
            <div style="width:28px;height:28px;border-radius:50%;
                        background:{bg};border:2px solid {border};
                        display:flex;align-items:center;justify-content:center;
                        font-size:13px;">{item.icon}</div>
            <div style="width:2px;flex:1;background:#f1f5f9;margin-top:4px;
                        min-height:8px;"></div>
        </div>

        <!-- Content -->
        <div style="flex:1;min-width:0;">
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;
                        margin-bottom:2px;">
                <span style="font-size:13px;font-weight:700;color:#0f172a;">
                    {item.action}
                </span>
                <span style="font-size:11px;color:#94a3b8;margin-left:auto;">
                    {item.actor}
                </span>
            </div>
            <div style="font-size:12px;color:#475569;line-height:1.55;
                        word-break:break-word;">{item.detail}</div>
            <div style="font-size:10px;color:#cbd5e1;margin-top:4px;
                        font-family:monospace;">{item.timestamp}</div>
        </div>
    </div>
    """


def _empty_audit_html() -> str:
    return """
    <div style="padding:20px;text-align:center;color:#94a3b8;font-size:13px;">
        No audit events recorded yet.
    </div>
    """


def _idle_audit_html() -> str:
    return """
    <div class="audit-placeholder">
        <div class="audit-placeholder-title">Audit Timeline — Reserved</div>
        <div style="font-size:13px;color:#64748b;line-height:1.6;">
            This panel will be populated by the <strong>ReviewRuntime</strong>,
            <strong>ApprovalRuntime</strong>, and <strong>AuditRuntime</strong>
            once the processing pipeline has executed.
        </div>
    </div>
    """


def _severity_style(severity: str) -> tuple[str, str, str]:
    return {
        "info":    ("#eff6ff", "#3b82f6", "#1e40af"),
        "success": ("#ecfdf5", "#4ade80", "#166534"),
        "warning": ("#fffbeb", "#f59e0b", "#92400e"),
        "error":   ("#fef2f2", "#ef4444", "#b91c1c"),
    }.get(severity, ("#f8fafc", "#e2e8f0", "#64748b"))
