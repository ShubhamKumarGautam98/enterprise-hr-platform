"""
components/workflow/review_queue_card.py
─────────────────────────────────────────
Enterprise Review Queue Card — presentation-only component.

Renders the operational review queue state for a workflow using
the existing enterprise design system. No business logic lives here.

Responsibilities
────────────────
* Render review status with a semantic badge.
* Render assigned reviewer.
* Render escalation status.
* Render updated_by and updated_at metadata.
* Remain fully presentation-only — accepts a dict, renders HTML.

Design rules
────────────
1. Accept only a plain dict (from ReviewRecord.to_dict()).
2. No imports from runtime or controller layers.
3. Use existing CSS variables and card structure.
4. Support dark/light theming via CSS variables.
5. Prepare structure for future review action controls.
"""

from __future__ import annotations

from typing import Optional


# ════════════════════════════════════════════════════════════════════
# BADGE COLOUR MAP
# ════════════════════════════════════════════════════════════════════

_BADGE_STYLES: dict[str, tuple[str, str, str, str]] = {
    "neutral":  ("#f1f5f9", "#cbd5e1", "#475569", "#94a3b8"),
    "info":     ("#eff6ff", "#bfdbfe", "#1d4ed8", "#3b82f6"),
    "success":  ("#ecfdf5", "#a7f3d0", "#065f46", "#10b981"),
    "warning":  ("#fffbeb", "#fde68a", "#92400e", "#f59e0b"),
    "danger":   ("#fef2f2", "#fecaca", "#991b1b", "#ef4444"),
    "critical": ("#fff7ed", "#fed7aa", "#7c2d12", "#f97316"),
}

_DEFAULT_BADGE = _BADGE_STYLES["neutral"]


# ════════════════════════════════════════════════════════════════════
# MAIN RENDER FUNCTION
# ════════════════════════════════════════════════════════════════════

def render_review_queue_card(
    review_record: dict,
    *,
    show_header: bool = True,
) -> str:
    """
    Render an enterprise review queue card as an HTML string.

    Parameters
    ──────────
    review_record : dict returned by ReviewRecord.to_dict().
                    Expected keys: review_status_label, badge_variant,
                    assigned_reviewer, escalated, updated_by, updated_at.
    show_header   : When False, suppresses the title/subtitle block.
                    Use False when the card is embedded inside a
                    render_content_container() call that provides the title.

    Returns
    ───────
    HTML string — safe to pass to st.markdown(unsafe_allow_html=True)
    or to embed inside an existing content container.
    """
    if not review_record:
        return _render_empty_state(show_header)

    status_label   = review_record.get("review_status_label", "—")
    badge_variant  = review_record.get("badge_variant", "neutral")
    assigned       = review_record.get("assigned_reviewer") or "—"
    escalated      = review_record.get("escalated", False)
    escalation_rsn = review_record.get("escalation_reason") or "—"
    updated_by     = review_record.get("updated_by") or "—"
    updated_at     = _format_timestamp(review_record.get("updated_at"))

    escalated_label = "Yes" if escalated else "No"
    escalation_row  = ""
    if escalated:
        escalation_row = f"""
        <div class="rq-card__meta-row rq-card__meta-row--alert">
            <span class="rq-card__meta-label">Escalation Reason</span>
            <span class="rq-card__meta-value rq-card__meta-value--alert">{escalation_rsn}</span>
        </div>"""

    header_block = _render_header_block(show_header, status_label, badge_variant)

    return f"""
<div class="rq-card">

    {header_block}

    <div class="rq-card__body">

        <div class="rq-card__meta">

            <div class="rq-card__meta-row">
                <span class="rq-card__meta-label">Review Status</span>
                <span class="rq-card__meta-value">{_render_badge(status_label, badge_variant)}</span>
            </div>

            <div class="rq-card__meta-row">
                <span class="rq-card__meta-label">Assigned Reviewer</span>
                <span class="rq-card__meta-value">{assigned}</span>
            </div>

            <div class="rq-card__meta-row">
                <span class="rq-card__meta-label">Escalated</span>
                <span class="rq-card__meta-value">{escalated_label}</span>
            </div>
            {escalation_row}

            <div class="rq-card__meta-row">
                <span class="rq-card__meta-label">Updated By</span>
                <span class="rq-card__meta-value">{updated_by}</span>
            </div>

            <div class="rq-card__meta-row">
                <span class="rq-card__meta-label">Last Updated</span>
                <span class="rq-card__meta-value">{updated_at}</span>
            </div>

        </div>

    </div>

</div>

{_render_card_styles()}
"""


# ════════════════════════════════════════════════════════════════════
# INTERNAL RENDERERS
# ════════════════════════════════════════════════════════════════════

