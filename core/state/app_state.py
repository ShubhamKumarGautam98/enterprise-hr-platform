"""
core/state/app_state.py
────────────────────────
App State Engine — clean high-level state interface.

This layer sits above session_manager.py and provides:
- domain-oriented state accessors (not raw session keys)
- compound state queries
- future workflow integration hooks
- state-change side-effect coordination

Components should prefer app_state helpers over calling
session_manager functions directly when compound logic is needed.
"""

from __future__ import annotations

from core.state import session_manager as _sm
from core.config.navigation_config import (
    NAV_TREE,
    ROUTE_MAP,
    get_label_for_route,
    get_route_for_label,
    _slugify,
)


# ════════════════════════════════════════════════════════════════════
# NAVIGATION STATE
# ════════════════════════════════════════════════════════════════════

def navigate_to(label: str) -> None:
    """
    Full navigation action:
    1. Set active page
    2. Derive + set active country from label
    3. Derive + set active module
    4. Auto-expand parent sidebar sections
    """
    _sm.set_active_page(label)
    country, module = _resolve_country_module(label)
    _sm.set_active_country(country)
    _sm.set_active_module(module)

    # Auto-expand parent groups so the active item is visible
    parents = _find_parents(label, NAV_TREE)
    for parent in parents:
        _sm.expand_menu(parent)


def navigate_to_route(route: str) -> None:
    """Navigate using a route slug instead of a label."""
    label = get_label_for_route(route)
    if label:
        navigate_to(label)


def get_current_page() -> str:
    return _sm.get_active_page()


def get_current_route() -> str:
    label = _sm.get_active_page()
    return get_route_for_label(label)


def get_breadcrumbs() -> list[str]:
    """Return ordered breadcrumb path for the active page."""
    label = _sm.get_active_page()
    parents = _find_parents(label, NAV_TREE)
    return parents + [label] if label not in parents else parents


# ════════════════════════════════════════════════════════════════════
# COUNTRY / MODULE CONTEXT
# ════════════════════════════════════════════════════════════════════

def get_country_context() -> str | None:
    return _sm.get_active_country()


def get_module_context() -> str | None:
    return _sm.get_active_module()


def _resolve_country_module(label: str) -> tuple[str | None, str | None]:
    """
    Walk NAV_TREE to determine which country and module a label belongs to.
    Returns (country, module) — either may be None.
    """
    for country, country_children in NAV_TREE.items():
        if country == "Overview":
            continue
        if label == country:
            return country, None
        if isinstance(country_children, dict):
            for module, module_children in country_children.items():
                if label == module:
                    return country, module
                if isinstance(module_children, dict):
                    if label in module_children:
                        return country, module
    return None, None


# ════════════════════════════════════════════════════════════════════
# SIDEBAR STATE
# ════════════════════════════════════════════════════════════════════

def get_expanded_menus() -> set:
    return _sm.get_expanded_menus()


def toggle_sidebar_group(label: str) -> None:
    _sm.toggle_menu(label)


def is_sidebar_group_expanded(label: str) -> bool:
    return _sm.is_menu_expanded(label)


# ════════════════════════════════════════════════════════════════════
# PAYROLL CYCLE
# ════════════════════════════════════════════════════════════════════

def get_payroll_cycle() -> str:
    return _sm.get_payroll_cycle()


def set_payroll_cycle(period: str) -> None:
    _sm.set_payroll_cycle(period)


# ════════════════════════════════════════════════════════════════════
# WORKFLOW CONTEXT  (reserved for future phase)
# ════════════════════════════════════════════════════════════════════

def get_active_workflow() -> str | None:
    return _sm.get_active_workflow()


def set_active_workflow(workflow: str | None) -> None:
    _sm.set_active_workflow(workflow)


def clear_workflow() -> None:
    _sm.set_active_workflow(None)


# ════════════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ════════════════════════════════════════════════════════════════════

def _find_parents(target: str, tree: dict, path: list[str] | None = None) -> list[str]:
    """
    DFS to find the ancestor group labels for a given leaf/group label.
    Returns the path list not including the target itself.
    """
    if path is None:
        path = []
    for label, children in tree.items():
        if label == target:
            return path
        if isinstance(children, dict) and children:
            result = _find_parents(target, children, path + [label])
            if result is not None:
                return result
    return []


# ════════════════════════════════════════════════════════════════════
# DIAGNOSTICS
# ════════════════════════════════════════════════════════════════════

def get_app_state_snapshot() -> dict:
    """Full state snapshot for debugging / audit logging."""
    return {
        "active_page":     get_current_page(),
        "active_route":    get_current_route(),
        "active_country":  get_country_context(),
        "active_module":   get_module_context(),
        "active_workflow": get_active_workflow(),
        "payroll_cycle":   get_payroll_cycle(),
        "expanded_menus":  list(get_expanded_menus()),
        "breadcrumbs":     get_breadcrumbs(),
    }
