"""
components/workflow/approval_queue_card.py
───────────────────────────────────────────
Approval queue status card.

Renders the current approval record in a structured enterprise card.
Displays approval status, approver identity, decision timestamps,
rejection state, and audit metadata.

Design rules
────────────
1. Presentation only — no business logic, no state mutations.
2. Accepts a plain serialized dict (ApprovalRecord.to_dict()).
3. Handles empty dict gracefully (pre-approval state).
4. All formatting follows the enterprise UI design system.
5. No imports from runtime or orchestration layers.
"""

from __future__ import annotations


# ════════════════════════════════════════════════════════════════════
# BADGE HELPER
# ════════════════════════════════════════════════════════════════════

_STATUS_BADGE_MAP: dict[str, str] = {
    "NOT_STARTED":        "neutral",
    "PENDING_APPROVAL":   "warning",
    "APPROVED":           "success",
    "REJECTED":           "danger",
    "REUPLOAD_REQUESTED": "danger",
}

_STATUS_LABEL_MAP: dict[str, str] = {
    "NOT_STARTED":        "Not Started",
    "PENDING_APPROVAL":   "Pending Approval",
    "APPROVED":           "Approved",
    "REJECTED":           "Rejected",
    "REUPLOAD_REQUESTED": "Re-upload Requested",
}


def _approval_badge(status: str) -> str:
    variant = _STATUS_BADGE_MAP.get(status, "neutral")
    label   = _STATUS_LABEL_MAP.get(status, status.replace("_", " ").title())
    return f'<span class="badge badge-{variant}">{label}</span>'


def _meta_row(label: str, value: str) -> str:
    """Render a single label/value metadata row with high-emphasis values."""
    if value:
        value_html = f'<span class="approval-meta-value approval-meta-value--strong">{value}</span>'
    else:
        value_html = '<span class="approval-meta-value approval-meta-value--empty">—</span>'
    return f"""
<div class="approval-meta-row">
    <span class="approval-meta-label">{label}</span>
    {value_html}
</div>
"""


def _format_iso(iso_str: str) -> str:
    """Format an ISO-8601 UTC string into a readable date/time. Returns empty string if blank."""
    if not iso_str:
        return ""
    try:
        from datetime import datetime, timezone
        dt = datetime.fromisoformat(iso_str)
        return dt.strftime("%d %b %Y  %H:%M UTC")
    except Exception:
        return iso_str


# ════════════════════════════════════════════════════════════════════
# MAIN RENDERER
# ════════════════════════════════════════════════════════════════════

def render_approval_queue_card(
    approval_record: dict,
    *,
    show_header: bool = True,
) -> str:
    """
    Render the approval queue status card.

    Displays:
    - Approval status badge
    - Approved by (if set)
    - Approved at timestamp (if set)
    - Rejection reason (if rejected or re-upload requested)
    - Updated by / Updated at audit metadata

    Parameters
    ----------
    approval_record : Serialized ApprovalRecord dict from
                      ApprovalRecord.to_dict() or
                      RuntimeController.get_approval_record().
                      Accepts an empty dict gracefully.
    show_header     : Whether to render the card section header.

    Returns
    -------
    Pure HTML string. CSS lives in assets/css/workflow.css.
    """
    if not approval_record:
        return _render_empty_state()

    status       = approval_record.get("approval_status", "NOT_STARTED")
    approved_by  = approval_record.get("approved_by",     "")
    approved_at  = _format_iso(approval_record.get("approved_at",  ""))
    rejected_at  = _format_iso(approval_record.get("rejected_at",  ""))
    rejection_reason = approval_record.get("rejection_reason", "")
    updated_by   = approval_record.get("updated_by",     "")
    updated_at   = _format_iso(approval_record.get("updated_at",   ""))

    # ── Status row ────────────────────────────────────────────────
    status_row = f"""
<div class="approval-status-row">
    <span class="approval-field-label">Approval Status</span>
    {_approval_badge(status)}
</div>
"""

    # ── Decision metadata ─────────────────────────────────────────
    meta_rows = _meta_row("Approved By", approved_by)

    if approved_at:
        meta_rows += _meta_row("Approved At", approved_at)

    if status in ("REJECTED", "REUPLOAD_REQUESTED"):
        if rejected_at:
            label = "Rejected At" if status == "REJECTED" else "Requested At"
            meta_rows += _meta_row(label, rejected_at)
        if rejection_reason:
            reason_label = (
                "Rejection Reason"
                if status == "REJECTED"
                else "Re-upload Reason"
            )
            meta_rows += _meta_row(reason_label, rejection_reason)

    # ── Audit trail ───────────────────────────────────────────────
    audit_html = ""
    if updated_by or updated_at:
        audit_html = f"""
<div class="approval-audit-row">
    <span class="approval-audit-label">Updated by</span>
    <span class="approval-audit-value approval-audit-value--strong">
        {updated_by or "—"}
        {f"&nbsp;·&nbsp;{updated_at}" if updated_at else ""}
    </span>
</div>
"""

    # ── Header ────────────────────────────────────────────────────
    header_html = ""
    if show_header:
        header_html = """
<div class="approval-card-header">
    <span class="approval-card-title">Approval Queue</span>
</div>
"""

    return f"""
<div class="enterprise-card approval-queue-card">
    {header_html}
    <div class="approval-card-body">
        {status_row}
        <div class="approval-meta-block">
            {meta_rows}
        </div>
        {audit_html}
    </div>
</div>
"""


# ════════════════════════════════════════════════════════════════════
# EMPTY STATE
# ════════════════════════════════════════════════════════════════════

def _render_empty_state() -> str:
    """Render the pre-approval empty card."""
    return """
<div class="enterprise-card approval-queue-card">
    <div class="approval-card-body">
        <div class="approval-status-row">
            <span class="approval-field-label">Approval Status</span>
            <span class="badge badge-neutral">Not Started</span>
        </div>
        <div class="approval-meta-block">
            <div class="approval-meta-row">
                <span class="approval-meta-label">Approved By</span>
                <span class="approval-meta-value muted-value">—</span>
            </div>
        </div>
    </div>
</div>
"""