def _render_header_block(show_header: bool, status_label: str, badge_variant: str) -> str:
    if not show_header:
        return ""
    return f"""
    <div class="rq-card__header">
        <div class="rq-card__titles">
            <div class="rq-card__title">Review Queue</div>
            <div class="rq-card__subtitle">Operational review coordination</div>
        </div>
        <div class="rq-card__header-badge">
            {_render_badge(status_label, badge_variant)}
        </div>
    </div>
    <div class="rq-card__divider"></div>"""


def _render_badge(label: str, variant: str) -> str:
    bg, border, text, dot = _BADGE_STYLES.get(variant, _DEFAULT_BADGE)
    return f"""<span class="rq-badge" style="background:{bg};border:1px solid {border};color:{text};">
    <span class="rq-badge__dot" style="background:{dot};"></span>{label}</span>"""


def _render_empty_state(show_header: bool) -> str:
    header = ""
    if show_header:
        header = """
    <div class="rq-card__header">
        <div class="rq-card__titles">
            <div class="rq-card__title">Review Queue</div>
            <div class="rq-card__subtitle">Operational review coordination</div>
        </div>
    </div>
    <div class="rq-card__divider"></div>"""
    return f"""
<div class="rq-card rq-card--empty">
    {header}
    <div class="placeholder-box placeholder-small">
        No review record available. Upload and validate a file to initialize review.
    </div>
</div>
{_render_card_styles()}
"""


def _format_timestamp(raw: Optional[str]) -> str:
    if not raw:
        return "—"
    try:
        from datetime import datetime
        dt = datetime.fromisoformat(raw)
        return dt.strftime("%d %b %Y, %H:%M UTC")
    except Exception:
        return raw


# ════════════════════════════════════════════════════════════════════
# COMPONENT STYLES
# ════════════════════════════════════════════════════════════════════

def _render_card_styles() -> str:
    return """
<style>

/* ──────────────────────────────────────────
   REVIEW QUEUE CARD
────────────────────────────────────────── */

.rq-card {
    background     : var(--card-bg, #ffffff);
    border         : 1px solid var(--border-color, #e2e8f0);
    border-radius  : var(--radius-lg, 16px);
    padding        : 1.25rem 1.5rem;
    box-shadow     : var(--shadow-sm, 0 1px 4px rgba(15, 23, 42, 0.04));
    display        : flex;
    flex-direction : column;
    gap            : 0;
}

.rq-card__header {
    display         : flex;
    align-items     : flex-start;
    justify-content : space-between;
    gap             : 1rem;
    padding-bottom  : 0.75rem;
}

.rq-card__titles {
    display        : flex;
    flex-direction : column;
    gap            : 0.2rem;
}

.rq-card__title {
    font-size      : var(--text-sm, 0.8125rem);
    font-weight    : 600;
    color          : var(--text-secondary, #64748b);
    text-transform : uppercase;
    letter-spacing : 0.04em;
}

.rq-card__subtitle {
    font-size : var(--text-xs, 0.75rem);
    color     : var(--text-muted, #94a3b8);
}

.rq-card__header-badge {
    flex-shrink : 0;
}

.rq-card__divider {
    height     : 1px;
    background : var(--border-color, #e2e8f0);
    margin     : 0 0 0.875rem 0;
}

/* ── Meta rows ──────────────────────────── */

.rq-card__meta {
    display        : flex;
    flex-direction : column;
    gap            : 0.5rem;
}

.rq-card__meta-row {
    display         : flex;
    align-items     : center;
    justify-content : space-between;
    gap             : 0.75rem;
}

.rq-card__meta-row--alert {
    background    : #fff7ed;
    border        : 1px solid #fed7aa;
    border-radius : 8px;
    padding       : 0.375rem 0.625rem;
    margin-top    : 0.125rem;
}

.rq-card__meta-label {
    font-size   : var(--text-xs, 0.75rem);
    font-weight : 500;
    color       : var(--text-muted, #94a3b8);
    flex-shrink : 0;
}

.rq-card__meta-value {
    font-size   : var(--text-xs, 0.75rem);
    font-weight : 600;
    color       : var(--text-primary, #0f172a);
    text-align  : right;
}

.rq-card__meta-value--alert {
    color : #9a3412;
}

/* ── Badge ──────────────────────────────── */

.rq-badge {
    display       : inline-flex;
    align-items   : center;
    gap           : 0.4rem;
    padding       : 0.3rem 0.75rem;
    border-radius : 999px;
    font-size     : var(--text-xs, 0.75rem);
    font-weight   : 600;
    letter-spacing: 0.02em;
    white-space   : nowrap;
}

.rq-badge__dot {
    width         : 7px;
    height        : 7px;
    border-radius : 50%;
    flex-shrink   : 0;
}

/* ── Empty ──────────────────────────────── */

.rq-card--empty {
    opacity : 0.7;
}

</style>
"""