"""
components/workflow/review_comments_panel.py
─────────────────────────────────────────────
Enterprise Review Comments Panel — presentation-only component.

Renders the operational review comment timeline for a workflow.
No business logic lives here.

Responsibilities
────────────────
* Render ordered list of reviewer comments as a timeline.
* Display reviewer attribution (updated_by) and timestamp per comment.
* Render an enterprise empty state when no comments exist.
* Remain fully presentation-only — accepts a dict, renders HTML.

Design rules
────────────
1. Accept only a plain dict (from ReviewRecord.to_dict()).
2. No imports from runtime or controller layers.
3. Use existing CSS variables and card structure.
4. Support dark/light theming via CSS variables.
5. Prepare structure for future comment input form integration.
"""

from __future__ import annotations

from typing import Optional


# ════════════════════════════════════════════════════════════════════
# MAIN RENDER FUNCTION
# ════════════════════════════════════════════════════════════════════

def render_review_comments_panel(
    review_record: dict,
    *,
    show_header: bool = True,
) -> str:
    """
    Render the review comments timeline as an HTML string.

    Parameters
    ──────────
    review_record : dict returned by ReviewRecord.to_dict().
                    Expected keys: review_comments, assigned_reviewer,
                    updated_by, updated_at.
    show_header   : When False, suppresses the title/subtitle block.
                    Use False when embedded in a render_content_container().

    Returns
    ───────
    HTML string — safe for st.markdown(unsafe_allow_html=True) or
    embedding inside an existing content container.
    """
    if not review_record:
        return _render_empty_state(show_header)

    comments    = review_record.get("review_comments", [])
    reviewer    = review_record.get("assigned_reviewer") or "Reviewer"
    updated_at  = _format_timestamp(review_record.get("updated_at"))

    header_block = _render_header(show_header, len(comments))

    if not comments:
        body = """
        <div class="rcp__empty">
            <span class="rcp__empty-icon">💬</span>
            <span class="rcp__empty-text">No review comments yet.</span>
        </div>"""
    else:
        items = "".join(
            _render_comment_item(i + 1, comment, reviewer, updated_at)
            for i, comment in enumerate(comments)
        )
        body = f'<div class="rcp__timeline">{items}</div>'

    return f"""
<div class="rcp">
    {header_block}
    <div class="rcp__body">
        {body}
    </div>
</div>

{_render_panel_styles()}
"""


# ════════════════════════════════════════════════════════════════════
# INTERNAL RENDERERS
# ════════════════════════════════════════════════════════════════════

def _render_header(show_header: bool, comment_count: int) -> str:
    if not show_header:
        return ""
    count_badge = (
        f'<span class="rcp__count-badge">{comment_count}</span>'
        if comment_count > 0 else ""
    )
    return f"""
    <div class="rcp__header">
        <div class="rcp__titles">
            <div class="rcp__title">
                Review Comments
                {count_badge}
            </div>
            <div class="rcp__subtitle">Operational reviewer notes</div>
        </div>
    </div>
    <div class="rcp__divider"></div>"""


def _render_comment_item(
    index:      int,
    comment:    str,
    reviewer:   str,
    updated_at: str,
) -> str:
    return f"""
    <div class="rcp__item">
        <div class="rcp__item-dot"></div>
        <div class="rcp__item-content">
            <div class="rcp__item-text">{comment}</div>
            <div class="rcp__item-meta">
                <span class="rcp__item-author">{reviewer}</span>
                <span class="rcp__item-sep">·</span>
                <span class="rcp__item-time">{updated_at}</span>
            </div>
        </div>
    </div>"""


def _render_empty_state(show_header: bool) -> str:
    header = ""
    if show_header:
        header = """
    <div class="rcp__header">
        <div class="rcp__titles">
            <div class="rcp__title">Review Comments</div>
            <div class="rcp__subtitle">Operational reviewer notes</div>
        </div>
    </div>
    <div class="rcp__divider"></div>"""
    return f"""
<div class="rcp rcp--empty">
    {header}
    <div class="rcp__body">
        <div class="rcp__empty">
            <span class="rcp__empty-icon">💬</span>
            <span class="rcp__empty-text">No review comments yet.</span>
        </div>
    </div>
</div>
{_render_panel_styles()}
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

def _render_panel_styles() -> str:
    return """
