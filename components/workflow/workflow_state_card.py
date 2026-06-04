"""
components/workflow/workflow_state_card.py
──────────────────────────────────────────
Enterprise Workflow State Card — presentation-only component.

Renders the operational lifecycle state of a workflow using the
existing enterprise design system. No business logic lives here.

Responsibilities
────────────────
* Render current WorkflowState with a semantic badge.
* Render ownership metadata (assigned_to, updated_by).
* Render last-updated timestamp.
* Remain fully presentation-only — accepts a dict, renders HTML.

Design rules
────────────
1. Accept only a plain dict (from WorkflowStateRecord.to_dict()).
2. No imports from runtime or controller layers.
3. Use existing CSS variables and card structure.
4. Support dark/light theming via CSS variables.
5. No hardcoded layout assumptions — use existing spacing system.
6. Prepare structure for future approval actions and review queues.
"""

from __future__ import annotations

from typing import Optional


# ════════════════════════════════════════════════════════════════════
# BADGE COLOUR MAP
# ════════════════════════════════════════════════════════════════════

# Maps badge_variant → (background, border, text, dot) CSS colours.
# Aligns with the enterprise design system semantic palette.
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

def render_workflow_state_card(
    state_record: dict,
    *,
    title:       str  = "Workflow State",
    subtitle:    str  = "Operational lifecycle governance",
    show_header: bool = True,
) -> str:
    """
    Render an enterprise workflow state card as an HTML string.

    Parameters
    ──────────
    state_record : dict returned by WorkflowStateRecord.to_dict().
                   Expected keys: current_state, state_label,
                   badge_variant, assigned_to, updated_by, updated_at.
    title        : Card section title (only rendered when show_header=True).
    subtitle     : Card section subtitle (only rendered when show_header=True).
    show_header  : When False, suppresses the title/subtitle block so the
                   outer content_container title is the sole heading.
                   Defaults to True for standalone usage.

    Returns
    ───────
    HTML string — safe to pass to st.markdown(unsafe_allow_html=True)
    or to embed inside an existing content container.
    """
    if not state_record:
        return _render_empty_state(title, subtitle, show_header)

    state_label   = state_record.get("state_label", "—")
    badge_variant = state_record.get("badge_variant", "neutral")
    assigned_to   = state_record.get("assigned_to") or "—"
    updated_by    = state_record.get("updated_by")  or "—"
    updated_at    = _format_timestamp(state_record.get("updated_at"))

    badge_html = _render_state_badge(state_label, badge_variant)
    meta_html  = _render_metadata_rows(assigned_to, updated_by, updated_at)

    header_block = ""
    if show_header:
        header_block = f"""
    <div class="wf-state-card__header">

        <div class="wf-state-card__titles">
            <div class="wf-state-card__title">{title}</div>
            <div class="wf-state-card__subtitle">{subtitle}</div>
        </div>

        <div class="wf-state-card__badge-wrap">
            {badge_html}
        </div>

    </div>

    <div class="wf-state-card__divider"></div>
"""
    else:
        # No title block — render badge flush at top of card body
        header_block = f"""
    <div class="wf-state-card__badge-row">
        {badge_html}
    </div>
    <div class="wf-state-card__divider wf-state-card__divider--slim"></div>
"""

    return f"""
<div class="wf-state-card">
    {header_block}
    <div class="wf-state-card__meta">
        {meta_html}
    </div>
</div>

{_render_card_styles()}
"""


# ════════════════════════════════════════════════════════════════════
# INTERNAL RENDERERS
# ════════════════════════════════════════════════════════════════════

def _render_state_badge(label: str, variant: str) -> str:
    bg, border, text, dot = _BADGE_STYLES.get(variant, _DEFAULT_BADGE)
    return f"""
<span class="wf-state-badge"
      style="
        background: {bg};
        border: 1px solid {border};
        color: {text};
      ">
    <span class="wf-state-badge__dot"
          style="background: {dot};"></span>
    {label}
</span>
"""


def _render_metadata_rows(
    assigned_to: str,
    updated_by:  str,
    updated_at:  str,
) -> str:
    rows = [
        ("Assigned To",   assigned_to),
        ("Updated By",    updated_by),
        ("Last Updated",  updated_at),
    ]
    items = "".join(
        f"""
        <div class="wf-state-meta__row">
            <span class="wf-state-meta__label">{label}</span>
            <span class="wf-state-meta__value">{value}</span>
        </div>
        """
        for label, value in rows
    )
    return f'<div class="wf-state-meta">{items}</div>'


