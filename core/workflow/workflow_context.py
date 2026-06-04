"""
core/workflow/workflow_context.py
──────────────────────────────────
Workflow session context — Streamlit persistence layer.

Manages active workflow state in Streamlit session_state.
Bridges between the pure workflow engine and the Streamlit runtime.

Components and pages interact with WorkflowContext, not with
session_state directly.

Session keys
────────────
workflow_active_id     : str | None  — ID of the currently active workflow
workflow_state_store   : dict        — serialisable WorkflowState snapshots
                                       keyed by workflow_id
workflow_active_stage  : str | None  — current step ID (convenience cache)
workflow_progress      : float       — 0.0–100.0 (convenience cache)
"""

from __future__ import annotations

import streamlit as st

from core.workflow.workflow_constants import WorkflowStatus
from core.workflow.workflow_state import WorkflowState, WorkflowStateEngine
from core.workflow.workflow_registry import get_step_ids, get_workflow_definition


# ════════════════════════════════════════════════════════════════════
# SESSION KEY CONSTANTS
# ════════════════════════════════════════════════════════════════════

_KEY_ACTIVE_ID    = "workflow_active_id"
_KEY_STATE_STORE  = "workflow_state_store"
_KEY_ACTIVE_STAGE = "workflow_active_stage"
_KEY_PROGRESS     = "workflow_progress"


# ════════════════════════════════════════════════════════════════════
# INITIALIZATION
# ════════════════════════════════════════════════════════════════════

def init_workflow_session() -> None:
    """
    Ensure all workflow session keys are present.
    Call once at app startup (alongside init_session()).
    """
    defaults = {
        _KEY_ACTIVE_ID:    None,
        _KEY_STATE_STORE:  {},
        _KEY_ACTIVE_STAGE: None,
        _KEY_PROGRESS:     0.0,
    }
    for key, default in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = default


# ════════════════════════════════════════════════════════════════════
# ACTIVE WORKFLOW  — start / stop
# ════════════════════════════════════════════════════════════════════

def start_workflow(workflow_id: str) -> WorkflowState:
    """
    Start or resume a workflow.

    If the workflow has an existing state in the store, resume it.
    Otherwise create a fresh WorkflowState.

    Returns the active WorkflowState.
    """
    _ensure_initialized()

    store: dict = st.session_state[_KEY_STATE_STORE]

    if workflow_id in store:
        # Resume existing state (may already be in progress)
        state = _deserialize_state(store[workflow_id])
    else:
        # Create fresh state
        step_ids = get_step_ids(workflow_id)
        state = WorkflowStateEngine.create(workflow_id, step_ids)
        store[workflow_id] = state.to_dict()

    st.session_state[_KEY_ACTIVE_ID]    = workflow_id
    st.session_state[_KEY_ACTIVE_STAGE] = state.current_step_id
    st.session_state[_KEY_PROGRESS]     = state.progress_percent
    return state


def stop_workflow() -> None:
    """Deactivate the current workflow (preserves state in store)."""
    _ensure_initialized()
    st.session_state[_KEY_ACTIVE_ID]    = None
    st.session_state[_KEY_ACTIVE_STAGE] = None
    st.session_state[_KEY_PROGRESS]     = 0.0


def clear_workflow(workflow_id: str | None = None) -> None:
    """
    Remove workflow state from the store.
    If workflow_id is None, clears the currently active workflow.
    """
    _ensure_initialized()
    target = workflow_id or st.session_state.get(_KEY_ACTIVE_ID)
    if target and target in st.session_state[_KEY_STATE_STORE]:
        del st.session_state[_KEY_STATE_STORE][target]
    if st.session_state.get(_KEY_ACTIVE_ID) == target:
        stop_workflow()


# ════════════════════════════════════════════════════════════════════
# STATE PERSISTENCE  — read / write
# ════════════════════════════════════════════════════════════════════

def save_workflow_state(state: WorkflowState) -> None:
    """Persist a WorkflowState back to session_state store."""
    _ensure_initialized()
    store = st.session_state[_KEY_STATE_STORE]
    store[state.workflow_id] = state.to_dict()
    # Update convenience caches if this is the active workflow
    if st.session_state.get(_KEY_ACTIVE_ID) == state.workflow_id:
        st.session_state[_KEY_ACTIVE_STAGE] = state.current_step_id
        st.session_state[_KEY_PROGRESS]     = state.progress_percent


def load_workflow_state(workflow_id: str) -> WorkflowState | None:
    """Return deserialized WorkflowState from store, or None if absent."""
    _ensure_initialized()
    store = st.session_state.get(_KEY_STATE_STORE, {})
    raw = store.get(workflow_id)
    return _deserialize_state(raw) if raw else None


# ════════════════════════════════════════════════════════════════════
# CONVENIENCE ACCESSORS
# ════════════════════════════════════════════════════════════════════

def get_active_workflow_id() -> str | None:
    return st.session_state.get(_KEY_ACTIVE_ID)


def get_active_stage() -> str | None:
    return st.session_state.get(_KEY_ACTIVE_STAGE)


def get_workflow_progress() -> float:
    return st.session_state.get(_KEY_PROGRESS, 0.0)


def get_all_workflow_states() -> dict[str, dict]:
    """Return raw dict of all stored workflow state snapshots."""
    _ensure_initialized()
    return dict(st.session_state.get(_KEY_STATE_STORE, {}))


def get_workflow_status(workflow_id: str) -> str:
    """Return status string for a workflow, or NOT_STARTED if unknown."""
    state = load_workflow_state(workflow_id)
    return state.status if state else WorkflowStatus.NOT_STARTED


# ════════════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ════════════════════════════════════════════════════════════════════

def _ensure_initialized() -> None:
    if _KEY_STATE_STORE not in st.session_state:
        init_workflow_session()


def _deserialize_state(raw: dict) -> WorkflowState:
    """
    Reconstruct a WorkflowState from a serialised dict snapshot.

    We rebuild StepState objects from the dict representation.
    Timestamps are stored as ISO strings; we keep them as strings
    here (lightweight) since we only need them for display.
    """
    from core.workflow.workflow_state import StepState
    from datetime import datetime, timezone

    step_states: dict[str, "StepState"] = {}
    for sid, ss_dict in raw.get("step_states", {}).items():
        ss = StepState(step_id=sid, status=ss_dict["status"])
        # Rehydrate timestamps if present
        if ss_dict.get("entered_at"):
            try:
                ss.entered_at = datetime.fromisoformat(ss_dict["entered_at"])
            except Exception:
                pass
        if ss_dict.get("completed_at"):
            try:
                ss.completed_at = datetime.fromisoformat(ss_dict["completed_at"])
            except Exception:
                pass
        ss.metadata = ss_dict.get("metadata", {})
        step_states[sid] = ss

    state = WorkflowState(
        workflow_id=raw["workflow_id"],
        current_step_id=raw["current_step_id"],
        step_states=step_states,
        status=raw.get("status", WorkflowStatus.NOT_STARTED),
        metadata=raw.get("metadata", {}),
    )

    if raw.get("started_at"):
        try:
            state.started_at = datetime.fromisoformat(raw["started_at"])
        except Exception:
            pass
    if raw.get("completed_at"):
        try:
            state.completed_at = datetime.fromisoformat(raw["completed_at"])
        except Exception:
            pass

    return state
