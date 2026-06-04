"""
core/preview/preview_engine.py
────────────────────────────────
Central preview orchestration engine.

The PreviewEngine is the single entry point for all preview operations.
It connects:
    - StagingContext     (staged record batches)
    - ValidationContext  (validation summaries)
    - WorkflowContext    (workflow state)
    - PreviewContext     (Streamlit session persistence)
    - PreviewFormatter   (display-ready row formatting)
    - PreviewSummary     (aggregated KPI / summary generation)

Runtime flow
────────────
    StagingBatch(status=READY_FOR_PREVIEW)
        ↓
    PreviewEngine.build_preview()           ← THIS LAYER
        ↓
    PreviewSession (persisted in PreviewContext)
        ↓
    Review-step UI renders tables + KPI cards

Usage from a workflow page
──────────────────────────
    from core.preview.preview_engine import PreviewEngine

    engine = PreviewEngine()

    # Build a preview from a staged batch:
    session = engine.build_preview_from_batch(
        batch_id      = batch.batch_id,
        workflow_id   = "payroll_input_creation",
        validation_id = result.validation_id,
    )

    # Render-ready structures:
    print(session["preview_rows"])      # list[dict[str, str]] — formatted rows
    print(session["batch_kpi_cards"])   # list[dict] — for render_kpi_grid()
    print(session["columns"])           # list[dict] — for render_enterprise_table()

    # Upload batch preview:
    session = engine.build_upload_preview(upload_records=[rec.to_dict(), ...])

    # Workflow preview:
    session = engine.build_workflow_preview(workflow_records=[...])

Architecture rules
───────────────────
- NO business calculations.
- NO payroll/leave/reconciliation logic.
- NO permanent persistence.
- All state persisted via PreviewContext (Streamlit session_state).
- Preview sessions stored as plain dicts — no object coupling to UI.
"""

from __future__ import annotations

import uuid
from typing import Any, Optional

from core.preview.preview_formatter import (
    format_batch_preview_rows,
    format_validation_error_row,
    format_stage_result_row,
    format_upload_row,
    format_workflow_row,
    get_preview_columns,
    UPLOAD_PREVIEW_COLUMNS,
    WORKFLOW_PREVIEW_COLUMNS,
    VALIDATION_ERROR_COLUMNS,
    STAGE_RESULT_COLUMNS,
    fmt_payroll_cycle,
)
from core.preview.preview_summary import (
    build_batch_summary,
    build_batch_kpi_cards,
    build_validation_summary,
    build_validation_kpi_cards,
    build_upload_summary,
    build_upload_kpi_cards,
    build_workflow_summary,
    build_workflow_kpi_cards,
    build_field_mapping_summary,
    build_field_mapping_kpi_cards,
    build_operations_summary,
    build_operations_kpi_cards,
)
from core.preview.preview_context import (
    init_preview_session,
    start_preview_session,
    save_preview_session,
    load_preview_session,
    get_preview_id_for_workflow,
    get_preview_id_for_batch,
    get_batch_data_for_preview,
    get_validation_data_for_preview,
    get_workflow_state_for_preview,
    preview_is_ready_for_workflow,
)