def _render_empty_state(title: str, subtitle: str, show_header: bool = True) -> str:
    header_block = ""
    if show_header:
        header_block = f"""
    <div class="wf-state-card__header">
        <div class="wf-state-card__titles">
            <div class="wf-state-card__title">{title}</div>
            <div class="wf-state-card__subtitle">{subtitle}</div>
        </div>
    </div>
    <div class="wf-state-card__divider"></div>"""
    return f"""
<div class="wf-state-card wf-state-card--empty">
    {header_block}
    <div class="placeholder-box placeholder-small">
        Workflow state unavailable.
    </div>
</div>
{_render_card_styles()}
"""


def _format_timestamp(raw: Optional[str]) -> str:
    """Format an ISO-8601 UTC timestamp to a readable local string."""
    if not raw:
        return "—"
    try:
        from datetime import datetime, timezone
        dt = datetime.fromisoformat(raw)
        # Display in a clean locale-neutral format
        return dt.strftime("%d %b %Y, %H:%M UTC")
    except Exception:
        return raw


# ════════════════════════════════════════════════════════════════════
# COMPONENT STYLES
# ════════════════════════════════════════════════════════════════════

def _render_card_styles() -> str:
    """
    Scoped CSS for the workflow state card.

    Uses existing CSS variable conventions from the enterprise design
    system. Colours fall back to concrete values so the component
    remains self-contained in environments where variables are absent.
    """
    return """
<style>

/* ──────────────────────────────────────────
   WORKFLOW STATE CARD
────────────────────────────────────────── */

.wf-state-card {
    background     : var(--card-bg, #ffffff);
    border         : 1px solid var(--border-color, #e2e8f0);
    border-radius  : var(--radius-lg, 16px);
    padding        : 1.25rem 1.5rem;
    box-shadow     : var(--shadow-sm, 0 1px 4px rgba(15, 23, 42, 0.04));
    display        : flex;
    flex-direction : column;
    gap            : 0;
}

/* ── Header ─────────────────────────────── */

.wf-state-card__header {
    display         : flex;
    align-items     : flex-start;
    justify-content : space-between;
    gap             : 1rem;
    padding-bottom  : 0.75rem;
}

.wf-state-card__titles {
    display        : flex;
    flex-direction : column;
    gap            : 0.2rem;
}

.wf-state-card__title {
    font-size   : var(--text-sm, 0.8125rem);
    font-weight : 600;
    color       : var(--text-secondary, #64748b);
    text-transform: uppercase;
    letter-spacing: 0.04em;
}

.wf-state-card__subtitle {
    font-size : var(--text-xs, 0.75rem);
    color     : var(--text-muted, #94a3b8);
}

/* ── Badge wrap ─────────────────────────── */

.wf-state-card__badge-wrap {
    flex-shrink : 0;
}

/* Badge row — used when show_header=False */

.wf-state-card__badge-row {
    display        : flex;
    justify-content: flex-start;
    padding-bottom : 0.625rem;
}

/* ── Divider ────────────────────────────── */

.wf-state-card__divider {
    height     : 1px;
    background : var(--border-color, #e2e8f0);
    margin     : 0 0 0.875rem 0;
}

.wf-state-card__divider--slim {
    margin-top : 0;
}

/* ──────────────────────────────────────────
   STATE BADGE
────────────────────────────────────────── */

.wf-state-badge {
    display         : inline-flex;
    align-items     : center;
    gap             : 0.4rem;
    padding         : 0.3rem 0.75rem;
    border-radius   : 999px;
    font-size       : var(--text-xs, 0.75rem);
    font-weight     : 600;
    letter-spacing  : 0.02em;
    white-space     : nowrap;
}

.wf-state-badge__dot {
    width         : 7px;
    height        : 7px;
    border-radius : 50%;
    flex-shrink   : 0;
}

/* ──────────────────────────────────────────
   METADATA ROWS
────────────────────────────────────────── */

.wf-state-meta {
    display        : flex;
    flex-direction : column;
    gap            : 0.5rem;
}

.wf-state-meta__row {
    display         : flex;
    align-items     : center;
    justify-content : space-between;
    gap             : 0.75rem;
}

.wf-state-meta__label {
    font-size   : var(--text-xs, 0.75rem);
    font-weight : 500;
    color       : var(--text-muted, #94a3b8);
    flex-shrink : 0;
}

.wf-state-meta__value {
    font-size   : var(--text-xs, 0.75rem);
    font-weight : 600;
    color       : var(--text-primary, #0f172a);
    text-align  : right;
    word-break  : break-word;
}

/* ── Empty state ────────────────────────── */

.wf-state-card--empty {
    opacity : 0.7;
}

</style>
"""