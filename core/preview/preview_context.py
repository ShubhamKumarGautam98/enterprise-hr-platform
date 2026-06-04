"""
core/preview/preview_context.py
─────────────────────────────────
Preview runtime context — Streamlit persistence layer.

Manages active preview session state in Streamlit session_state.
Bridges between the pure PreviewEngine layer and the Streamlit runtime.

All UI code and page renderers interact with PreviewContext —
never with session_state directly.

Session keys
────────────
preview_active_id         : str | None   — ID of the current preview session
preview_session_store     : dict         — preview session snapshots keyed by preview_id
preview_workflow_map      : dict         — workflow_id → latest preview_id
preview_batch_map         : dict         — batch_id → preview_id
preview_validation_map    : dict         — validation_id → preview_id
preview_upload_map        : dict         — upload_id → preview_id
preview_readiness_map     : dict         — preview_id → bool (is_ready)

Integration points
──────────────────
- StagingContext    : reads batch data for staged records
- WorkflowContext   : reads workflow state for progression gating
- ValidationContext : reads validation results for summary panels
"""

from __future__ import annotations

from typing import Optional

import streamlit as st

from core.preview.preview_summary import (
    build_batch_summary,
    build_validation_summary,
    build_workflow_summary,
    build_upload_summary,
)


# ════════════════════════════════════════════════════════════════════
# SESSION KEY CONSTANTS
# ════════════════════════════════════════════════════════════════════

_KEY_ACTIVE_ID        = "preview_active_id"
_KEY_SESSION_STORE    = "preview_session_store"
_KEY_WORKFLOW_MAP     = "preview_workflow_map"
_KEY_BATCH_MAP        = "preview_batch_map"
_KEY_VALIDATION_MAP   = "preview_validation_map"
_KEY_UPLOAD_MAP       = "preview_upload_map"
_KEY_READINESS_MAP    = "preview_readiness_map"


# ════════════════════════════════════════════════════════════════════
# INITIALIZATION
# ════════════════════════════════════════════════════════════════════

def init_preview_session() -> None:
    """
    Ensure all preview session keys are present.

    Call once at app startup alongside init_workflow_session(),
    init_validation_session(), and init_staging_session().
    """
    defaults: dict = {
        _KEY_ACTIVE_ID:      None,
        _KEY_SESSION_STORE:  {},
        _KEY_WORKFLOW_MAP:   {},
        _KEY_BATCH_MAP:      {},
        _KEY_VALIDATION_MAP: {},
        _KEY_UPLOAD_MAP:     {},
        _KEY_READINESS_MAP:  {},
    }
    for key, default in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = default


# ════════════════════════════════════════════════════════════════════
# PREVIEW SESSION LIFECYCLE
# ════════════════════════════════════════════════════════════════════

def start_preview_session(
    preview_id:    str,
    *,
    workflow_id:   Optional[str] = None,
    batch_id:      Optional[str] = None,
    validation_id: Optional[str] = None,
    upload_id:     Optional[str] = None,
) -> None:
    """
    Register a new preview session as active.

    Called by PreviewEngine when building a preview dataset.
    Links the session to upstream pipeline IDs.
    """
    _ensure_initialized()
    st.session_state[_KEY_ACTIVE_ID] = preview_id

    if workflow_id:
        st.session_state[_KEY_WORKFLOW_MAP][workflow_id] = preview_id
    if batch_id:
        st.session_state[_KEY_BATCH_MAP][batch_id] = preview_id
    if validation_id:
        st.session_state[_KEY_VALIDATION_MAP][validation_id] = preview_id
    if upload_id:
        st.session_state[_KEY_UPLOAD_MAP][upload_id] = preview_id


def end_preview_session() -> None:
    """Deactivate the current preview session (preserves stored data)."""
    _ensure_initialized()
    st.session_state[_KEY_ACTIVE_ID] = None


def clear_preview_session(preview_id: Optional[str] = None) -> None:
    """
    Remove a preview session from the store and clean up index maps.

    If preview_id is None, clears the currently active session.
    """
    _ensure_initialized()
    target = preview_id or st.session_state.get(_KEY_ACTIVE_ID)
    if not target:
        return

    store = st.session_state[_KEY_SESSION_STORE]
    store.pop(target, None)
    st.session_state[_KEY_READINESS_MAP].pop(target, None)
    _remove_from_maps(target)

    if st.session_state.get(_KEY_ACTIVE_ID) == target:
        end_preview_session()