class PreviewEngine:
    """
    Orchestrates preview dataset construction.

    Stateless between calls — all session state is delegated to PreviewContext.
    Instantiate once per page render cycle.
    """

    # ════════════════════════════════════════════════════════════════
    # PRIMARY ENTRY POINTS
    # ════════════════════════════════════════════════════════════════

    def build_preview_from_batch(
        self,
        batch_id:      str,
        *,
        workflow_id:   Optional[str] = None,
        validation_id: Optional[str] = None,
        upload_id:     Optional[str] = None,
        currency:      str = "",
        preview_limit: int = 20,
    ) -> dict:
        """
        Build a full preview session from a staged batch.

        Pulls the batch from StagingContext, formats preview rows,
        generates KPI cards and summaries, then persists to PreviewContext.

        Parameters
        ----------
        batch_id      : ID of the StagingBatch to preview.
        workflow_id   : Links preview to a workflow session.
        validation_id : Links preview to a validation run.
        upload_id     : Links preview to an upload record.
        currency      : Optional currency override for monetary columns.
        preview_limit : Max rows in the preview grid (default 20).

        Returns
        -------
        Preview session dict. Identical to what is stored in PreviewContext.
        """
        # ── Pull staged batch data ────────────────────────────────
        batch_data = get_batch_data_for_preview(batch_id)
        if batch_data is None:
            return self._empty_session(
                reason=f"Batch '{batch_id}' not found or not preview-ready.",
                workflow_id=workflow_id,
            )

        # ── Resolve linkage IDs ───────────────────────────────────
        wf_id  = workflow_id   or batch_data.get("workflow_id")
        val_id = validation_id or batch_data.get("validation_id")
        up_id  = upload_id     or batch_data.get("upload_id")

        # ── Pull validation data ──────────────────────────────────
        val_raw     = get_validation_data_for_preview(val_id) if val_id else {}
        val_summary = build_validation_summary(val_raw or {})

        # ── Build summaries ───────────────────────────────────────
        batch_summary = build_batch_summary(batch_data)
        batch_kpis    = build_batch_kpi_cards(batch_summary, val_summary)
        val_kpis      = build_validation_kpi_cards(val_summary)

        # ── Format preview rows ───────────────────────────────────
        dataset_type_id = batch_data.get("dataset_type_id", "")
        raw_records     = batch_data.get("records", [])
        preview_rows    = format_batch_preview_rows(
            raw_records, dataset_type_id,
            limit=preview_limit,
            currency=currency or _infer_currency(raw_records),
        )
        columns = get_preview_columns(dataset_type_id)

        # ── Format validation error rows ──────────────────────────
        error_rows   = [format_validation_error_row(e) for e in val_summary.get("error_list", [])]
        warning_rows = [format_validation_error_row(w) for w in val_summary.get("warning_list", [])]
        stage_rows   = [format_stage_result_row(s) for s in val_summary.get("stage_breakdown", [])]

        # ── Determine readiness ───────────────────────────────────
        is_ready = (
            batch_summary.get("is_preview_ready", False)
            and val_summary.get("may_proceed", True)
        )

        # ── Build session payload ─────────────────────────────────
        preview_id  = str(uuid.uuid4())
        session = {
            "preview_id":       preview_id,
            "batch_id":         batch_id,
            "workflow_id":      wf_id,
            "validation_id":    val_id,
            "upload_id":        up_id,
            "dataset_type_id":  dataset_type_id,
            "label":            batch_summary.get("label", ""),
            "payroll_cycle":    batch_summary.get("payroll_cycle", ""),
            "company_id":       batch_summary.get("company_id", ""),
            "country":          batch_summary.get("country", ""),
            "record_count":     batch_summary.get("record_count", 0),
            "is_ready":         is_ready,
            # Table data
            "preview_rows":     preview_rows,
            "columns":          columns,
            "error_rows":       error_rows,
            "warning_rows":     warning_rows,
            "stage_rows":       stage_rows,
            "error_columns":    VALIDATION_ERROR_COLUMNS,
            "stage_columns":    STAGE_RESULT_COLUMNS,
            # KPI cards
            "batch_kpi_cards":  batch_kpis,
            "validation_kpi_cards": val_kpis,
            # Summaries
            "batch_summary":    batch_summary,
            "validation_summary": val_summary,
            # Meta
            "preview_limit":    preview_limit,
            "source":           "batch",
        }

        # ── Persist and register ──────────────────────────────────
        start_preview_session(
            preview_id,
            workflow_id=wf_id,
            batch_id=batch_id,
            validation_id=val_id,
            upload_id=up_id,
        )
        save_preview_session(preview_id, session)
        return session

    # ────────────────────────────────────────────────────────────────

    def build_upload_preview(
        self,
        upload_records: list[dict],
        *,
        workflow_id: Optional[str] = None,
        title: str = "Upload Preview",
    ) -> dict:
        """
        Build a preview session from a list of UploadRecord dicts.

        Generates an upload summary with KPI cards and a formatted
        upload preview table — no staged batch required.

        Parameters
        ----------
        upload_records : List of UploadRecord.to_dict() snapshots.
        workflow_id    : Links preview to a workflow session.
        title          : Descriptive label for the preview session.
        """
        upload_summary = build_upload_summary(upload_records)
        upload_kpis    = build_upload_kpi_cards(upload_summary)
        preview_rows   = [format_upload_row(r) for r in upload_records]

        is_ready = (
            upload_summary.get("failed_count", 0) == 0
            and upload_summary.get("validated_count", 0) > 0
        )

        preview_id = str(uuid.uuid4())
        session = {
            "preview_id":      preview_id,
            "workflow_id":     workflow_id,
            "is_ready":        is_ready,
            "label":           title,
            "source":          "upload",
            "record_count":    upload_summary.get("total_files", 0),
            "preview_rows":    preview_rows,
            "columns":         UPLOAD_PREVIEW_COLUMNS,
            "upload_kpi_cards": upload_kpis,
            "upload_summary":  upload_summary,
        }

        start_preview_session(preview_id, workflow_id=workflow_id)
        save_preview_session(preview_id, session)
        return session

    # ────────────────────────────────────────────────────────────────

    def build_workflow_preview(
        self,
        workflow_records: list[dict],
        *,
        workflow_id: Optional[str] = None,
        title: str = "Workflow Overview",
    ) -> dict:
        """
        Build a preview session from a list of WorkflowRecord dicts.

        Generates a workflow operational summary with KPI cards and table.

        Parameters
        ----------
        workflow_records : List of WorkflowRecord.to_dict() snapshots.
        workflow_id      : Active workflow context ID.
        title            : Descriptive label.
        """
        wf_summary = build_workflow_summary(workflow_records)
        wf_kpis    = build_workflow_kpi_cards(wf_summary)
        preview_rows = [format_workflow_row(r) for r in workflow_records]

        is_ready = wf_summary.get("total", 0) > 0

        preview_id = str(uuid.uuid4())
        session = {
            "preview_id":        preview_id,
            "workflow_id":       workflow_id,
            "is_ready":          is_ready,
            "label":             title,
            "source":            "workflow",
            "record_count":      wf_summary.get("total", 0),
            "preview_rows":      preview_rows,
            "columns":           WORKFLOW_PREVIEW_COLUMNS,
            "workflow_kpi_cards": wf_kpis,
            "workflow_summary":  wf_summary,
        }

        start_preview_session(preview_id, workflow_id=workflow_id)
        save_preview_session(preview_id, session)
        return session

    # ────────────────────────────────────────────────────────────────

    def build_validation_preview(
        self,
        validation_id: str,
        *,
        workflow_id: Optional[str] = None,
    ) -> dict:
        """
        Build a preview session focused on validation results.

        Pulls the validation run from ValidationContext and generates
        error/warning tables and KPI cards.

        Parameters
        ----------
        validation_id : Validation run to preview.
        workflow_id   : Links preview to a workflow session.
        """
        val_raw     = get_validation_data_for_preview(validation_id)
        val_summary = build_validation_summary(val_raw or {})
        val_kpis    = build_validation_kpi_cards(val_summary)

        error_rows   = [format_validation_error_row(e) for e in val_summary.get("error_list", [])]
        warning_rows = [format_validation_error_row(w) for w in val_summary.get("warning_list", [])]
        stage_rows   = [format_stage_result_row(s) for s in val_summary.get("stage_breakdown", [])]

        is_ready = val_summary.get("may_proceed", False)

        preview_id = str(uuid.uuid4())
        session = {
            "preview_id":     preview_id,
            "validation_id":  validation_id,
            "workflow_id":    workflow_id,
            "is_ready":       is_ready,
            "label":          "Validation Results",
            "source":         "validation",
            "record_count":   val_summary.get("total_rows", 0),
            "preview_rows":   error_rows,    # primary table = errors
            "columns":        VALIDATION_ERROR_COLUMNS,
            "warning_rows":   warning_rows,
            "stage_rows":     stage_rows,
            "stage_columns":  STAGE_RESULT_COLUMNS,
            "validation_kpi_cards": val_kpis,
            "validation_summary":   val_summary,
        }

        start_preview_session(preview_id, workflow_id=workflow_id, validation_id=validation_id)
        save_preview_session(preview_id, session)
        return session

    # ────────────────────────────────────────────────────────────────

    def build_operations_preview(
        self,
        workflow_records:  list[dict],
        upload_records:    list[dict],
        validation_id:     Optional[str] = None,
        *,
        workflow_id: Optional[str] = None,
    ) -> dict:
        """
        Build a combined operations dashboard preview session.

        Aggregates workflow, upload, and validation data into a single
        top-level dashboard structure.

        Parameters
        ----------
        workflow_records  : List of WorkflowRecord dicts.
        upload_records    : List of UploadRecord dicts.
        validation_id     : Optional validation run to include.
        workflow_id       : Active workflow context ID.
        """
        wf_summary     = build_workflow_summary(workflow_records)
        upload_summary = build_upload_summary(upload_records)

        val_raw     = get_validation_data_for_preview(validation_id) if validation_id else {}
        val_summary = build_validation_summary(val_raw or {})

        ops_summary = build_operations_summary(wf_summary, upload_summary, val_summary)
        ops_kpis    = build_operations_kpi_cards(ops_summary)
        wf_kpis     = build_workflow_kpi_cards(wf_summary)
        upload_kpis = build_upload_kpi_cards(upload_summary)

        # Preview tables
        wf_rows     = [format_workflow_row(r) for r in workflow_records[:20]]
        upload_rows = [format_upload_row(r) for r in upload_records[:20]]

        is_ready = wf_summary.get("total", 0) > 0

        preview_id = str(uuid.uuid4())
        session = {
            "preview_id":          preview_id,
            "workflow_id":         workflow_id,
            "validation_id":       validation_id,
            "is_ready":            is_ready,
            "label":               "Operations Dashboard",
            "source":              "operations",
            "record_count":        wf_summary.get("total", 0),
            # Ops-level
            "ops_kpi_cards":       ops_kpis,
            "ops_summary":         ops_summary,
            # Workflow panel
            "workflow_preview_rows": wf_rows,
            "workflow_columns":    WORKFLOW_PREVIEW_COLUMNS,
            "workflow_kpi_cards":  wf_kpis,
            "workflow_summary":    wf_summary,
            # Upload panel
            "upload_preview_rows": upload_rows,
            "upload_columns":      UPLOAD_PREVIEW_COLUMNS,
            "upload_kpi_cards":    upload_kpis,
            "upload_summary":      upload_summary,
            # Validation panel
            "validation_kpi_cards": build_validation_kpi_cards(val_summary),
            "validation_summary":   val_summary,
        }

        start_preview_session(preview_id, workflow_id=workflow_id, validation_id=validation_id)
        save_preview_session(preview_id, session)
        return session

    # ════════════════════════════════════════════════════════════════
    # FIELD MAPPING PREVIEW
    # ════════════════════════════════════════════════════════════════

    def build_field_mapping_preview(
        self,
        source_columns:   list[str],
        mapped_columns:   list[str],
        required_columns: list[str],
        *,
        workflow_id: Optional[str] = None,
    ) -> dict:
        """
        Build a preview session for a column mapping inspection panel.

        Shows which source columns were mapped, which are missing, and
        which are extra — without any transformation logic.

        Parameters
        ----------
        source_columns   : Columns in the uploaded file.
        mapped_columns   : Columns successfully mapped to internal fields.
        required_columns : Columns required by the upload contract.
        workflow_id      : Links preview to a workflow session.
        """
        mapping_summary = build_field_mapping_summary(
            source_columns, mapped_columns, required_columns
        )
        mapping_kpis = build_field_mapping_kpi_cards(mapping_summary)

        # Build a table of mapping details
        mapping_rows = self._build_mapping_rows(
            source_columns, mapped_columns, required_columns
        )
        mapping_columns = [
            {"key": "column",    "label": "Source Column",   "cell_type": "text"},
            {"key": "mapped_to", "label": "Mapped To",       "cell_type": "text"},
            {"key": "required",  "label": "Required",        "cell_type": "text",  "width": "90px"},
            {"key": "status",    "label": "Status",          "cell_type": "badge", "width": "120px", "align": "center"},
        ]

        is_ready = len(mapping_summary.get("required_missing", [])) == 0

        preview_id = str(uuid.uuid4())
        session = {
            "preview_id":      preview_id,
            "workflow_id":     workflow_id,
            "is_ready":        is_ready,
            "label":           "Field Mapping Preview",
            "source":          "field_mapping",
            "record_count":    len(source_columns),
            "preview_rows":    mapping_rows,
            "columns":         mapping_columns,
            "mapping_kpi_cards": mapping_kpis,
            "mapping_summary": mapping_summary,
        }

        start_preview_session(preview_id, workflow_id=workflow_id)
        save_preview_session(preview_id, session)
        return session

    # ════════════════════════════════════════════════════════════════
    # SESSION ACCESSORS  (read-only; no session mutation)
    # ════════════════════════════════════════════════════════════════

    def get_preview_session(self, preview_id: str) -> Optional[dict]:
        """Return a stored preview session dict, or None."""
        return load_preview_session(preview_id)

    def get_preview_for_workflow(self, workflow_id: str) -> Optional[dict]:
        """Return the latest preview session for a workflow, or None."""
        pid = get_preview_id_for_workflow(workflow_id)
        return load_preview_session(pid) if pid else None

    def get_preview_for_batch(self, batch_id: str) -> Optional[dict]:
        """Return the preview session for a staged batch, or None."""
        pid = get_preview_id_for_batch(batch_id)
        return load_preview_session(pid) if pid else None

    def is_preview_ready(self, workflow_id: str) -> bool:
        """Return True if the workflow has a ready preview session."""
        return preview_is_ready_for_workflow(workflow_id)

    # ════════════════════════════════════════════════════════════════
    # FACTORY — build from upstream context (no batch_id required)
    # ════════════════════════════════════════════════════════════════

    def build_preview_for_workflow(
        self,
        workflow_id:   str,
        *,
        currency:      str = "",
        preview_limit: int = 20,
    ) -> dict:
        """
        Auto-discover the latest staged batch for a workflow and build preview.

        Convenience factory for workflow step renderers that don't hold
        explicit batch_id references.

        Returns an empty session dict if no ready batch exists.
        """
        try:
            from core.staging.staging_context import get_latest_batch_for_workflow
            batch = get_latest_batch_for_workflow(workflow_id)
        except Exception:
            batch = None

        if batch is None or not batch.is_preview_ready:
            return self._empty_session(
                reason=(
                    "No staged batch is ready for preview. "
                    "Complete upload and validation steps first."
                ),
                workflow_id=workflow_id,
            )

        return self.build_preview_from_batch(
            batch.batch_id,
            workflow_id=workflow_id,
            validation_id=batch.validation_id,
            upload_id=batch.upload_id,
            currency=currency,
            preview_limit=preview_limit,
        )

    # ════════════════════════════════════════════════════════════════
    # INTERNAL HELPERS
    # ════════════════════════════════════════════════════════════════

    @staticmethod
    def _empty_session(reason: str = "", workflow_id: Optional[str] = None) -> dict:
        """Return a safely empty preview session dict."""
        return {
            "preview_id":    None,
            "workflow_id":   workflow_id,
            "is_ready":      False,
            "label":         "No Preview Available",
            "source":        "empty",
            "record_count":  0,
            "preview_rows":  [],
            "columns":       [],
            "reason":        reason,
            "batch_kpi_cards":       [],
            "validation_kpi_cards":  [],
            "batch_summary":         {},
            "validation_summary":    {},
        }

    @staticmethod
    def _build_mapping_rows(
        source_columns:   list[str],
        mapped_columns:   list[str],
        required_columns: list[str],
    ) -> list[dict[str, str]]:
        """Build display rows for the field mapping preview table."""
        mapped_set   = set(mapped_columns)
        required_set = set(required_columns)
        rows = []
        for col in source_columns:
            is_mapped   = col in mapped_set
            is_required = col in required_set
            if is_mapped:
                status = "success:Mapped"
            elif is_required:
                status = "danger:Missing Required"
            else:
                status = "neutral:Extra"
            rows.append({
                "column":    col,
                "mapped_to": col if is_mapped else "—",
                "required":  "Yes" if is_required else "No",
                "status":    status,
            })
        # Add required columns absent from the source
        for col in sorted(required_set - set(source_columns)):
            rows.append({
                "column":    col,
                "mapped_to": "—",
                "required":  "Yes",
                "status":    "danger:Missing Required",
            })
        return rows


