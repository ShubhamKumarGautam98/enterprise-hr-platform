"""
pages/singapore/payroll/payroll_input_creation.py
──────────────────────────────────────────────────
Enterprise operational workflow page.

FIRST fully executable runtime-driven payroll workflow page.

This page is now connected to:
- RuntimeController
- Upload Runtime
- Validation Runtime
- Staging Runtime
- Preview Runtime
- Workflow Runtime

The page itself remains THIN:
- no validation logic
- no staging logic
- no preview generation logic
- no payroll business rules

All orchestration stays inside runtime_controller.py.
"""

from __future__ import annotations
import streamlit as st

from core.workflow.workflow_engine import WorkflowEngine

from core.orchestration.runtime_controller import (
    get_controller_for_workflow,
)

from components.layout.section_header import (
    render_page_header,
)

from components.layout.split_layout import (
    render_two_column,
)

from components.layout.content_container import (
    render_content_container,
)

from components.cards.kpi_card import (
    render_kpi_grid,
)

from components.upload.upload_status import (
    render_upload_status,
)

from components.upload.file_card import (
    render_file_card_list,
)

from components.tables.enterprise_table import (
    render_enterprise_table,
    TableColumn,
)

from components.workflow.workflow_stepper import (
    render_workflow_stepper_from_engine,
    render_workflow_stepper_from_operational_state,
)

from components.workflow.process_flow import (
    render_process_flow_from_engine,
    render_process_flow_from_operational_state,
)

from core.presentation.workflow_state_presenter import (
    format_workflow_state_label,
)

from components.workflow.workflow_status import (
    render_workflow_status_from_engine,
)

from components.workflow.workflow_state_card import (
    render_workflow_state_card,
)

from components.workflow.review_queue_card import (
    render_review_queue_card,
)

from components.workflow.review_comments_panel import (
    render_review_comments_panel,
)

from components.workflow.approval_queue_card import (
    render_approval_queue_card,
)

from components.workflow.approval_notes_panel import (
    render_approval_notes_panel,
)

from components.workflow.workflow_step_status import (
    render_workflow_step_status,
)

from components.workflow.action_panel import (
    render_action_panel,
)

from components.workflow.audit_timeline_panel import (
    render_audit_timeline_panel,
)


WORKFLOW_ID = "payroll_input_creation"


# ════════════════════════════════════════════════════════════════════
# MAIN PAGE RENDERER
# ════════════════════════════════════════════════════════════════════