def clear_all_preview_sessions() -> None:
    """Wipe all preview state from the session."""
    _ensure_initialized()
    st.session_state[_KEY_ACTIVE_ID]      = None
    st.session_state[_KEY_SESSION_STORE]  = {}
    st.session_state[_KEY_WORKFLOW_MAP]   = {}
    st.session_state[_KEY_BATCH_MAP]      = {}
    st.session_state[_KEY_VALIDATION_MAP] = {}
    st.session_state[_KEY_UPLOAD_MAP]     = {}
    st.session_state[_KEY_READINESS_MAP]  = {}


# ════════════════════════════════════════════════════════════════════
# SESSION DATA PERSISTENCE  — read / write
# ════════════════════════════════════════════════════════════════════

def save_preview_session(preview_id: str, session_data: dict) -> None:
    """
    Persist a preview session snapshot to session_state.

    session_data is a dict produced by PreviewEngine.build_preview().
    It is stored as-is (plain dict — no object coupling).
    """
    _ensure_initialized()
    store = st.session_state[_KEY_SESSION_STORE]
    store[preview_id] = session_data

    # Update readiness flag
    is_ready = session_data.get("is_ready", False)
    st.session_state[_KEY_READINESS_MAP][preview_id] = is_ready


def load_preview_session(preview_id: str) -> Optional[dict]:
    """Return a stored preview session dict, or None."""
    _ensure_initialized()
    return st.session_state.get(_KEY_SESSION_STORE, {}).get(preview_id)


def load_active_preview_session() -> Optional[dict]:
    """Return the currently active preview session dict, or None."""
    pid = get_active_preview_id()
    return load_preview_session(pid) if pid else None


# ════════════════════════════════════════════════════════════════════
# CONVENIENCE ACCESSORS
# ════════════════════════════════════════════════════════════════════

def get_active_preview_id() -> Optional[str]:
    return st.session_state.get(_KEY_ACTIVE_ID)


def get_preview_id_for_workflow(workflow_id: str) -> Optional[str]:
    """Return the latest preview_id for a workflow, or None."""
    _ensure_initialized()
    return st.session_state.get(_KEY_WORKFLOW_MAP, {}).get(workflow_id)


def get_preview_id_for_batch(batch_id: str) -> Optional[str]:
    """Return the preview_id for a staging batch, or None."""
    _ensure_initialized()
    return st.session_state.get(_KEY_BATCH_MAP, {}).get(batch_id)


def get_preview_id_for_validation(validation_id: str) -> Optional[str]:
    """Return the preview_id linked to a validation run, or None."""
    _ensure_initialized()
    return st.session_state.get(_KEY_VALIDATION_MAP, {}).get(validation_id)


def get_preview_id_for_upload(upload_id: str) -> Optional[str]:
    """Return the preview_id linked to an upload, or None."""
    _ensure_initialized()
    return st.session_state.get(_KEY_UPLOAD_MAP, {}).get(upload_id)


def get_all_preview_ids() -> list[str]:
    """Return all stored preview session IDs."""
    _ensure_initialized()
    return list(st.session_state.get(_KEY_SESSION_STORE, {}).keys())


def preview_is_ready(preview_id: str) -> bool:
    """Return True if the stored preview session is marked as ready."""
    _ensure_initialized()
    return st.session_state.get(_KEY_READINESS_MAP, {}).get(preview_id, False)


def preview_is_ready_for_workflow(workflow_id: str) -> bool:
    """Return True if the workflow's latest preview is ready."""
    pid = get_preview_id_for_workflow(workflow_id)
    return preview_is_ready(pid) if pid else False


# ════════════════════════════════════════════════════════════════════
# INTEGRATION HELPERS — pull data from upstream contexts
# ════════════════════════════════════════════════════════════════════

def get_batch_data_for_preview(batch_id: str) -> Optional[dict]:
    """
    Fetch a StagingBatch summary dict for preview consumption,
    sourced from StagingContext (session layer).

    Returns None if the batch is not found or not preview-ready.
    """
    try:
        from core.staging.staging_context import get_batch
        batch = get_batch(batch_id)
        if batch is None:
            return None
        return batch.to_dict(include_records=True)
    except Exception:
        return None


