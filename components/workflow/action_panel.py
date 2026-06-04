"""
components/workflow/action_panel.py
────────────────────────────────────
Enterprise operational action surface.

Renders available workflow actions and delegates all execution to
RuntimeController via action_button_group.

This panel:
* does NOT decide action availability
* does NOT contain workflow logic
* queries available actions from controller and renders them

Design rules
────────────
1. Presentation + delegation only.
2. All action availability derives from RuntimeController.get_available_actions().
3. Delegates rendering to action_button_group.
4. Delegates execution to controller.execute_action().
"""

from __future__ import annotations

import streamlit as st

from components.workflow.action_button_group import render_action_button_group


# ════════════════════════════════════════════════════════════════════
# MAIN RENDER FUNCTION
# ════════════════════════════════════════════════════════════════════

def render_action_panel(
    controller,
    *,
    performed_by: str = "Payroll Ops SG",
) -> None:
    """
    Render the enterprise operational action panel.

    Queries available actions from the controller and renders them.
    All execution is delegated to controller.execute_action().

    Parameters
    ----------
    controller   : RuntimeController instance.
    performed_by : Audit actor identifier shown in audit records.
    """

    available_actions = controller.get_available_actions()
    workflow_id       = controller.workflow_id

    # ── Section header ─────────────────────────────────────────────
    st.markdown(
        """
        <div class="action-panel-header">
            <div class="action-panel-title">Operational Actions</div>
            <div class="action-panel-subtitle">
                Runtime-governed enterprise workflow operations
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Action count badge ─────────────────────────────────────────
    count = len(available_actions)
    badge_variant = "warning" if count > 0 else "neutral"
    badge_label   = f"{count} action{'s' if count != 1 else ''} available"

    _badge_colors = {
        "warning": ("#fffbeb", "#fde68a", "#92400e"),
        "neutral": ("#f1f5f9", "#cbd5e1", "#475569"),
    }
    bg, border, text = _badge_colors.get(badge_variant, _badge_colors["neutral"])

    st.markdown(
        f"""
        <div style="margin-bottom:0.875rem;">
            <span style="
                background:{bg};
                border:1px solid {border};
                color:{text};
                padding:0.25rem 0.75rem;
                border-radius:999px;
                font-size:0.75rem;
                font-weight:600;
            ">{badge_label}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Action buttons ─────────────────────────────────────────────
    render_action_button_group(
        available_actions = available_actions,
        on_execute        = controller.execute_action,
        workflow_id       = workflow_id,
        performed_by      = performed_by,
    )

    # ── Panel styles ───────────────────────────────────────────────
    st.markdown(_panel_styles(), unsafe_allow_html=True)


# ════════════════════════════════════════════════════════════════════
# STYLES
# ════════════════════════════════════════════════════════════════════

def _panel_styles() -> str:
    return """
<style>

.action-panel-header {
    margin-bottom : 0.75rem;
}

.action-panel-title {
    font-size      : 0.8125rem;
    font-weight    : 600;
    color          : var(--text-secondary, #64748b);
    text-transform : uppercase;
    letter-spacing : 0.04em;
}

.action-panel-subtitle {
    font-size : 0.75rem;
    color     : var(--text-muted, #94a3b8);
    margin-top: 0.15rem;
}

.action-empty-state {
    background    : var(--card-bg, #f8fafc);
    border        : 1px dashed var(--border-color, #e2e8f0);
    border-radius : 10px;
    padding       : 1rem 1.25rem;
    font-size     : 0.8125rem;
    color         : var(--text-muted, #94a3b8);
    text-align    : center;
}

</style>
"""