<style>

/* ──────────────────────────────────────────
   REVIEW COMMENTS PANEL
────────────────────────────────────────── */

.rcp {
    background     : var(--card-bg, #ffffff);
    border         : 1px solid var(--border-color, #e2e8f0);
    border-radius  : var(--radius-lg, 16px);
    padding        : 1.25rem 1.5rem;
    box-shadow     : var(--shadow-sm, 0 1px 4px rgba(15, 23, 42, 0.04));
    display        : flex;
    flex-direction : column;
}

/* ── Header ─────────────────────────────── */

.rcp__header {
    display        : flex;
    align-items    : flex-start;
    padding-bottom : 0.75rem;
}

.rcp__titles {
    display        : flex;
    flex-direction : column;
    gap            : 0.2rem;
}

.rcp__title {
    display        : flex;
    align-items    : center;
    gap            : 0.5rem;
    font-size      : var(--text-sm, 0.8125rem);
    font-weight    : 600;
    color          : var(--text-secondary, #64748b);
    text-transform : uppercase;
    letter-spacing : 0.04em;
}

.rcp__subtitle {
    font-size : var(--text-xs, 0.75rem);
    color     : var(--text-muted, #94a3b8);
}

.rcp__count-badge {
    display         : inline-flex;
    align-items     : center;
    justify-content : center;
    min-width       : 20px;
    height          : 20px;
    padding         : 0 6px;
    background      : #dbeafe;
    color           : #1d4ed8;
    border-radius   : 999px;
    font-size       : 0.7rem;
    font-weight     : 700;
    letter-spacing  : 0;
}

.rcp__divider {
    height     : 1px;
    background : var(--border-color, #e2e8f0);
    margin     : 0 0 0.875rem 0;
}

/* ── Body ───────────────────────────────── */

.rcp__body {
    display        : flex;
    flex-direction : column;
}

/* ── Timeline ───────────────────────────── */

.rcp__timeline {
    display        : flex;
    flex-direction : column;
    gap            : 0;
}

.rcp__item {
    display    : flex;
    align-items: flex-start;
    gap        : 0.75rem;
    position   : relative;
    padding-bottom: 1rem;
}

/* Vertical connector line between items */
.rcp__item:not(:last-child)::after {
    content    : "";
    position   : absolute;
    left       : 6px;
    top        : 16px;
    bottom     : 0;
    width      : 1px;
    background : var(--border-color, #e2e8f0);
}

.rcp__item-dot {
    width         : 13px;
    height        : 13px;
    border-radius : 50%;
    background    : #3b82f6;
    border        : 2px solid #bfdbfe;
    flex-shrink   : 0;
    margin-top    : 3px;
}

.rcp__item-content {
    display        : flex;
    flex-direction : column;
    gap            : 0.25rem;
    flex           : 1;
}

.rcp__item-text {
    font-size   : var(--text-sm, 0.875rem);
    color       : var(--text-primary, #0f172a);
    font-weight : 500;
    line-height : 1.5;
}

.rcp__item-meta {
    display     : flex;
    align-items : center;
    gap         : 0.35rem;
    font-size   : var(--text-xs, 0.75rem);
    color       : var(--text-muted, #94a3b8);
}

.rcp__item-author {
    font-weight : 500;
    color       : var(--text-secondary, #64748b);
}

.rcp__item-sep {
    color : var(--border-color, #e2e8f0);
}

/* ── Empty ──────────────────────────────── */

.rcp__empty {
    display         : flex;
    align-items     : center;
    justify-content : center;
    gap             : 0.5rem;
    padding         : 1.5rem;
    color           : var(--text-muted, #94a3b8);
    font-size       : var(--text-sm, 0.875rem);
}

.rcp__empty-icon {
    font-size : 1.1rem;
    opacity   : 0.6;
}

.rcp__empty-text {
    font-style : italic;
}

.rcp--empty {
    opacity : 0.8;
}

</style>
"""