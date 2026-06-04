"""
components/workflow/audit_timeline_panel.py
────────────────────────────────────────────
Enterprise operational audit timeline.

Renders the immutable chronological history of all workflow actions.
Each event shows timestamp, action, actor, and state transition.
"""

from __future__ import annotations

import streamlit as st


# ════════════════════════════════════════════════════════════════════
# ACTION → COLOUR MAP
# ════════════════════════════════════════════════════════════════════

_ACTION_VARIANTS: dict[str, tuple[str, str, str]] = {
    "START_REVIEW":       ("#eff6ff", "#bfdbfe", "#3b82f6"),
    "COMPLETE_REVIEW":    ("#ecfdf5", "#a7f3d0", "#10b981"),
    "APPROVE_WORKFLOW":   ("#ecfdf5", "#a7f3d0", "#10b981"),
    "REJECT_WORKFLOW":    ("#fef2f2", "#fecaca", "#ef4444"),
    "REQUEST_REUPLOAD":   ("#fffbeb", "#fde68a", "#f59e0b"),
    "ESCALATE_REVIEW":    ("#fff7ed", "#fed7aa", "#f97316"),
    "ADD_REVIEW_COMMENT": ("#f8fafc", "#e2e8f0", "#94a3b8"),
    "ADD_APPROVAL_NOTE":  ("#f8fafc", "#e2e8f0", "#94a3b8"),
}

_DEFAULT_VARIANT = ("#f8fafc", "#e2e8f0", "#94a3b8")


# ════════════════════════════════════════════════════════════════════
# MAIN RENDER FUNCTION
# ════════════════════════════════════════════════════════════════════

