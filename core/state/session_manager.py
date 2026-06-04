"""
core/state/session_manager.py
──────────────────────────────
Centralized Streamlit session state manager.

ALL session keys are defined and initialized here.
Components NEVER touch st.session_state directly —
they call these helpers instead.

Keys
────
active_page             : str   — currently rendered page label
active_country          : str   — country context (Singapore / Indonesia / …)
active_module           : str   — sub-module within a country
active_workflow         : str   — active workflow ID (engine-managed)
expanded_groups         : set   — set of scoped group IDs currently expanded
                                  Format: "{section_slug}__{group_slug}" e.g.
                                  "singapore__payroll"
                                  Scoped to prevent cross-country collisions.
selected_period         : str   — payroll cycle period string
nav_history             : list  — breadcrumb stack

Workflow engine keys (managed by core/workflow/workflow_context.py)
────────────────────────────────────────────────────────────────────
workflow_active_id      : str | None
workflow_state_store    : dict
workflow_active_stage   : str | None
workflow_progress       : float
"""

from __future__ import annotations

import streamlit as st

# ════════════════════════════════════════════════════════════════════
# DEFAULTS
# ════════════════════════════════════════════════════════════════════

_DEFAULTS: dict = {
    # Navigation
    "active_page":     "Overview",
    "active_country":  None,
    "active_module":   None,
    "active_workflow": None,
    "expanded_groups": set(),
    "selected_period": "May 2026",
    "nav_history":     ["Overview"],
    # Workflow engine (owned by workflow_context.py; listed here for
    # documentation and reset support only)
    "workflow_active_id":    None,
    "workflow_state_store":  {},
    "workflow_active_stage": None,
    "workflow_progress":     0.0,
}


# ════════════════════════════════════════════════════════════════════
# INITIALIZATION
# ════════════════════════════════════════════════════════════════════

def init_session() -> None:
    """
    Called once at app startup (app.py).
    Writes default values for any key not yet present in session_state.
    Idempotent — safe to call on every rerun.
    """
    for key, default in _DEFAULTS.items():
        if key not in st.session_state:
            if isinstance(default, set):
                st.session_state[key] = set(default)
            elif isinstance(default, list):
                st.session_state[key] = list(default)
            elif isinstance(default, dict):
                st.session_state[key] = dict(default)
            else:
                st.session_state[key] = default


# ════════════════════════════════════════════════════════════════════
# ACTIVE PAGE
# ════════════════════════════════════════════════════════════════════

def get_active_page() -> str:
    return st.session_state.get("active_page", _DEFAULTS["active_page"])


def set_active_page(label: str) -> None:
    st.session_state["active_page"] = label
    _append_history(label)
    # Do NOT clear active_workflow here — the engine manages its own lifecycle.
    # Navigation between pages preserves in-flight workflow state.


# ════════════════════════════════════════════════════════════════════
# ACTIVE COUNTRY / MODULE / WORKFLOW
# ════════════════════════════════════════════════════════════════════

def get_active_country() -> str | None:
    return st.session_state.get("active_country")


def set_active_country(country: str | None) -> None:
    st.session_state["active_country"] = country


def get_active_module() -> str | None:
    return st.session_state.get("active_module")


def set_active_module(module: str | None) -> None:
    st.session_state["active_module"] = module


def get_active_workflow() -> str | None:
    """Return the active workflow ID (from the workflow engine session layer)."""
    return st.session_state.get("workflow_active_id")


def set_active_workflow(workflow: str | None) -> None:
    """
    Set the active workflow ID.
    NOTE: Prefer using WorkflowEngine.for_workflow() which also
    initialises full workflow state. This setter is kept for
    app_state.py compatibility.
    """
    st.session_state["workflow_active_id"] = workflow


# ════════════════════════════════════════════════════════════════════
# ACCORDION GROUP STATE
# ════════════════════════════════════════════════════════════════════

def _get_expanded() -> set:
    return st.session_state.get("expanded_groups", set())


def is_group_expanded(scoped_id: str) -> bool:
    return scoped_id in _get_expanded()


def toggle_group(scoped_id: str) -> None:
    groups: set = _get_expanded()
    if scoped_id in groups:
        groups.discard(scoped_id)
    else:
        groups.add(scoped_id)
    st.session_state["expanded_groups"] = groups


def expand_group(scoped_id: str) -> None:
    groups: set = _get_expanded()
    groups.add(scoped_id)
    st.session_state["expanded_groups"] = groups


def collapse_group(scoped_id: str) -> None:
    groups: set = _get_expanded()
    groups.discard(scoped_id)
    st.session_state["expanded_groups"] = groups


def expand_ancestry(scoped_ids: list[str]) -> None:
    groups: set = _get_expanded()
    groups.update(scoped_ids)
    st.session_state["expanded_groups"] = groups


