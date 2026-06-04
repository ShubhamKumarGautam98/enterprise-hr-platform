"""
core/runtime/runtime_layer.py
─────────────────────────────
Enterprise runtime upload layer.
"""

from __future__ import annotations

import streamlit as st

from core.config.navigation_config import (
    get_route_for_label,
)

from core.state.session_manager import (
    get_active_page,
)

from core.orchestration.runtime_controller import (
    get_controller_for_workflow,
)

from pages.singapore.payroll.payroll_input_creation import (
    render_payroll_operational_actions,
)

def render_runtime_layer() -> None:

    active_page = get_active_page()

    route = get_route_for_label(active_page)

    if route == "payroll_input_creation":

        _render_payroll_input_runtime()


def _render_payroll_input_runtime() -> None:

    uploaded_file = st.file_uploader(
        "Upload Payroll File",
        type=["csv", "xlsx", "xls"],
        key="global_runtime_upload",
        help="Supported formats: CSV, XLSX, XLS",
    )

    controller = get_controller_for_workflow(
        "payroll_input_creation"
    )

    # ─────────────────────────────────────────────────────
    # Upload pipeline execution
    # ─────────────────────────────────────────────────────

    if uploaded_file:

        already_processed = (
            st.session_state.get(
                "last_uploaded_filename"
            )
            == uploaded_file.name
        )

        if not already_processed:

            with st.spinner(
                "Executing enterprise runtime pipeline..."
            ):

                try:

                    pipeline_result = (
                        controller.run_upload_pipeline(
                            file_bytes=uploaded_file.getvalue(),
                            filename=uploaded_file.name,
                            country_code="SGP",
                            provider_name="Talenox",
                            record_type="payroll",
                            payroll_cycle="2024-07",
                            company_id="SG-001",
                        )
                    )

                    st.session_state[
                        "latest_pipeline_result"
                    ] = pipeline_result

                    st.session_state[
                        "last_uploaded_filename"
                    ] = uploaded_file.name

                    st.rerun()

                except Exception as exc:

                    st.exception(exc)

    # ─────────────────────────────────────────────────────
    # Phase 4 operational runtime UI
    # ALWAYS render
    # ─────────────────────────────────────────────────────

    render_payroll_operational_actions()