"""
core/orchestration/preview_runtime.py
──────────────────────────────────────
Preview orchestration runtime.

Bridges the staging layer with the PreviewEngine and the UI rendering
systems. Owns the preview dataset construction lifecycle for a staged batch:

    StagingBatch (READY_FOR_PREVIEW)
        ↓
    PreviewRuntime.build()
        ↓
    PreviewEngine.build_preview_from_batch()
        ↓
    Preview session (persisted in PreviewContext)
        ↓
    WorkflowRuntime reads .is_ready to gate step advancement
        ↓
    UI consumes preview_rows, columns, kpi_cards

Integration points
──────────────────
- PreviewEngine    : builds preview sessions from staged batches
- PreviewContext   : session persistence layer
- StagingRuntime   : provides batch_id and staging status
- WorkflowRuntime  : reads preview readiness for step gating

Design rules
────────────
- NO business calculations.
- NO payroll logic.
- Orchestration only — wraps PreviewEngine without duplicating it.
- Returns plain dict preview sessions for UI consumption.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from core.preview.preview_engine import PreviewEngine
from core.preview.preview_context import (
    preview_is_ready_for_workflow,
    get_preview_metadata,
    get_preview_id_for_workflow,
    load_preview_session,
    build_preview_validator,
    get_preview_status_badge,
    clear_preview_session,
    clear_all_preview_sessions,
)


# ════════════════════════════════════════════════════════════════════
# PREVIEW RUNTIME RESULT
# ════════════════════════════════════════════════════════════════════

@dataclass
class PreviewRuntimeResult:
    """
    Structured result returned by PreviewRuntime operations.

    The .session dict is the full preview session payload as produced
    by PreviewEngine and persisted in PreviewContext. UI components
    consume it directly via the key conventions defined in preview_engine.py.
    """
    is_ready:       bool
    preview_id:     Optional[str]
    workflow_id:    Optional[str]
    source:         str                         = ""   # batch | upload | workflow | empty
    record_count:   int                         = 0
    error_message:  str                         = ""

    # Full session dict — ready for UI rendering
    session:        dict                        = field(default_factory=dict, repr=False)

    def to_dict(self) -> dict:
        return {
            "is_ready":     self.is_ready,
            "preview_id":   self.preview_id,
            "workflow_id":  self.workflow_id,
            "source":       self.source,
            "record_count": self.record_count,
            "error_message":self.error_message,
        }


# ════════════════════════════════════════════════════════════════════
# PREVIEW RUNTIME
# ════════════════════════════════════════════════════════════════════

class PreviewRuntime:
    """
    Orchestrates preview session construction and management.

    Wraps PreviewEngine with orchestration-level concerns:
      - Receives batch_id / workflow_id from RuntimeController
      - Delegates session construction to PreviewEngine
      - Exposes review-readiness flags for WorkflowRuntime
      - Provides UI-ready session accessors

    Instantiated by RuntimeController. Stateless between calls.
    """

    def __init__(self) -> None:
        self._engine = PreviewEngine()

    # ════════════════════════════════════════════════════════════════
    # PRIMARY ENTRY POINTS
    # ════════════════════════════════════════════════════════════════

    def build_from_batch(
        self,
        batch_id:      str,
        *,
        workflow_id:   Optional[str] = None,
        validation_id: Optional[str] = None,
        upload_id:     Optional[str] = None,
        currency:      str           = "",
        preview_limit: int           = 20,
    ) -> PreviewRuntimeResult:
        """
        Build a preview session from a staged batch.

        This is the primary path called after StagingRuntime confirms
        a batch is READY_FOR_PREVIEW.

        Parameters
        ----------
        batch_id      : ID of the StagingBatch to preview.
        workflow_id   : Links preview to workflow session for gating.
        validation_id : Links preview to a validation run.
        upload_id     : Links preview to an upload record.
        currency      : Optional currency override for monetary columns.
        preview_limit : Max records in the preview grid.

        Returns
        -------
        PreviewRuntimeResult — always returned; check .is_ready.
        """
        session = self._engine.build_preview_from_batch(
            batch_id,
            workflow_id   = workflow_id,
            validation_id = validation_id,
            upload_id     = upload_id,
            currency      = currency,
            preview_limit = preview_limit,
        )
        return self._wrap_session(session)

    def build_for_workflow(
        self,
        workflow_id:   str,
        *,
        currency:      str = "",
        preview_limit: int = 20,
    ) -> PreviewRuntimeResult:
        """
        Auto-discover the latest staged batch for a workflow and build preview.

        Convenience entry point for workflow step renderers that hold
        only a workflow_id. Delegates batch discovery to PreviewEngine.

        Returns
        -------
        PreviewRuntimeResult — is_ready=False if no ready batch exists.
        """
        session = self._engine.build_preview_for_workflow(
            workflow_id,
            currency      = currency,
            preview_limit = preview_limit,
        )
        return self._wrap_session(session)

    def build_upload_preview(
        self,
        upload_records: list[dict],
        *,
        workflow_id: Optional[str] = None,
        title:       str           = "Upload Preview",
    ) -> PreviewRuntimeResult:
        """
        Build a preview session from a list of UploadRecord dicts.

        Used after UploadRuntime.ingest() to generate an upload step
        summary before validation is run.
        """
        session = self._engine.build_upload_preview(
            upload_records,
            workflow_id = workflow_id,
            title       = title,
        )
        return self._wrap_session(session)

    def build_validation_preview(
        self,
        validation_id: str,
        *,
        workflow_id: Optional[str] = None,
    ) -> PreviewRuntimeResult:
        """
        Build a preview session focused on validation results.

        Used to render error/warning tables after the validation step.
        """
        session = self._engine.build_validation_preview(
            validation_id,
            workflow_id = workflow_id,
        )
        return self._wrap_session(session)

    def build_field_mapping_preview(
        self,
        source_columns:   list[str],
        mapped_columns:   list[str],
        required_columns: list[str],
        *,
        workflow_id: Optional[str] = None,
    ) -> PreviewRuntimeResult:
        """
        Build a column mapping inspection preview session.

        Shows which source columns were mapped, missing, or extra.
        Used during the upload/validate step before full processing.
        """
        session = self._engine.build_field_mapping_preview(
            source_columns,
            mapped_columns,
            required_columns,
            workflow_id = workflow_id,
        )
        return self._wrap_session(session)

    # ════════════════════════════════════════════════════════════════
    # WORKFLOW GATING
    # ════════════════════════════════════════════════════════════════

    def is_ready(self, workflow_id: str) -> bool:
        """
        Return True if the workflow has a ready preview session.

        Delegates to PreviewContext — no execution side effects.
        """
        return preview_is_ready_for_workflow(workflow_id)

    def build_step_validator(self, workflow_id: str):
        """
        Return a WorkflowController-compatible validator for a step.

        Gates workflow advancement on preview readiness.
        """
        return build_preview_validator(workflow_id)

    # ════════════════════════════════════════════════════════════════
    # SESSION ACCESSORS
    # ════════════════════════════════════════════════════════════════

    def get_session(self, preview_id: str) -> Optional[dict]:
        """Return a stored preview session dict by ID, or None."""
        return load_preview_session(preview_id)

    def get_session_for_workflow(self, workflow_id: str) -> Optional[dict]:
        """Return the latest preview session dict for a workflow."""
        return self._engine.get_preview_for_workflow(workflow_id)

    def get_metadata(self, workflow_id: str) -> dict:
        """
        Return lightweight preview metadata for a workflow's session.

        Suitable for status panels without loading full session data.
        """
        return get_preview_metadata(workflow_id)

    def get_status_badge(self, workflow_id: str) -> tuple[str, str]:
        """
        Return (badge_css_class, status_text) for a workflow's preview.

        Parallel to WorkflowEngine.get_ui_status_badge().
        """
        return get_preview_status_badge(workflow_id)

    def get_preview_id(self, workflow_id: str) -> Optional[str]:
        """Return the current preview_id for a workflow, or None."""
        return get_preview_id_for_workflow(workflow_id)

    # ════════════════════════════════════════════════════════════════
    # SESSION MANAGEMENT
    # ════════════════════════════════════════════════════════════════

    def clear(self, preview_id: Optional[str] = None) -> None:
        """Clear a specific preview session, or the active session."""
        clear_preview_session(preview_id)

    def clear_all(self) -> None:
        """Wipe all preview state from the session."""
        clear_all_preview_sessions()

    # ════════════════════════════════════════════════════════════════
    # INTERNAL HELPERS
    # ════════════════════════════════════════════════════════════════

    @staticmethod
    def _wrap_session(session: dict) -> PreviewRuntimeResult:
        """Wrap a raw preview session dict into a PreviewRuntimeResult."""
        return PreviewRuntimeResult(
            is_ready    = session.get("is_ready", False),
            preview_id  = session.get("preview_id"),
            workflow_id = session.get("workflow_id"),
            source      = session.get("source", ""),
            record_count= session.get("record_count", 0),
            error_message = session.get("reason", ""),
            session     = session,
        )
