"""
core/staging/staging_context.py
─────────────────────────────────
Staging runtime context — Streamlit persistence layer.

Manages the StagingSessionStore in Streamlit session_state.
Bridges between the pure StagingEngine/StagingBatch layer and
the Streamlit runtime.

All UI code and page renderers interact with StagingContext —
never with StagingSessionStore or StagingBatch directly.

Session keys
────────────
staging_store          : StagingSessionStore  — the live in-memory store
staging_active_batch_id: str | None           — currently focused batch
staging_workflow_map   : dict                 — workflow_id → latest batch_id
staging_upload_map     : dict                 — upload_id → [batch_ids]

Integration points
──────────────────
- WorkflowContext : staging_context reads workflow status for gating
- ValidationContext: staging_context reads validation status for gating
- UploadRecord    : linked via upload_id on each StagingBatch
"""

from __future__ import annotations

from typing import Optional

import streamlit as st

from core.staging.staging_registry import StagingStatus, get_dataset_type
from core.staging.staging_session import StagingBatch, StagingSessionStore


# ════════════════════════════════════════════════════════════════════
# SESSION KEY CONSTANTS
# ════════════════════════════════════════════════════════════════════

_KEY_STORE            = "staging_store"
_KEY_ACTIVE_BATCH_ID  = "staging_active_batch_id"
_KEY_WORKFLOW_MAP     = "staging_workflow_map"      # workflow_id → latest batch_id
_KEY_UPLOAD_MAP       = "staging_upload_map"        # upload_id → latest batch_id


# ════════════════════════════════════════════════════════════════════
# INITIALIZATION
# ════════════════════════════════════════════════════════════════════

def init_staging_session() -> None:
    """
    Ensure all staging session keys are present.

    Call once at app startup alongside init_workflow_session()
    and init_validation_session().
    """
    if _KEY_STORE not in st.session_state:
        st.session_state[_KEY_STORE] = StagingSessionStore()
    if _KEY_ACTIVE_BATCH_ID not in st.session_state:
        st.session_state[_KEY_ACTIVE_BATCH_ID] = None
    if _KEY_WORKFLOW_MAP not in st.session_state:
        st.session_state[_KEY_WORKFLOW_MAP] = {}
    if _KEY_UPLOAD_MAP not in st.session_state:
        st.session_state[_KEY_UPLOAD_MAP] = {}


# ════════════════════════════════════════════════════════════════════
# BATCH LIFECYCLE
# ════════════════════════════════════════════════════════════════════

def register_batch(batch: StagingBatch) -> None:
    """
    Persist a StagingBatch to the session store and update index maps.

    Called by StagingEngine after creating or updating a batch.
    """
    _ensure_initialized()
    store: StagingSessionStore = st.session_state[_KEY_STORE]
    store.add(batch)

    # Update convenience index maps
    if batch.workflow_id:
        st.session_state[_KEY_WORKFLOW_MAP][batch.workflow_id] = batch.batch_id

    if batch.upload_id:
        st.session_state[_KEY_UPLOAD_MAP][batch.upload_id] = batch.batch_id


def update_batch(batch: StagingBatch) -> None:
    """
    Sync a mutated batch back to the session store.

    The batch must already be registered. Call after any status change
    (mark_staged, mark_ready_for_preview, mark_failed, etc.).
    """
    _ensure_initialized()
    store: StagingSessionStore = st.session_state[_KEY_STORE]
    # Re-register so indexes stay consistent after linkage field changes
    if store.get(batch.batch_id) is None:
        store.add(batch)
    else:
        store.update_indexes(batch)

    # Refresh workflow map (status may have changed)
    if batch.workflow_id:
        st.session_state[_KEY_WORKFLOW_MAP][batch.workflow_id] = batch.batch_id


def remove_batch(batch_id: str) -> None:
    """Remove a batch from the store and clean up index maps."""
    _ensure_initialized()
    store: StagingSessionStore = st.session_state[_KEY_STORE]
    batch = store.get(batch_id)
    if batch:
        # Clean up index maps
        wf_map = st.session_state[_KEY_WORKFLOW_MAP]
        up_map = st.session_state[_KEY_UPLOAD_MAP]
        if wf_map.get(batch.workflow_id) == batch_id:
            del wf_map[batch.workflow_id]
        if batch.upload_id and up_map.get(batch.upload_id) == batch_id:
            del up_map[batch.upload_id]
        # Clear active pointer if needed
        if st.session_state.get(_KEY_ACTIVE_BATCH_ID) == batch_id:
            st.session_state[_KEY_ACTIVE_BATCH_ID] = None
    store.remove(batch_id)


def clear_staging_session(workflow_id: Optional[str] = None) -> None:
    """
    Clear staging data from the session.

    If workflow_id is given, remove only batches for that workflow.
    If None, wipe the entire store.
    """
    _ensure_initialized()
    store: StagingSessionStore = st.session_state[_KEY_STORE]

    if workflow_id:
        for batch in store.get_by_workflow(workflow_id):
            batch.mark_expired()
            remove_batch(batch.batch_id)
    else:
        store.clear()
        st.session_state[_KEY_ACTIVE_BATCH_ID] = None
        st.session_state[_KEY_WORKFLOW_MAP]    = {}
        st.session_state[_KEY_UPLOAD_MAP]      = {}


# ════════════════════════════════════════════════════════════════════
# ACTIVE BATCH POINTER
# ════════════════════════════════════════════════════════════════════

def set_active_batch(batch_id: str) -> None:
    """Set the currently focused batch (for UI drilldown)."""
    _ensure_initialized()
    st.session_state[_KEY_ACTIVE_BATCH_ID] = batch_id


def clear_active_batch() -> None:
    st.session_state[_KEY_ACTIVE_BATCH_ID] = None