def render_payroll_input_creation_page(
    ctx: dict | None = None,
) -> str:
    """
    Runtime-aware payroll input creation page.

    Responsibilities
    ----------------
    - initialize workflow engine
    - initialize runtime controller
    - trigger upload orchestration
    - render runtime-driven UI
    - display workflow progression
    - display preview/runtime summaries

    NO business logic exists here.
    """

    # ───────────────────────────────────────────────────────────────
    # WORKFLOW + RUNTIME INITIALIZATION
    # ───────────────────────────────────────────────────────────────

    engine = WorkflowEngine.for_workflow(WORKFLOW_ID)

    controller = get_controller_for_workflow(WORKFLOW_ID)

    st.markdown(
    """
    <style>

    /* ==========================================================
       ENTERPRISE PAYROLL UPLOAD RUNTIME
    ========================================================== */

    .stFileUploader {
        background: transparent !important;
        border: none !important;
        padding: 0 !important;
        margin-bottom: 1rem !important;
    }

    /* ==========================================================
       MAIN DROPZONE
    ========================================================== */

    [data-testid="stFileUploaderDropzone"] {

        background:
            linear-gradient(
                180deg,
                #f8fbff 0%,
                #eef5ff 100%
            ) !important;

        border: 2px dashed #93c5fd !important;

        border-radius: 14px !important;

        padding: 1.25rem 1.5rem !important;

        min-height: 110px !important;

        transition: all 0.2s ease !important;

        display: flex !important;

        align-items: center !important;

        justify-content: space-between !important;

        box-shadow:
            0 2px 8px rgba(15, 23, 42, 0.04) !important;
    }

    /* Hover */

    [data-testid="stFileUploaderDropzone"]:hover {

        border-color: #3b82f6 !important;

        background:
            linear-gradient(
                180deg,
                #eff6ff 0%,
                #dbeafe 100%
            ) !important;

        box-shadow:
            0 6px 18px rgba(37, 99, 235, 0.08) !important;
    }

    /* ==========================================================
       ICON
    ========================================================== */

    [data-testid="stFileUploaderDropzone"] svg {

        fill: #2563eb !important;

        color: #2563eb !important;

        width: 42px !important;

        height: 42px !important;

        margin-right: 1rem !important;
    }

    /* ==========================================================
       MAIN TEXT
    ========================================================== */

    [data-testid="stFileUploaderDropzone"] div {

        color: #0f172a !important;

        font-weight: 600 !important;

        font-size: 1rem !important;
    }

    /* ==========================================================
       SUBTEXT
    ========================================================== */

    [data-testid="stFileUploaderDropzone"] small {

        color: #64748b !important;

        font-size: 0.875rem !important;
    }

    /* ==========================================================
       BROWSE FILE BUTTON
    ========================================================== */

    [data-testid="stBaseButton-secondary"] {

        background:
            linear-gradient(
                135deg,
                #2563eb 0%,
                #1d4ed8 100%
            ) !important;

        color: white !important;

        border: none !important;

        border-radius: 12px !important;

        font-weight: 600 !important;

        font-size: 0.92rem !important;

        padding: 0.7rem 1.25rem !important;

        min-height: 44px !important;

        box-shadow:
            0 4px 14px rgba(37, 99, 235, 0.22) !important;

        transition: all 0.2s ease !important;
    }

    /* Hover */

    [data-testid="stBaseButton-secondary"]:hover {

        background:
            linear-gradient(
                135deg,
                #1d4ed8 0%,
                #1e40af 100%
            ) !important;

        transform: translateY(-1px);

        box-shadow:
            0 6px 18px rgba(37, 99, 235, 0.30) !important;
    }

    /* Active */

    [data-testid="stBaseButton-secondary"]:active {

        transform: translateY(0px);
    }

    /* ==========================================================
       UPLOADED FILE CONTAINER
    ========================================================== */

    [data-testid="stFileUploaderFile"] {

        background: #f8fafc !important;

        border: 1px solid #dbe3ef !important;

        border-radius: 14px !important;

        padding: 0.85rem 1rem !important;

        margin-top: 0.75rem !important;

        box-shadow:
            0 1px 4px rgba(15, 23, 42, 0.03) !important;
    }

    /* File name */

    [data-testid="stFileUploaderFile"] div {

        color: #0f172a !important;

        font-weight: 600 !important;

        font-size: 0.95rem !important;
    }

    /* File size */

    [data-testid="stFileUploaderFile"] small {

        color: #64748b !important;

        font-size: 0.82rem !important;
    }

    /* ==========================================================
       REMOVE FILE BUTTON
    ========================================================== */

    [data-testid="stFileUploaderDeleteBtn"] {

        background: white !important;

        border: 1px solid #dbe3ef !important;

        border-radius: 12px !important;

        width: 40px !important;

        height: 40px !important;

        transition: all 0.2s ease !important;
    }

    [data-testid="stFileUploaderDeleteBtn"]:hover {

        border-color: #ef4444 !important;

        color: #ef4444 !important;

        background: #fef2f2 !important;
    }

    /* ==========================================================
       SUCCESS BANNER
    ========================================================== */

    .success-banner {

        padding: 1rem 1.25rem;

        border-radius: 14px;

        background: #ecfdf3;

        border: 1px solid #b7ebc6;

        color: #067647;

        font-weight: 600;
    }

    /* ==========================================================
       ERROR BANNER
    ========================================================== */

    .error-banner {

        padding: 1rem 1.25rem;

        border-radius: 14px;

        background: #fef3f2;

        border: 1px solid #f7c3c0;

        color: #b42318;

        font-weight: 600;
    }

    </style>
    """,
    unsafe_allow_html=True,
)

    country = (ctx or {}).get("country", "Singapore")

    # ───────────────────────────────────────────────────────────────
    # PAGE HEADER
    # ───────────────────────────────────────────────────────────────

    header = render_page_header(
        engine.get_workflow_title(),
        subtitle=f"{country} · {engine.get_workflow_description()}",
    )

    # ───────────────────────────────────────────────────────────────
    # STREAMLIT RUNTIME EXECUTION LAYER
    #
    # IMPORTANT:
    # These widgets MUST remain in the Streamlit execution layer.
    # They cannot exist purely inside HTML components.
    # ───────────────────────────────────────────────────────────────

    # ───────────────────────────────────────────────────────────────
    # LOAD LIVE RUNTIME STATE
    # ───────────────────────────────────────────────────────────────

    runtime_status = controller.get_pipeline_status()
    pipeline_result = st.session_state.get(
    "latest_pipeline_result"
)

    preview_session = controller.get_preview_session()

    uploads = controller.get_upload_dicts()

    # Operational lifecycle state (WorkflowStateRecord → dict)
    operational_state = runtime_status.get("operational_state", {})

    # Review coordination state (ReviewRecord → dict)
    review_record = controller.get_review_record()

    # ───────────────────────────────────────────────────────────────
    # KPI GRID — runtime driven
    # ───────────────────────────────────────────────────────────────

    runtime_cards = [
        {
            "title": "Uploaded Files",
            "value": str(runtime_status["upload_count"]),
            "icon": "📄",
            "subtitle": "Runtime uploads",
        },
        {
            "title": "Workflow Status",
            "value": format_workflow_state_label(
                operational_state.get("current_state", "DRAFT")
            ),
            "icon": "⚙",
            "subtitle": "Operational state",
        },
        {
            "title": "Preview Ready",
            "value": (
                "Yes"
                if runtime_status["preview_ready"]
                else "No"
            ),
            "icon": "👁",
            "subtitle": "Preview runtime",
        },
        {
            "title": "Validation",
            "value": (
                "Passed"
                if runtime_status["validation_passed"]
                else "Pending"
            ),
            "icon": "✔",
            "subtitle": "Validation runtime",
        },
    ]
    
    kpi_grid = render_kpi_grid(runtime_cards)

    # ───────────────────────────────────────────────────────────────
    # VALIDATION STATUS PANEL
    # ───────────────────────────────────────────────────────────────

    validation_html = ""

    if pipeline_result:

        if pipeline_result.validation_passed:

            validation_html = render_content_container(
                """
                <div class="success-banner">
                    Validation completed successfully.
                </div>
                """,
                title="Validation Runtime",
                subtitle="Enterprise validation pipeline",
            )

        else:

            validation_html = render_content_container(
                f"""
                <div class="error-banner">
                    {pipeline_result.error_message}

                    <br><br>

                    <pre>
                    validation_result_type:
                    {type(pipeline_result.validation_result)}

                    validation_result_dict:
                    {vars(pipeline_result.validation_result)}

                    validation_result_dir:
                    {dir(pipeline_result.validation_result)}
                    </pre>
                </div>
                """,
                title="Validation Runtime",
                subtitle="Validation pipeline failure",
            )
    # ───────────────────────────────────────────────────────────────
    # WORKFLOW STEPPER
    # Driven by WorkflowStateRuntime — single source of operational truth.
    # ───────────────────────────────────────────────────────────────

    current_workflow_state = controller.get_current_workflow_state()

    stepper = render_workflow_stepper_from_operational_state(
        current_workflow_state,
        title=engine.get_workflow_title(),
        show_progress=True,
    )

    stepper_container = render_content_container(
        stepper,
        title="Workflow Runtime",
        subtitle="Enterprise operational progression",
        size="large",
    )

    # ───────────────────────────────────────────────────────────────
    # WORKFLOW STATUS PANEL
    # ───────────────────────────────────────────────────────────────

    status_panel = render_workflow_status_from_engine(engine)

    # ───────────────────────────────────────────────────────────────
    # MAIN WORKSPACE
    # ───────────────────────────────────────────────────────────────

    main_area = render_two_column(
        stepper_container,
        status_panel,
        ratio="2-1",
    )

    # ───────────────────────────────────────────────────────────────
    # PROCESS FLOW
    # Driven by WorkflowStateRuntime — Review & Confirm stays active
    # until APPROVED or COMPLETED transition occurs.
    # ───────────────────────────────────────────────────────────────

    flow = render_process_flow_from_operational_state(
        current_workflow_state,
        title="Operational Runtime Flow",
    )

    # ───────────────────────────────────────────────────────────────
    # UPLOAD STATUS PANEL
    # ───────────────────────────────────────────────────────────────

    upload_panel = render_upload_status(
        total=runtime_status["upload_count"],
        validated=(
            1 if runtime_status["validation_passed"] else 0
        ),
        failed=(
            0 if runtime_status["validation_passed"] else 1
        ),
    )

    # ───────────────────────────────────────────────────────────────
    # FILE CARDS
    # ───────────────────────────────────────────────────────────────

    file_cards_html = ""

    if uploads:

        cards = []

        for upload in uploads:

            cards.append(
                {
                    "name": upload.get("filename", "Uploaded File"),
                    "size": str(upload.get("file_size", "")),
                    "file_type": upload.get("extension", ""),
                    "status": (
                        "validated"
                        if runtime_status["validation_passed"]
                        else "processing"
                    ),
                }
            )

        file_cards_html = render_file_card_list(cards)

    # ───────────────────────────────────────────────────────────────
    # PREVIEW TABLE
    # ───────────────────────────────────────────────────────────────

    preview_table_html = ""

    if preview_session:

        rows = preview_session.get("preview_rows", [])

        if rows:

            sample_row = rows[0]

            columns = [
                TableColumn(
                    key=key,
                    label=key.replace("_", " ").title(),
                )
                for key in sample_row.keys()
            ]

            preview_table_html = render_enterprise_table(
                columns=columns,
                rows=rows[:15],
                title="Runtime Preview Dataset",
                show_row_numbers=True,
            )

    # ───────────────────────────────────────────────────────────────
    # FALLBACK EMPTY STATE
    # ───────────────────────────────────────────────────────────────

    if not preview_table_html:

        preview_table_html = render_content_container(
            """
            <div class="placeholder-box placeholder-medium">
                Upload a payroll file to generate runtime preview data.
            </div>
            """,
            title="Preview Workspace",
            subtitle="Runtime preview output will appear here",
        )

    # ───────────────────────────────────────────────────────────────
    # FILES CONTAINER
    # ───────────────────────────────────────────────────────────────

    upload_box_html = """
    <div class="enterprise-upload-box">

        <div class="enterprise-upload-title">
            Upload Payroll File
        </div>

        <div class="enterprise-upload-subtitle">
            Upload payroll input files for runtime processing.
        </div>

        <div class="enterprise-upload-runtime-note">
         Select a payroll file using the uploader above to begin validation and runtime processing.
         </div>

    </div>
    """

    files_container = render_content_container(
        upload_box_html + file_cards_html,
        title="Upload Runtime Sessions",
        subtitle="Runtime-managed upload batches",
    )
    # ───────────────────────────────────────────────────────────────
    # WORKFLOW STATE
    # ───────────────────────────────────────────────────────────────

    workflow_state_html = render_content_container(
        render_workflow_state_card(operational_state, show_header=False),
        title="Workflow State",
        subtitle="Enterprise operational lifecycle",
    )

    # ───────────────────────────────────────────────────────────────
    # REVIEW QUEUE
    # ───────────────────────────────────────────────────────────────

    review_queue_html = render_content_container(
        render_review_queue_card(review_record, show_header=False),
        title="Review Queue",
        subtitle="Operational review coordination",
    )

    # ───────────────────────────────────────────────────────────────
    # APPROVAL QUEUE
    # Renders ONLY after review lifecycle has completed.
    # Activation states: REVIEW_COMPLETED, APPROVAL_PENDING,
    #                    APPROVED, COMPLETED
    # (UNDER_REVIEW alone does NOT activate approval queue)
    # ───────────────────────────────────────────────────────────────

    approval_record = controller.get_approval_record()

    # Determine review status from review record
    _review_status   = review_record.get("review_status", "")
    _approval_states = {
    "APPROVAL_PENDING",
    "APPROVED",
    "COMPLETED",
    "REJECTED",
    "REUPLOAD_REQUIRED",
 }

    _approval_active = (
        current_workflow_state in _approval_states
    )

    approval_queue_html  = ""
    approval_notes_html  = ""

    if _approval_active:
        approval_queue_html = render_content_container(
            render_approval_queue_card(approval_record, show_header=False),
            title="Approval Queue",
            subtitle="Operational approval governance",
        )
        approval_notes_html = render_content_container(
            render_approval_notes_panel(approval_record, show_header=False),
            title="Approval Notes",
            subtitle="Approval commentary and audit trail",
        )

    # ───────────────────────────────────────────────────────────────
    # REVIEW COMMENTS
    # ───────────────────────────────────────────────────────────────

    review_comments_html = render_content_container(
        render_review_comments_panel(review_record, show_header=False),
        title="Review Comments",
        subtitle="Operational reviewer notes",
    )

    # ───────────────────────────────────────────────────────────────
    # RETURN FULL WORKSPACE HTML
    # ───────────────────────────────────────────────────────────────

    # NOTE: Phase 4 operational action panel and audit timeline are
    # rendered AFTER this return via render_payroll_operational_actions()
    # which must be called from the page entrypoint. Those sections use
    # native Streamlit widgets (st.button, st.text_input) and cannot
    # live inside an HTML return string.

    return (
        header
        + kpi_grid
        + workflow_state_html
        + review_queue_html
        + review_comments_html
        + approval_queue_html
        + approval_notes_html
        + validation_html
        + upload_panel
        + files_container
        + main_area
        + flow
        + preview_table_html
    )