def get_validation_data_for_preview(validation_id: str) -> Optional[dict]:
    """
    Fetch a validation result dict for preview consumption,
    sourced from ValidationContext (session layer).

    Returns None if the validation run is not found.
    """
    try:
        from core.validation.validation_context import load_validation_result_dict
        return load_validation_result_dict(validation_id)
    except Exception:
        return None


def get_workflow_state_for_preview(workflow_id: str) -> Optional[dict]:
    """
    Fetch a workflow state dict for preview consumption,
    sourced from WorkflowContext (session layer).

    Returns None if no state exists.
    """
    try:
        from core.workflow.workflow_context import load_workflow_state
        state = load_workflow_state(workflow_id)
        return state.to_dict() if state else None
    except Exception:
        return None


# ════════════════════════════════════════════════════════════════════
# WORKFLOW GATING HELPERS
# ════════════════════════════════════════════════════════════════════

def preview_step_may_advance(workflow_id: str) -> bool:
    """
    Return True if the workflow has a ready preview session.

    Used by WorkflowController validators to gate progression
    past the preview/review step.
    """
    return preview_is_ready_for_workflow(workflow_id)


def build_preview_validator(workflow_id: str):
    """
    Factory that returns a WorkflowController-compatible validator callable.

    Gates workflow advancement on preview readiness.

    Usage:
        engine.register_step_validator("review", build_preview_validator(wf_id))
    """
    from core.workflow.workflow_state import WorkflowState

    def _validator(state: WorkflowState) -> tuple[bool, str]:
        if preview_step_may_advance(workflow_id):
            return True, ""
        pid = get_preview_id_for_workflow(workflow_id)
        if not pid:
            return False, (
                "No preview has been generated for this workflow. "
                "Complete staging before advancing to review."
            )
        if not preview_is_ready(pid):
            return False, (
                "Preview is not yet ready. "
                "Ensure staging completed successfully before proceeding."
            )
        return False, "Preview readiness check failed."

    return _validator


# ════════════════════════════════════════════════════════════════════
# UI DATA HELPERS
# ════════════════════════════════════════════════════════════════════

def get_preview_status_badge(workflow_id: str) -> tuple[str, str]:
    """
    Return (badge_css_class, status_text) for a workflow's preview status.

    Parallel to get_staging_status_badge() in staging_context.
    """
    is_ready = preview_is_ready_for_workflow(workflow_id)
    pid      = get_preview_id_for_workflow(workflow_id)

    if is_ready:
        return "success", "Preview Ready"
    if pid:
        return "info", "Building Preview"
    return "neutral", "Not Started"


def get_preview_metadata(workflow_id: str) -> dict:
    """
    Return lightweight preview metadata for a workflow's current session.

    Suitable for dashboard status panels.
    """
    pid = get_preview_id_for_workflow(workflow_id)
    if not pid:
        return {"preview_id": None, "is_ready": False, "record_count": 0}

    session = load_preview_session(pid)
    if not session:
        return {"preview_id": pid, "is_ready": False, "record_count": 0}

    return {
        "preview_id":    pid,
        "is_ready":      session.get("is_ready", False),
        "record_count":  session.get("record_count", 0),
        "dataset_type":  session.get("dataset_type_id", ""),
        "workflow_id":   session.get("workflow_id", ""),
        "payroll_cycle": session.get("payroll_cycle", ""),
        "preview_rows":  len(session.get("preview_rows", [])),
    }


# ════════════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ════════════════════════════════════════════════════════════════════

def _ensure_initialized() -> None:
    if _KEY_SESSION_STORE not in st.session_state:
        init_preview_session()


def _remove_from_maps(preview_id: str) -> None:
    """Remove a preview_id from all index maps."""
    for key in (
        _KEY_WORKFLOW_MAP,
        _KEY_BATCH_MAP,
        _KEY_VALIDATION_MAP,
        _KEY_UPLOAD_MAP,
    ):
        mapping = st.session_state.get(key, {})
        for k, v in list(mapping.items()):
            if v == preview_id:
                del mapping[k]