# ════════════════════════════════════════════════════════════════════
# MODULE-LEVEL CONVENIENCE FUNCTIONS
# ════════════════════════════════════════════════════════════════════

def get_preview_for_workflow(workflow_id: str) -> Optional[dict]:
    """
    Return the latest preview session dict for a workflow,
    without instantiating the full PreviewEngine.

    Used by dashboard widgets and status panels.
    """
    return PreviewEngine().get_preview_for_workflow(workflow_id)


def build_quick_upload_preview(
    upload_records: list[dict],
    workflow_id: Optional[str] = None,
) -> dict:
    """
    Convenience wrapper — build an upload preview in one call.

    Used by upload step renderers after Streamlit file ingestion.
    """
    return PreviewEngine().build_upload_preview(upload_records, workflow_id=workflow_id)


def build_quick_validation_preview(
    validation_id: str,
    workflow_id:   Optional[str] = None,
) -> dict:
    """
    Convenience wrapper — build a validation result preview in one call.

    Used by the validate step renderer after pipeline execution.
    """
    return PreviewEngine().build_validation_preview(validation_id, workflow_id=workflow_id)


# ════════════════════════════════════════════════════════════════════
# INTERNAL UTILITIES
# ════════════════════════════════════════════════════════════════════

def _infer_currency(records: list[dict]) -> str:
    """Infer the most common currency from a record list."""
    if not records:
        return ""
    from collections import Counter
    currencies = [r.get("currency", "") for r in records if r.get("currency")]
    if not currencies:
        return ""
    return Counter(currencies).most_common(1)[0][0]