def get_active_batch_id() -> Optional[str]:
    return st.session_state.get(_KEY_ACTIVE_BATCH_ID)


def get_active_batch() -> Optional[StagingBatch]:
    batch_id = get_active_batch_id()
    return get_batch(batch_id) if batch_id else None


# ════════════════════════════════════════════════════════════════════
# BATCH ACCESSORS
# ════════════════════════════════════════════════════════════════════

def get_batch(batch_id: str) -> Optional[StagingBatch]:
    """Return a StagingBatch by ID, or None."""
    _ensure_initialized()
    return st.session_state[_KEY_STORE].get(batch_id)


def get_batches_for_workflow(workflow_id: str) -> list[StagingBatch]:
    """Return all staging batches linked to a workflow."""
    _ensure_initialized()
    return st.session_state[_KEY_STORE].get_by_workflow(workflow_id)


def get_batches_for_upload(upload_id: str) -> list[StagingBatch]:
    """Return all staging batches linked to an upload_id."""
    _ensure_initialized()
    return st.session_state[_KEY_STORE].get_by_upload(upload_id)


def get_batches_for_validation(validation_id: str) -> list[StagingBatch]:
    """Return all staging batches linked to a validation_id."""
    _ensure_initialized()
    return st.session_state[_KEY_STORE].get_by_validation(validation_id)


def get_latest_batch_for_workflow(workflow_id: str) -> Optional[StagingBatch]:
    """Return the most recently created batch for a workflow."""
    _ensure_initialized()
    return st.session_state[_KEY_STORE].get_latest_for_workflow(workflow_id)


def get_latest_batch_id_for_workflow(workflow_id: str) -> Optional[str]:
    """Return the batch_id of the most recent batch for a workflow."""
    _ensure_initialized()
    return st.session_state.get(_KEY_WORKFLOW_MAP, {}).get(workflow_id)


def get_all_batches() -> list[StagingBatch]:
    """Return all batches across all workflows."""
    _ensure_initialized()
    return st.session_state[_KEY_STORE].all_batches()


# ════════════════════════════════════════════════════════════════════
# STATUS QUERIES
# ════════════════════════════════════════════════════════════════════

def get_staging_status(workflow_id: str) -> str:
    """
    Return the staging status for a workflow's latest batch.

    Returns StagingStatus.PENDING if no batch exists.
    """
    batch = get_latest_batch_for_workflow(workflow_id)
    return batch.status if batch else StagingStatus.PENDING


def staging_is_preview_ready(workflow_id: str) -> bool:
    """Return True if the workflow's latest batch is READY_FOR_PREVIEW."""
    batch = get_latest_batch_for_workflow(workflow_id)
    return batch.is_preview_ready if batch else False


def get_staging_summary(workflow_id: str) -> Optional[dict]:
    """
    Return a lightweight summary dict for a workflow's latest staged batch.

    Suitable for dashboard widgets and status panels.
    """
    batch = get_latest_batch_for_workflow(workflow_id)
    return batch.to_summary_dict() if batch else None


def get_batch_count_for_workflow(workflow_id: str) -> int:
    """Return number of batches registered for a workflow."""
    return len(get_batches_for_workflow(workflow_id))


# ════════════════════════════════════════════════════════════════════
# WORKFLOW GATING HELPERS
# ════════════════════════════════════════════════════════════════════

def staging_step_may_advance(workflow_id: str) -> bool:
    """
    Return True if the workflow has at least one READY_FOR_PREVIEW batch.

    Used by WorkflowController validators to gate progression past the
    staging step into the preview step.
    """
    _ensure_initialized()
    ready = st.session_state[_KEY_STORE].get_preview_ready_for_workflow(workflow_id)
    return bool(ready)


def build_staging_validator(workflow_id: str):
    """
    Factory that returns a WorkflowController-compatible validator callable.

    The returned validator gates workflow advancement on staging readiness.

    Usage:
        engine.register_step_validator("review", build_staging_validator(wf_id))
    """
    from core.workflow.workflow_state import WorkflowState

    def _validator(state: WorkflowState) -> tuple[bool, str]:
        if staging_step_may_advance(workflow_id):
            return True, ""
        batch = get_latest_batch_for_workflow(workflow_id)
        if not batch:
            return False, (
                "No staged data found for this workflow. "
                "Complete the upload and validation steps first."
            )
        if batch.status == StagingStatus.FAILED:
            reason = batch.failure_reason or "Staging failed."
            return False, f"Staging failed: {reason}"
        if not batch.is_preview_ready:
            return False, (
                f"Staged data is not yet ready for preview "
                f"(current status: {batch.status}). "
                "Wait for staging to complete."
            )
        return False, "Staging is not ready for preview."

    return _validator


# ════════════════════════════════════════════════════════════════════
# UI DATA HELPERS
# ════════════════════════════════════════════════════════════════════

def get_staging_status_badge(workflow_id: str) -> tuple[str, str]:
    """
    Return (badge_css_class, status_text) for a workflow's staging status.

    Parallel to WorkflowEngine.get_ui_status_badge().
    """
    _STATUS_BADGE_MAP = {
        StagingStatus.PENDING:           "neutral",
        StagingStatus.STAGING:           "info",
        StagingStatus.STAGED:            "info",
        StagingStatus.READY_FOR_PREVIEW: "success",
        StagingStatus.FAILED:            "danger",
        StagingStatus.EXPIRED:           "neutral",
    }
    status = get_staging_status(workflow_id)
    badge  = _STATUS_BADGE_MAP.get(status, "neutral")
    label  = status.replace("_", " ").title()
    return badge, label


# ════════════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ════════════════════════════════════════════════════════════════════

def _ensure_initialized() -> None:
    if _KEY_STORE not in st.session_state:
        init_staging_session()