def render_audit_timeline_panel(
    audit_history: list[dict],
    *,
    title: str = "Operational Audit Timeline",
    subtitle: str = "Immutable action history",
) -> None:

    st.markdown(
        f"""
        <h3 style="
            color:#0f172a;
            margin-bottom:0.2rem;
        ">
            {title}
        </h3>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f"""
        <div style="
            color:#64748b;
            font-size:0.85rem;
            margin-bottom:1rem;
        ">
            {subtitle}
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not audit_history:

        st.info(
            "No audit events recorded yet."
        )

        return
    
    for record in reversed(audit_history):

        action = record.get("action", "")

        performed_by = record.get(
            "performed_by",
            "—",
        )

        performed_at = _format_ts(
            record.get("performed_at", "")
        )

        previous_state = _state_label(
            record.get("previous_state", "")
        )

        new_state = _state_label(
            record.get("new_state", "")
        )

        notes = record.get("notes", "")

        action_label = (
            action.replace("_", " ").title()
        )

        with st.container(border=True):

            top_left, top_right = st.columns([4, 1])

            with top_left:

                st.markdown(
                    f"""
                    <div style="
                        color:#0f172a;
                        font-weight:700;
                        font-size:1rem;
                        margin-bottom:0.35rem;
                    ">
                        {action_label}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            with top_right:

                st.markdown(
                    f"""
                    <div style="
                        color:#64748b;
                        font-size:0.78rem;
                        text-align:right;
                        margin-top:0.15rem;
                    ">
                        {performed_at}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            st.markdown(
                f"""
                <div style="
                    color:#475569;
                    font-size:0.88rem;
                    margin-bottom:0.5rem;
                ">
                    {previous_state} → {new_state}
                </div>
                """,
                unsafe_allow_html=True,
            )

            st.markdown(
                f"""
                <div style="
                    color:#64748b;
                    font-size:0.8rem;
                    margin-bottom:0.25rem;
                ">
                    Performed by:
                    <strong style="color:#0f172a;">
                        {performed_by}
                    </strong>
                </div>
                """,
                unsafe_allow_html=True,
            )

            if notes:

                st.info(notes)

# ════════════════════════════════════════════════════════════════════
# EVENT RENDERER
# ════════════════════════════════════════════════════════════════════

def _render_event(record: dict) -> str:

    action         = record.get("action", "")
    performed_by   = record.get("performed_by", "—")
    performed_at   = _format_ts(record.get("performed_at", ""))
    previous_state = _state_label(record.get("previous_state", ""))
    new_state      = _state_label(record.get("new_state", ""))
    notes          = record.get("notes", "")

    action_label = action.replace("_", " ").title()

    bg, border, dot = _ACTION_VARIANTS.get(
        action,
        _DEFAULT_VARIANT,
    )

    notes_html = ""

    if notes:

        notes_html = f"""
        <div class="audit-event__notes">
            <span class="audit-event__notes-label">
                Note:
            </span>

            {notes}
        </div>
        """

    return f"""
<div class="audit-event" style="border-left:3px solid {dot};">

    <div
        class="audit-event__dot"
        style="background:{dot};"
    ></div>

    <div class="audit-event__inner">

        <div class="audit-event__timestamp">
            {performed_at}
        </div>

        <div
            class="audit-event__action"
            style="background:{bg}; border:1px solid {border};"
        >
            {action_label}
        </div>

        <div class="audit-event__actor">

            <span class="audit-event__actor-label">
                Performed by
            </span>

            <span class="audit-event__actor-value">
                {performed_by}
            </span>

        </div>

        <div class="audit-event__transition">

            <span class="audit-event__state audit-event__state--prev">
                {previous_state}
            </span>

            <span class="audit-event__arrow">
                →
            </span>

            <span class="audit-event__state audit-event__state--next">
                {new_state}
            </span>

        </div>

        {notes_html}

    </div>

</div>

<div class="audit-event__divider"></div>
"""


# ════════════════════════════════════════════════════════════════════
# HELPERS
# ════════════════════════════════════════════════════════════════════

def _format_ts(raw: str) -> str:

    if not raw:
        return "—"

    try:

        from datetime import datetime

        dt = datetime.fromisoformat(raw)

        return dt.strftime("%d %b %Y  %H:%M UTC")

    except Exception:

        return raw


def _state_label(state: str) -> str:

    if not state:
        return "—"

    return state.replace("_", " ").title()


# ════════════════════════════════════════════════════════════════════
# STYLES
# ════════════════════════════════════════════════════════════════════

def _timeline_styles() -> str:

    return """
<style>

.audit-panel-header {
    margin-bottom : 0.875rem;
}

.audit-panel-title {
    font-size      : 0.8125rem;
    font-weight    : 600;
    color          : #64748b;
    text-transform : uppercase;
    letter-spacing : 0.04em;
}

.audit-panel-subtitle {
    font-size  : 0.75rem;
    color      : #94a3b8;
    margin-top : 0.15rem;
}

.audit-timeline {
    display        : flex;
    flex-direction : column;
    gap            : 0;
}

.audit-event {
    position      : relative;
    padding       : 0.875rem 1rem 0.875rem 1.25rem;
    border-radius : 0 10px 10px 0;
    background    : #ffffff;
    margin-bottom : 0.5rem;
}

.audit-event__dot {
    position      : absolute;
    left          : -6px;
    top           : 1.1rem;
    width         : 10px;
    height        : 10px;
    border-radius : 50%;
    border        : 2px solid white;
    box-shadow    : 0 0 0 1px #e2e8f0;
}

.audit-event__inner {
    display        : flex;
    flex-direction : column;
    gap            : 0.35rem;
}

.audit-event__timestamp {
    font-size   : 0.7rem;
    font-weight : 500;
    color       : #94a3b8;
}

.audit-event__action {
    display       : inline-block;
    padding       : 0.25rem 0.625rem;
    border-radius : 6px;
    font-size     : 0.75rem;
    font-weight   : 700;
    align-self    : flex-start;
}

.audit-event__actor {
    display   : flex;
    gap       : 0.35rem;
    font-size : 0.75rem;
}

.audit-event__actor-label {
    color : #94a3b8;
}

.audit-event__actor-value {
    font-weight : 600;
    color       : #0f172a;
}

.audit-event__transition {
    display     : flex;
    align-items : center;
    gap         : 0.5rem;
}

.audit-event__state {
    font-size     : 0.7rem;
    font-weight   : 600;
    padding       : 0.15rem 0.5rem;
    border-radius : 4px;
}

.audit-event__state--prev {
    background : #f1f5f9;
    color      : #475569;
}

.audit-event__state--next {
    background : #ecfdf5;
    color      : #065f46;
}

.audit-event__arrow {
    color : #94a3b8;
}

.audit-event__notes {
    font-size     : 0.7rem;
    background    : #f8fafc;
    border        : 1px solid #e2e8f0;
    border-radius : 6px;
    padding       : 0.3rem 0.625rem;
    margin-top    : 0.25rem;
}

.audit-event__divider {
    height     : 1px;
    background : #e2e8f0;
    margin     : 0.25rem 0;
}

.audit-empty-state {
    background    : #f8fafc;
    border        : 1px dashed #e2e8f0;
    border-radius : 10px;
    padding       : 1.25rem;
    font-size     : 0.8125rem;
    color         : #94a3b8;
    text-align    : center;
}

</style>
"""