# ════════════════════════════════════════════════════════════════════
# PHASE 4 — OPERATIONAL ACTION + AUDIT RENDERING
# ════════════════════════════════════════════════════════════════════

def render_payroll_operational_actions(
    ctx: dict | None = None,
) -> None:
    """
    Render Phase 4 operational action panel and audit timeline.

    MUST be called from the page entrypoint AFTER the main HTML output
    has been rendered. These sections use native Streamlit widgets
    (st.button, st.text_input) so they cannot live inside the HTML
    return string.

    Placement:
    - Operational Actions: below review/approval queues
    - Audit Timeline:      below Operational Actions
    """

    controller = get_controller_for_workflow(WORKFLOW_ID)

    # ── Operational Actions ────────────────────────────────────────
    st.markdown("---")
    render_action_panel(
        controller   = controller,
        performed_by = "Payroll Ops SG",
    )

    # ── Audit Timeline ─────────────────────────────────────────────
    st.markdown("---")
    audit_history = controller.get_audit_history()
    render_audit_timeline_panel(
        audit_history = audit_history,
        title         = "Operational Audit Timeline",
        subtitle      = "Immutable runtime action history",
    )


# ════════════════════════════════════════════════════════════════════
# STREAMLIT WORKFLOW NAVIGATION
# ════════════════════════════════════════════════════════════════════

