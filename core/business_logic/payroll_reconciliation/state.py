"""
core/business/payroll_reconciliation/state.py
──────────────────────────────────────────────
Platform-compliant state management for the Payroll Reconciliation module.

All state is stored in st.session_state under a single namespaced key
(NAMESPACE) to prevent collisions with other modules.

No module-level globals are used.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import streamlit as st

NAMESPACE: str = "payroll_reconciliation"


# ════════════════════════════════════════════════════════════════════
# STATE SCHEMA
# ════════════════════════════════════════════════════════════════════

@dataclass
class PayrollReconciliationState:
    """Complete runtime state for one reconciliation session."""

    # ── Upload ───────────────────────────────────────────────────────
    prior_file:          Any | None = None   # st.UploadedFile
    current_file:        Any | None = None   # st.UploadedFile
    prior_filename:      str        = ""
    current_filename:    str        = ""

    # ── Country / config ─────────────────────────────────────────────
    country_code:        str        = "SG"

    # ── Validation ───────────────────────────────────────────────────
    validation_result:   dict | None = None  # from validation_engine.py
    validation_passed:   bool         = False

    # ── Reconciliation ───────────────────────────────────────────────
    reconciliation_result: dict | None = None  # from reconciliation_engine.py

    # ── Analytics ────────────────────────────────────────────────────
    analytics_result:    dict | None = None   # from analytics.py

    # ── Export ───────────────────────────────────────────────────────
    export_bytes:        bytes | None = None
    export_filename:     str          = ""

    # ── Audit / governance ───────────────────────────────────────────
    audit_events:        list[dict]   = field(default_factory=list)
    governance_findings: list[dict]   = field(default_factory=list)

    # ── Workflow ─────────────────────────────────────────────────────
    workflow_state:      str          = "IDLE"
    # IDLE → UPLOADED → VALIDATED → RECONCILED → REVIEWED → EXPORTED


# ════════════════════════════════════════════════════════════════════
# ACCESSOR HELPERS
# ════════════════════════════════════════════════════════════════════

def _ensure() -> None:
    """Initialise the namespaced state bucket if it doesn't exist yet."""
    if NAMESPACE not in st.session_state:
        st.session_state[NAMESPACE] = PayrollReconciliationState()


def get_state() -> PayrollReconciliationState:
    _ensure()
    return st.session_state[NAMESPACE]


def update_state(**kwargs: Any) -> None:
    """
    Patch one or more fields on the state object.

    Example
    -------
    update_state(workflow_state="VALIDATED", validation_passed=True)
    """
    s = get_state()
    for key, value in kwargs.items():
        if hasattr(s, key):
            setattr(s, key, value)
        else:
            raise AttributeError(f"PayrollReconciliationState has no field '{key}'")


def reset_state() -> None:
    """Full state reset — called on new file upload."""
    st.session_state[NAMESPACE] = PayrollReconciliationState()


def append_audit_event(event: str, detail: str, severity: str = "INFO") -> None:
    """
    Append an immutable audit event to the session log.

    Parameters
    ----------
    event    : Short event label (e.g. "UPLOAD", "VALIDATION_PASSED").
    detail   : Human-readable description.
    severity : INFO | WARNING | ERROR | CRITICAL
    """
    import datetime

    s = get_state()
    s.audit_events.append(
        {
            "timestamp": datetime.datetime.now().strftime("%H:%M:%S"),
            "event":     event,
            "detail":    detail,
            "severity":  severity.upper(),
        }
    )


def append_governance_finding(
    check: str,
    message: str,
    severity: str = "INFO",
    source: str = "",
) -> None:
    """
    Append a governance finding to the session log.

    Parameters
    ----------
    check    : Engine/validator that raised the finding.
    message  : Description of the finding.
    severity : INFO | WARNING | ERROR | CRITICAL
    source   : Optional source reference (e.g. employee ID, column name).
    """
    s = get_state()
    s.governance_findings.append(
        {
            "check":    check,
            "message":  message,
            "severity": severity.upper(),
            "source":   source,
        }
    )
