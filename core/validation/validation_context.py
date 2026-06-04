"""
core/validation/validation_context.py
───────────────────────────────────────
Validation runtime context — Streamlit persistence layer.

Manages active validation state in Streamlit session_state.
Bridges between the pure validation engine and the Streamlit runtime.

Components and pages interact with ValidationContext, not with
session_state directly.

Session keys
────────────
validation_active_id       : str | None  — ID of the current validation run
validation_result_store    : dict        — serialised ValidationResult snapshots
                                           keyed by validation_id
validation_active_stage    : str | None  — current pipeline stage (convenience)
validation_progress        : float       — 0.0–100.0 (convenience cache)
validation_upload_map      : dict        — upload_id → validation_id index
validation_workflow_map    : dict        — workflow_id → latest validation_id
"""

from __future__ import annotations

from typing import Optional

import streamlit as st

from core.validation.validation_constants import ValidationStatus, PipelineStage
from core.validation.validation_result import ValidationResult, ValidationSummary


# ════════════════════════════════════════════════════════════════════
# SESSION KEY CONSTANTS
# ════════════════════════════════════════════════════════════════════

_KEY_ACTIVE_ID      = "validation_active_id"
_KEY_RESULT_STORE   = "validation_result_store"
_KEY_ACTIVE_STAGE   = "validation_active_stage"
_KEY_PROGRESS       = "validation_progress"
_KEY_UPLOAD_MAP     = "validation_upload_map"
_KEY_WORKFLOW_MAP   = "validation_workflow_map"


# ════════════════════════════════════════════════════════════════════
# INITIALIZATION
# ════════════════════════════════════════════════════════════════════

def init_validation_session() -> None:
    """
    Ensure all validation session keys are present.
    Call once at app startup alongside init_workflow_session().
    """
    defaults = {
        _KEY_ACTIVE_ID:    None,
        _KEY_RESULT_STORE: {},
        _KEY_ACTIVE_STAGE: None,
        _KEY_PROGRESS:     0.0,
        _KEY_UPLOAD_MAP:   {},
        _KEY_WORKFLOW_MAP: {},
    }
    for key, default in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = default


# ════════════════════════════════════════════════════════════════════
# VALIDATION SESSION LIFECYCLE
# ════════════════════════════════════════════════════════════════════

def start_validation_session(
    validation_id: str,
    upload_id: Optional[str] = None,
    workflow_id: Optional[str] = None,
) -> None:
    """
    Register a new validation run as active.

    Called by ValidationEngine at the start of a pipeline run.
    Optionally links the run to an upload_id and/or workflow_id.
    """
    _ensure_initialized()
    st.session_state[_KEY_ACTIVE_ID]    = validation_id
    st.session_state[_KEY_ACTIVE_STAGE] = PipelineStage.ordered()[0]
    st.session_state[_KEY_PROGRESS]     = 0.0

    if upload_id:
        st.session_state[_KEY_UPLOAD_MAP][upload_id] = validation_id

    if workflow_id:
        st.session_state[_KEY_WORKFLOW_MAP][workflow_id] = validation_id


def end_validation_session() -> None:
    """Deactivate the current validation run (preserves results in store)."""
    _ensure_initialized()
    st.session_state[_KEY_ACTIVE_ID]    = None
    st.session_state[_KEY_ACTIVE_STAGE] = None
    st.session_state[_KEY_PROGRESS]     = 0.0


def clear_validation_result(validation_id: str | None = None) -> None:
    """
    Remove a validation result from the store.
    If validation_id is None, clears the currently active run.
    """
    _ensure_initialized()
    target = validation_id or st.session_state.get(_KEY_ACTIVE_ID)
    if target:
        store = st.session_state[_KEY_RESULT_STORE]
        store.pop(target, None)
        # Clean up index maps
        _remove_from_maps(target)
    if st.session_state.get(_KEY_ACTIVE_ID) == target:
        end_validation_session()


# ════════════════════════════════════════════════════════════════════
# RESULT PERSISTENCE  — read / write
# ════════════════════════════════════════════════════════════════════

def save_validation_result(result: ValidationResult) -> None:
    """Persist a ValidationResult snapshot to session_state store."""
    _ensure_initialized()
    store = st.session_state[_KEY_RESULT_STORE]
    store[result.validation_id] = result.to_dict()

    # Update convenience caches if this is the active run
    if st.session_state.get(_KEY_ACTIVE_ID) == result.validation_id:
        # Derive progress from stages completed vs total pipeline stages
        total_stages  = len(PipelineStage.ordered())
        done_stages   = len(result.stage_results)
        progress      = round((done_stages / total_stages) * 100, 1) if total_stages else 0.0
        st.session_state[_KEY_PROGRESS] = progress

        # Track the most recently executed stage
        if result.stage_results:
            st.session_state[_KEY_ACTIVE_STAGE] = result.stage_results[-1].stage_id


