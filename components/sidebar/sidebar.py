"""
components/sidebar/sidebar.py
──────────────────────────────
Production-grade config-driven sidebar renderer.

Architecture — Phase 1B (Navigation Stabilization)
───────────────────────────────────────────────────
This module is a VISUAL RENDERER ONLY.

It does NOT:
  - execute navigation JS
  - mutate URLs or query params
  - own routing state
  - communicate via postMessage or iframe mechanisms

Navigation ownership has moved entirely into native Streamlit
runtime state (st.session_state["active_page"]).  Accordion
expand/collapse state lives in st.session_state["expanded_groups"].

The Python renderer bakes correct open/closed CSS classes and
active-item classes directly into the HTML at render time.
The DOM is always correct on first paint — no JS reconstruction needed.

Scoped group IDs
────────────────
Format: "singapore__payroll" — double-underscore separated slugified path.
Guarantees uniqueness across countries sharing module names.

Rendering pipeline
──────────────────
get_sidebar_html()
  └─ _render_sections()
       ├─ _render_leaf()         — static page item (active class from session)
       └─ _render_group()        — collapsible group, state from session
            └─ _render_tree()    — recursive
"""

from __future__ import annotations

from core.config.navigation_config import (
    NAV_TREE,
    SECTION_LABELS,
    ROUTE_MAP,
    get_meta,
    make_group_id,
)
from core.config.app_config import APP_CONFIG
from core.state.session_manager import get_active_page, is_group_expanded


# ════════════════════════════════════════════════════════════════════
# ICON MAP
# Map nav labels → Lucide-style SVG paths (24px viewBox).
# Add/edit entries here to assign icons per item.
# ════════════════════════════════════════════════════════════════════

# Each value is the inner SVG path/shapes only (no <svg> wrapper).
_ICON_PATHS: dict[str, str] = {
    # ── Top-level / section groups ──────────────────────────────
    "Overview": '<path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/>',
    "Singapore": '<circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>',
    "Indonesia": '<circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>',
    # ── Modules ─────────────────────────────────────────────────
    "Employee DB":      '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "Payroll":          '<rect x="2" y="5" width="20" height="14" rx="2"/><line x1="2" y1="10" x2="22" y2="10"/>',
    "Transaction":      '<polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/>',
    "Leave Management": '<rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
    "Reports":          '<line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>',
    # ── Payroll children ─────────────────────────────────────────
    "Payroll Input Creation":       '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="12" y1="18" x2="12" y2="12"/><line x1="9" y1="15" x2="15" y2="15"/>',
    "Payroll Report Reconciliation":'<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><polyline points="10 9 9 9 8 9"/>',
    "Variation Report Creation":    '<path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>',
    "Payroll Summary Reconciliation":'<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>',
    "Cost Report Generation":       '<path d="M12 2v20M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>',
    "Head Count Report for Payroll":'<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "EDB Report Creation":          '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>',
    "E Banking File Creation":      '<rect x="2" y="5" width="20" height="16" rx="2"/><path d="M2 10h20"/><path d="M6 15h2"/><path d="M10 15h6"/>',
    # ── Other common leaves ──────────────────────────────────────
    "Employee Data Reconciliation": '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>',
    "Head Count Report from MPC":   '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>',
    "Transaction Data":             '<polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/>',
}

# Fallback icon — a simple document shape
_FALLBACK_ICON = '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>'


def _icon(label: str, size: int = 16) -> str:
    """Return a themed SVG icon span for the given nav label."""
    inner = _ICON_PATHS.get(label, _FALLBACK_ICON)
    return (
        f'<span class="sidebar-item-icon">'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        f'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">'
        f'{inner}'
        f'</svg>'
        f'</span>'
    )


# ════════════════════════════════════════════════════════════════════
# LEAF ITEM
# ════════════════════════════════════════════════════════════════════

def _render_leaf(label: str, depth: int, active_page: str) -> str:
    """
    Render a single static nav item (no children).

    Active styling is determined by comparing label to active_page
    from session state. No JS navigation is emitted — routing is
    owned entirely by app.py via st.session_state["active_page"].
    """
    is_active    = label == active_page
    active_cls   = " active" if is_active else ""
    indent_cls   = f" sidebar-indent-{min(depth, 4)}" if depth > 0 else ""
    meta         = get_meta(label)
    disabled     = meta.get("disabled", False)
    disabled_cls = " sidebar-disabled" if disabled else ""

    # Only show icons at depth 0 (top-level leaves).
    # Nested leaves get a smaller dot indicator instead.
    icon_html = _icon(label) if depth == 0 else '<span class="sidebar-item-dot"></span>'

    return (
        f'<div class="sidebar-item{active_cls}{indent_cls}{disabled_cls}" '
        f'data-label="{label}">'
        f'{icon_html}'
        f'<span class="sidebar-item-label">{label}</span>'
        f'</div>'
    )


# ════════════════════════════════════════════════════════════════════
# GROUP ITEM  (expandable accordion section)
# ════════════════════════════════════════════════════════════════════

