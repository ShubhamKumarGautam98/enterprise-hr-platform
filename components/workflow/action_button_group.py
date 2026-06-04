"""
components/workflow/action_button_group.py
───────────────────────────────────────────
Enterprise operational action button group.

Renders governed action buttons derived from ActionRegistry.
Each button triggers controller.execute_action() and forces a rerun.

Design rules
────────────
1. Presentation only — no inline action logic.
2. Buttons are triggers, not decision makers.
3. Action availability is injected — this component never queries state.
4. Confirmation inputs (rejection reason, notes) use st.text_input inline.
5. No imports from runtime or registry layers in render logic.
"""

from __future__ import annotations

from typing import Callable

import streamlit as st


# ════════════════════════════════════════════════════════════════════
# VARIANT → STREAMLIT TYPE MAP
# ════════════════════════════════════════════════════════════════════

_BUTTON_TYPES: dict[str, str] = {
    "primary": "primary",
    "success": "primary",
    "danger":  "secondary",
    "warning": "secondary",
    "neutral": "secondary",
}


# ════════════════════════════════════════════════════════════════════
# MAIN RENDER FUNCTION
# ════════════════════════════════════════════════════════════════════

def render_action_button_group(
    available_actions: list,
    on_execute: Callable,
    *,
    workflow_id: str = "",
    performed_by: str = "Payroll Ops SG",
) -> None:
    """
    Render enterprise operational action buttons.
    """

    if not available_actions:

        st.markdown(
            """
            <div class="action-empty-state">
                No actions available in the current workflow state.
            </div>
            """,
            unsafe_allow_html=True,
        )

        return

    # Import locally to avoid circular imports
    from core.orchestration.action_registry import (
        WorkflowAction,
        get_action_metadata,
    )

    # ───────────────────────────────────────────────────────────────
    # ACTION TYPES
    # ───────────────────────────────────────────────────────────────

    _REQUIRES_REASON = {
        WorkflowAction.REJECT_WORKFLOW,
        WorkflowAction.REQUEST_REUPLOAD,
        WorkflowAction.ESCALATE_REVIEW,
    }

    _REQUIRES_NOTE = {
        WorkflowAction.ADD_REVIEW_COMMENT,
        WorkflowAction.ADD_APPROVAL_NOTE,
    }

    # ───────────────────────────────────────────────────────────────
    # RENDER ACTIONS
    # ───────────────────────────────────────────────────────────────

    for action in available_actions:

        meta = get_action_metadata(action)

        label = f"{meta['icon']}  {meta['label']}"

        btn_type = _BUTTON_TYPES.get(
            meta["variant"],
            "secondary",
        )

        btn_key = (
            f"action_btn_"
            f"{workflow_id}_"
            f"{action.value}"
        )

        # ════════════════════════════════════════════════════════════
        # REASON ACTIONS
        # ════════════════════════════════════════════════════════════

        if action in _REQUIRES_REASON:

            reason_key = (
                f"action_reason_"
                f"{workflow_id}_"
                f"{action.value}"
            )

            reason = st.text_input(
                label=f"{meta['label']} — Reason",
                placeholder="Enter reason (required)",
                key=reason_key,
            )

            clicked = st.button(
                label=label,
                key=btn_key,
                type=btn_type,
                use_container_width=True,
            )

            if clicked:

                result = on_execute(
                    action=action,
                    performed_by=performed_by,
                    reason=reason,
                )

                st.write(result.to_dict())  # TEMP DEBUG

                if result.success:

                    st.success(
                        f"{meta['label']} executed.\n"
                        f"{result.previous_state} → "
                        f"{result.new_state}"
                    )

                    st.rerun()

                else:

                    st.error(result.error_message)

        # ════════════════════════════════════════════════════════════
        # NOTE ACTIONS
        # ════════════════════════════════════════════════════════════

        elif action in _REQUIRES_NOTE:

            note_key = (
                f"action_note_"
                f"{workflow_id}_"
                f"{action.value}"
            )

            note = st.text_area(
                label=f"{meta['label']} — Content",
                placeholder="Enter note or comment",
                key=note_key,
                height=80,
            )

            clicked = st.button(
                label=label,
                key=btn_key,
                type=btn_type,
                use_container_width=True,
            )

            if clicked:

                result = on_execute(
                    action=action,
                    performed_by=performed_by,
                    notes=note,
                )

                st.write(result.to_dict())  # TEMP DEBUG

                if result.success:

                    st.success(
                        f"{meta['label']} added."
                    )

                    st.rerun()

                else:

                    st.error(result.error_message)

        # ════════════════════════════════════════════════════════════
        # STANDARD ACTIONS
        # ════════════════════════════════════════════════════════════

        else:

            clicked = st.button(
                label=label,
                key=btn_key,
                type=btn_type,
                use_container_width=True,
            )

            if clicked:

                result = on_execute(
                    action=action,
                    performed_by=performed_by,
                )

                st.write(result.to_dict())  # TEMP DEBUG

                if result.success:

                    st.success(
                        f"{meta['label']} executed.\n"
                        f"{result.previous_state} → "
                        f"{result.new_state}"
                    )

                    st.rerun()

                else:

                    st.error(result.error_message)

        st.write("")