# Legacy aliases kept for backward compatibility with app_state.py
def get_expanded_menus() -> set:
    return _get_expanded()

def is_menu_expanded(scoped_id: str) -> bool:
    return is_group_expanded(scoped_id)

def toggle_menu(scoped_id: str) -> None:
    toggle_group(scoped_id)

def expand_menu(scoped_id: str) -> None:
    expand_group(scoped_id)


# ════════════════════════════════════════════════════════════════════
# PAYROLL PERIOD / CYCLE
# ════════════════════════════════════════════════════════════════════

def get_payroll_cycle() -> str:
    return st.session_state.get("selected_period", _DEFAULTS["selected_period"])


def set_payroll_cycle(period: str) -> None:
    st.session_state["selected_period"] = period


# ════════════════════════════════════════════════════════════════════
# NAVIGATION HISTORY  (breadcrumbs)
# ════════════════════════════════════════════════════════════════════

def get_nav_history() -> list[str]:
    return st.session_state.get("nav_history", [])


def _append_history(label: str) -> None:
    history: list = st.session_state.get("nav_history", [])
    if not history or history[-1] != label:
        history.append(label)
    st.session_state["nav_history"] = history[-20:]


def go_back() -> str | None:
    history: list = st.session_state.get("nav_history", [])
    if len(history) > 1:
        history.pop()
        previous = history[-1]
        st.session_state["nav_history"] = history
        st.session_state["active_page"] = previous
        return previous
    return None


# ════════════════════════════════════════════════════════════════════
# QUERY PARAM RECONCILIATION
# ════════════════════════════════════════════════════════════════════

def reconcile_nav_params() -> None:
    """
    Read pending navigation / accordion actions from query params
    and apply them to session state.

    nav_page may be supplied as either:
      - a route slug  (e.g. "payroll_headcount_runtime")  ← from deep links / URL
      - a page label  (e.g. "Payroll Headcount Runtime")  ← from internal redirects

    Both are normalised to a canonical label before being stored so that
    active_page is ALWAYS a label string, keeping it consistent with the
    values written by sidebar button clicks (set_active_page(label)).

    Storing a slug in active_page instead of a label causes two failures:
      1. The sidebar never highlights the item as active (label != slug).
      2. get_route_for_label() misses the explicit ROUTE_MAP entry and has
         to fall back to _slugify(), which happens to produce the same string
         only because the slug IS already lowercase-underscored — masking the
         bug for most pages but breaking active-state highlighting universally.
    """
    params = st.query_params

    nav_page = params.get("nav_page")
    if nav_page:
        # ── Resolve slug → label (no-op if nav_page is already a label) ──────
        label = _resolve_nav_page_to_label(nav_page)
        set_active_page(label)
        try:
            from core.config.navigation_config import get_ancestor_group_ids
            # Pass active_country so shared leaf labels (e.g. "Payroll Input Creation"
            # appearing in both Singapore and Indonesia) expand the correct country's
            # groups rather than always defaulting to the first match in the tree.
            preferred_country = st.session_state.get("active_country")
            ancestors = get_ancestor_group_ids(label, preferred_country=preferred_country)
            if ancestors:
                expand_ancestry(ancestors)
        except Exception:
            pass
        del st.query_params["nav_page"]

    nav_toggle = params.get("nav_toggle")
    if nav_toggle:
        toggle_group(nav_toggle)
        del st.query_params["nav_toggle"]


def _resolve_nav_page_to_label(nav_page: str) -> str:
    """
    Convert a nav_page query-param value to a canonical page label.

    Accepts either a route slug ("payroll_headcount_runtime") or a label
    ("Payroll Headcount Runtime") and always returns the label form that
    matches a key in ROUTE_MAP / NAV_TREE.

    Falls back to nav_page unchanged if no match is found, so unknown
    deep-links degrade gracefully rather than crashing.
    """
    try:
        from core.config.navigation_config import ROUTE_MAP, get_label_for_route
        # Already a known label → return as-is
        if nav_page in ROUTE_MAP:
            return nav_page
        # Looks like a slug → try to resolve to its label
        label = get_label_for_route(nav_page)
        if label:
            return label
    except Exception:
        pass
    # Unknown value — return unchanged; router will fall back to placeholder
    return nav_page


# ════════════════════════════════════════════════════════════════════
# BULK STATE SNAPSHOT  (debug / audit use)
# ════════════════════════════════════════════════════════════════════

def get_session_snapshot() -> dict:
    snapshot = {}
    for key in _DEFAULTS:
        val = st.session_state.get(key)
        if isinstance(val, set):
            snapshot[key] = list(val)
        elif isinstance(val, dict):
            snapshot[key] = {k: v for k, v in val.items()}
        else:
            snapshot[key] = val
    return snapshot


def reset_session() -> None:
    for key in _DEFAULTS:
        if key in st.session_state:
            del st.session_state[key]
    init_session()