def load_validation_result_dict(validation_id: str) -> Optional[dict]:
    """Return the raw stored dict for a validation run, or None."""
    _ensure_initialized()
    return st.session_state.get(_KEY_RESULT_STORE, {}).get(validation_id)


# ════════════════════════════════════════════════════════════════════
# CONVENIENCE ACCESSORS
# ════════════════════════════════════════════════════════════════════

def get_active_validation_id() -> Optional[str]:
    return st.session_state.get(_KEY_ACTIVE_ID)


def get_active_validation_stage() -> Optional[str]:
    return st.session_state.get(_KEY_ACTIVE_STAGE)


def get_validation_progress() -> float:
    return st.session_state.get(_KEY_PROGRESS, 0.0)


def get_validation_id_for_upload(upload_id: str) -> Optional[str]:
    """Return the validation_id associated with an upload_id, or None."""
    _ensure_initialized()
    return st.session_state.get(_KEY_UPLOAD_MAP, {}).get(upload_id)


def get_latest_validation_id_for_workflow(workflow_id: str) -> Optional[str]:
    """Return the most recent validation_id associated with a workflow, or None."""
    _ensure_initialized()
    return st.session_state.get(_KEY_WORKFLOW_MAP, {}).get(workflow_id)


def get_all_validation_ids() -> list[str]:
    """Return all stored validation run IDs."""
    _ensure_initialized()
    return list(st.session_state.get(_KEY_RESULT_STORE, {}).keys())


def get_validation_status(validation_id: str) -> str:
    """
    Return the status string for a stored validation run.
    Returns FAILED if not found (conservative default for workflow gating).
    """
    raw = load_validation_result_dict(validation_id)
    return raw.get("status", ValidationStatus.FAILED) if raw else ValidationStatus.FAILED


def validation_passed(validation_id: str) -> bool:
    """Return True if the stored validation run has a passing status."""
    return ValidationStatus.is_passing(get_validation_status(validation_id))


def get_validation_summary_dict(validation_id: str) -> Optional[dict]:
    """
    Return a lightweight summary dict for a stored validation run.
    Suitable for dashboard widgets and status panels.
    """
    raw = load_validation_result_dict(validation_id)
    if not raw:
        return None
    return {
        "validation_id":   raw.get("validation_id"),
        "status":          raw.get("status"),
        "total_errors":    raw.get("total_errors", 0),
        "total_warnings":  raw.get("total_warnings", 0),
        "stages_passed":   raw.get("stages_passed", 0),
        "stages_failed":   raw.get("stages_failed", 0),
        "total_rows":      raw.get("total_rows", 0),
        "total_columns":   raw.get("total_columns", 0),
        "duration_ms":     raw.get("duration_ms", 0.0),
        "workflow_may_proceed": ValidationStatus.is_passing(raw.get("status", "")),
    }


# ════════════════════════════════════════════════════════════════════
# WORKFLOW GATING HELPERS
# ════════════════════════════════════════════════════════════════════

def workflow_step_may_advance(workflow_id: str) -> bool:
    """
    Return True if the workflow's latest validation run passed.

    Used by WorkflowController validators to gate step advancement.
    Returns False if no validation has been run for this workflow.
    """
    vid = get_latest_validation_id_for_workflow(workflow_id)
    if not vid:
        return False
    return validation_passed(vid)


def build_workflow_validator(workflow_id: str):
    """
    Factory that returns a WorkflowController-compatible validator callable.

    The returned validator checks whether the workflow's latest validation
    passed before allowing the engine to advance to the next step.

    Usage:
        engine.register_step_validator("validate", build_workflow_validator(wf_id))
    """
    from core.workflow.workflow_state import WorkflowState

    def _validator(state: WorkflowState) -> tuple[bool, str]:
        if workflow_step_may_advance(workflow_id):
            return True, ""
        vid = get_latest_validation_id_for_workflow(workflow_id)
        if not vid:
            return False, "No validation has been run for this workflow step yet."
        summary = get_validation_summary_dict(vid)
        if summary:
            errors = summary.get("total_errors", 0)
            return False, (
                f"Validation failed with {errors} error(s). "
                "Resolve all errors before proceeding."
            )
        return False, "Validation did not pass. Please re-upload and validate."

    return _validator


# ════════════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ════════════════════════════════════════════════════════════════════

def _ensure_initialized() -> None:
    if _KEY_RESULT_STORE not in st.session_state:
        init_validation_session()


def _remove_from_maps(validation_id: str) -> None:
    """Remove a validation_id from both index maps."""
    upload_map   = st.session_state.get(_KEY_UPLOAD_MAP, {})
    workflow_map = st.session_state.get(_KEY_WORKFLOW_MAP, {})

    for k, v in list(upload_map.items()):
        if v == validation_id:
            del upload_map[k]

    for k, v in list(workflow_map.items()):
        if v == validation_id:
            del workflow_map[k]