def render_workflow_nav_buttons(workflow_id: str) -> None:
    """
    Render workflow navigation controls.

    IMPORTANT:
    Buttons remain in native Streamlit layer so reruns work correctly.
    """

    engine = WorkflowEngine.for_workflow(workflow_id)

    controller = get_controller_for_workflow(workflow_id)

    col_back, col_spacer, col_next = st.columns([1, 6, 1])

    with col_back:

        if engine.can_retreat():

            if st.button(
                "← Back",
                key=f"wf_back_{workflow_id}",
            ):
                controller.retreat_workflow()
                st.rerun()

    with col_next:

        if engine.can_advance():

            label = (
                "Complete ✓"
                if engine.is_last_step()
                else "Next →"
            )

            if st.button(
                label,
                key=f"wf_next_{workflow_id}",
                type="primary",
            ):
                controller.advance_workflow()
                st.rerun()

    # Reset workflow

    if engine.is_complete or engine.state.is_blocked:

        if st.button(
            "↺ Reset Workflow",
            key=f"wf_reset_{workflow_id}",
        ):

            controller.reset_workflow()

            # Clear upload tracking state
            st.session_state.pop(
                "last_uploaded_filename",
                None,
            )

            st.session_state.pop(
                "latest_pipeline_result",
                None,
            )

            st.rerun()