def _render_group(
    label: str,
    children: dict,
    depth: int,
    active_page: str,
    ancestry: list[str],
) -> str:
    """
    Render a collapsible group.

    Open/closed state is read from session state (is_group_expanded),
    not from JS DOM class manipulation. The correct CSS classes are
    written into the HTML by Python at render time.

    Accordion interaction is handled by the Streamlit layer — no JS
    is emitted here. The visual arrow is decorative only.

    Parameters
    ----------
    ancestry : list[str]
        Labels from the tree root to THIS group, inclusive.
        Used to construct a globally unique scoped_id.
    """
    scoped_id  = make_group_id(ancestry)
    import streamlit as st
    expanded_groups = st.session_state.get("expanded_groups", {})
    if scoped_id in expanded_groups:
        is_open = expanded_groups[scoped_id]
    else:
        is_open = _has_active_descendant(label, active_page, children)

    open_cls   = " sidebar-group-open" if is_open else ""
    child_cls  = " sidebar-group-children-open" if is_open else ""
    indent_cls = f" sidebar-indent-{min(depth, 4)}" if depth > 0 else ""

    inner_html = _render_tree(children, depth + 1, active_page, ancestry)

    # Groups at depth 0 get a full icon; nested groups get the dot.
    icon_html = _icon(label) if depth == 0 else '<span class="sidebar-item-dot"></span>'

    # Chevron SVG (replaces the › character — scales cleanly)
    chevron = (
        '<span class="sidebar-group-arrow">'
        '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" '
        'viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">'
        '<polyline points="9 18 15 12 9 6"/>'
        '</svg>'
        '</span>'
    )

    return (
        f'<div class="sidebar-item sidebar-group{indent_cls}{open_cls}" '
        f'data-group-id="{scoped_id}">'

        f'{icon_html}'
        f'<span class="sidebar-group-label">{label}</span>'
        f'{chevron}'

        f'</div>'

        f'<div class="sidebar-group-children{child_cls}" '
        f'id="grp-{scoped_id}">'
        f'{inner_html}'
        f'</div>'
    )


# ════════════════════════════════════════════════════════════════════
# RECURSIVE TREE
# ════════════════════════════════════════════════════════════════════

def _render_tree(
    tree: dict,
    depth: int,
    active_page: str,
    parent_ancestry: list[str],
) -> str:
    """Recursively render a nav sub-tree."""
    parts = []
    for label, children in tree.items():
        if isinstance(children, dict) and children:
            ancestry = parent_ancestry + [label]
            parts.append(
                _render_group(label, children, depth, active_page, ancestry)
            )
        else:
            parts.append(_render_leaf(label, depth, active_page))
    return "\n".join(parts)


# ════════════════════════════════════════════════════════════════════
# SECTIONS
# ════════════════════════════════════════════════════════════════════

def _render_sections(active_page: str) -> str:
    parts: list[str] = []

    for section_label, section_children in NAV_TREE.items():

        # ── Overview: standalone root item ────────────────────────────
        if section_label == "Overview":
            is_active  = active_page == "Overview"
            active_cls = " active" if is_active else ""
            parts.append(f"""
<div class="sidebar-section">
    <div class="sidebar-group-title">MAIN</div>
    <div class="sidebar-item{active_cls}" data-label="Overview">
        {_icon("Overview")}
        <span class="sidebar-item-label">Overview</span>
    </div>
</div>""")
            continue

        # ── Country / module sections ──────────────────────────────────
        header = SECTION_LABELS.get(section_label, section_label.upper())

        if not isinstance(section_children, dict) or not section_children:
            leaf = _render_leaf(section_label, 0, active_page)
            parts.append(f"""
<div class="sidebar-section">
    <div class="sidebar-group-title">{header}</div>
    {leaf}
</div>""")
            continue

        # Section ancestry starts with the section label itself.
        # e.g. ["Singapore"] so child groups get "singapore__payroll".
        items_html = _render_tree(
            section_children,
            depth=0,
            active_page=active_page,
            parent_ancestry=[section_label],
        )

        parts.append(f"""
<div class="sidebar-section">
    <div class="sidebar-group-title">{header}</div>
    {items_html}
</div>""")

    return "\n".join(parts)


# ════════════════════════════════════════════════════════════════════
# HELPER
# ════════════════════════════════════════════════════════════════════

def _has_active_descendant(group_label: str, active_page: str, children: dict) -> bool:
    """
    Return True if active_page is a descendant of this group.
    Used to auto-open ancestor groups even when session state
    hasn't been explicitly set (e.g. on first load via deep link).
    """
    for label, sub in children.items():
        if label == active_page:
            return True
        if isinstance(sub, dict) and sub:
            if _has_active_descendant(group_label, active_page, sub):
                return True
    return False


# ════════════════════════════════════════════════════════════════════
# PUBLIC ENTRY POINT
# ════════════════════════════════════════════════════════════════════

def get_sidebar_html() -> str:
    active_page   = get_active_page()
    cfg           = APP_CONFIG

    logo_initials = cfg["logo_initials"]
    logo_title    = cfg["app_name"]
    logo_subtitle = "Enterprise Platform"

    sections_html = _render_sections(active_page)

    return f"""
<div class="enterprise-sidebar">

    <div class="sidebar-logo">
        <div class="sidebar-logo-icon">{logo_initials}</div>
        <div>
            <div class="sidebar-logo-title">{logo_title}</div>
            <div class="sidebar-logo-subtitle">{logo_subtitle}</div>
        </div>
    </div>

    <div class="sidebar-nav">
        {sections_html}
    </div>

    <div class="sidebar-footer">
        <div class="sidebar-footer-version">HR Ops Platform v2.0</div>
        <div>© 2026 Global HR</div>
    </div>

</div>
"""