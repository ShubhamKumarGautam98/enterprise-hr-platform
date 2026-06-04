"""
app.py
──────
Enterprise HR Operations Platform — Application Entry Point

Responsibilities
────────────────
1. Configure Streamlit runtime
2. Initialize session state
3. Initialize workflow runtime session
4. Own navigation state via st.session_state["active_page"]
5. Own accordion state via st.session_state["expanded_groups"]
6. Load global enterprise CSS
7. Hide Streamlit chrome (but NOT stSidebar — it hosts nav controls)
8. Render native Streamlit sidebar with enterprise-styled nav buttons
9. Resolve active route via router.py
10. Render workspace HTML via st.html()

ARCHITECTURE — Phase 1C (Final)
────────────────────────────────
  Streamlit native sidebar
    ↓ (st.button clicks)
  session_manager state mutation
    ↓ (st.rerun)
  router.py
    ↓
  page renderer
    ↓
  st.html(workspace only)

The native Streamlit sidebar hosts real st.button() widgets styled
to match the enterprise sidebar design. This gives Streamlit full
interaction ownership without any JS, iframes, or overlay hacks.

The st.html() call renders ONLY the topbar + workspace — NOT the
sidebar — matching what page_layout.py already produces.
"""

from __future__ import annotations

import streamlit as st

from core.config.app_config import APP_CONFIG

st.set_page_config(
    page_title=APP_CONFIG["page_title"],
    page_icon=APP_CONFIG["page_icon"],
    layout=APP_CONFIG["layout"],
    initial_sidebar_state="expanded",
)

# ════════════════════════════════════════════════════════════════════
# CORE IMPORTS
# ════════════════════════════════════════════════════════════════════

from core.state.session_manager import (
    init_session,
    reconcile_nav_params,
    set_active_page,
    toggle_group,
    expand_ancestry,
    get_active_page,
    is_group_expanded,
)

from core.config.navigation_config import (
    NAV_TREE,
    SECTION_LABELS,
    get_meta,
    make_group_id,
)

from core.validation.validation_context import (
    init_validation_session,
)

from core.workflow.workflow_context import init_workflow_session
from core.routing.router import get_renderer
from core.styling.css_loader import load_all_css
from components.layout.page_layout import render_page_layout

# ════════════════════════════════════════════════════════════════════
# SESSION INITIALIZATION
# ════════════════════════════════════════════════════════════════════

init_session()
init_workflow_session()
init_validation_session()

reconcile_nav_params()
load_all_css()

# ════════════════════════════════════════════════════════════════════
# GLOBAL CSS
# Hides Streamlit chrome but KEEPS stSidebar visible —
# the sidebar hosts the native nav interaction buttons.
# ════════════════════════════════════════════════════════════════════

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    /* ── Streamlit chrome removal ──────────────────────────────── */
    #MainMenu                          { visibility: hidden; }
    footer                             { visibility: hidden; }
    header                             { visibility: hidden; }
    div[data-testid="stToolbar"]       { display: none; }
    div[data-testid="stDecoration"]    { display: none; }
    div[data-testid="stStatusWidget"]  { display: none; }

    /* ── Main content reset ─────────────────────────────────────── */
    .block-container {
        padding:    0 !important;
        margin:     0 !important;
        max-width:  100% !important;
    }
    .stApp {
        margin:     0;
        padding:    0;
        overflow:   hidden;
        background: transparent;
    }
    iframe { border: none !important; }

    /* ── Push main content area away from sidebar ─────────────────
       Target every layer Streamlit wraps the main column in.
       Using margin-left on the main content section itself.
    ── */
    .stMainBlockContainer,
    div[data-testid="stMainBlockContainer"],
    div[data-testid="stAppViewBlockContainer"],
    section.main > div,
    .main > div {
        padding-left: 32px !important;
    }

    /* The iframe Streamlit wraps st.html() output in */
    div[data-testid="stHtml"] iframe,
    div[data-testid="stHtml"] {
        margin-left: 0 !important;
    }

    /* Streamlit's main section (not sidebar) */
    section.main {
        padding-left: 32px !important;
    }

    /* ══════════════════════════════════════════════════════════════
       SIDEBAR SHELL
    ══════════════════════════════════════════════════════════════ */
    section[data-testid="stSidebar"] {
        background:   #FFFFFF !important;
        border-right: 1px solid #E5E7EB !important;
        min-width:    260px !important;
        max-width:    260px !important;
        padding:      0 !important;
        font-family:  'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
    }
    section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
        padding:    0 !important;
        overflow-y: auto !important;
        height:     100vh;
        display:    flex;
        flex-direction: column;
    }
    section[data-testid="stSidebar"] [data-testid="stElementContainer"] {
        margin:  0 !important;
        padding: 0 !important;
    }
    section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
        gap:     0 !important;
        padding: 0 !important;
    }
    button[data-testid="collapsedControl"] { display: none !important; }

    /* ══════════════════════════════════════════════════════════════
       LOGO BLOCK — 72px, horizontal flex, bottom border
    ══════════════════════════════════════════════════════════════ */
    .sidebar-logo-block {
        display:        flex;
        align-items:    center;
        gap:            12px;
        height:         72px;
        min-height:     72px;
        padding:        0 16px;
        border-bottom:  1px solid #E5E7EB;
        flex-shrink:    0;
        margin-bottom:  0;
    }
    .sidebar-logo-icon {
        width:           40px;
        height:          40px;
        border-radius:   12px;
        background:      #3B82F6;
        color:           #FFFFFF;
        font-weight:     700;
        font-size:       15px;
        display:         flex;
        align-items:     center;
        justify-content: center;
        flex-shrink:     0;
        letter-spacing:  -0.01em;
    }
    .sidebar-logo-title {
        font-size:      17px;
        font-weight:    700;
        color:          #111827;
        line-height:    1.2;
        letter-spacing: -0.02em;
    }
    .sidebar-logo-subtitle {
        font-size:   12px;
        color:       #9CA3AF;
        margin-top:  2px;
        font-weight: 400;
    }

    /* ══════════════════════════════════════════════════════════════
       SECTION HEADERS
    ══════════════════════════════════════════════════════════════ */
    .sidebar-section-header {
        font-family:    'Inter', sans-serif !important;
        font-size:      10px !important;
        font-weight:    700 !important;
        color:          #9CA3AF !important;
        letter-spacing: 0.09em !important;
        text-transform: uppercase !important;
        padding:        20px 8px 6px !important;
        line-height:    1 !important;
        pointer-events: none;
        user-select:    none;
    }

    /* ══════════════════════════════════════════════════════════════
       NAV BUTTONS — invisible overlay click targets
       Visual rows are HTML divs rendered before each button.
       Buttons are position:absolute, opacity:0, overlaying the row.
    ══════════════════════════════════════════════════════════════ */
    section[data-testid="stSidebar"] .stButton {
        position: relative !important;
        margin:   0 !important;
        padding:  0 !important;
        width:    100% !important;
    }
    section[data-testid="stSidebar"] .stButton > button {
        width:      100% !important;
        background: transparent !important;
        border:     none !important;
        box-shadow: none !important;
        cursor:     pointer !important;
        transform:  none !important;
        outline:    none !important;
    }
    section[data-testid="stSidebar"] .stButton > button:focus,
    section[data-testid="stSidebar"] .stButton > button:focus-visible {
        box-shadow: none !important;
        outline:    none !important;
    }
    section[data-testid="stSidebar"] .stButton > button p {
        margin:  0 !important;
        display: none !important;  /* Prevents button label text from showing as duplicate */
    }

    /* ── Footer ── */
    .sidebar-footer-block {
        padding:     12px 16px 16px;
        border-top:  1px solid #E5E7EB;
        font-family: 'Inter', sans-serif;
        font-size:   11px;
        color:       #9CA3AF;
        line-height: 1.7;
        flex-shrink: 0;
        margin-top:  auto;
    }
    .sidebar-footer-version { font-weight: 500; }

    /* ── Disabled items ── */
    .sidebar-item-disabled {
        display:        flex;
        align-items:    center;
        gap:            10px;
        height:         38px;
        padding:        0 10px;
        border-radius:  8px;
        margin-bottom:  1px;
        font-family:    'Inter', sans-serif;
        font-size:      14px;
        font-weight:    500;
        color:          #374151;
        opacity:        0.4;
        cursor:         not-allowed;
        user-select:    none;
        box-sizing:     border-box;
    }

    /* Scrollbar */
    section[data-testid="stSidebar"] [data-testid="stSidebarContent"]::-webkit-scrollbar { width: 4px; }
    section[data-testid="stSidebar"] [data-testid="stSidebarContent"]::-webkit-scrollbar-track { background: transparent; }
    section[data-testid="stSidebar"] [data-testid="stSidebarContent"]::-webkit-scrollbar-thumb {
        background:    #D1D5DB;
        border-radius: 9999px;
    }
    section[data-testid="stSidebar"] [data-testid="stSidebarContent"]::-webkit-scrollbar-thumb:hover {
        background: #9CA3AF;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# ════════════════════════════════════════════════════════════════════
# ICON MAP  — SVG path data keyed by nav label
# Matches sidebar.py _ICON_PATHS exactly so icons are consistent
# across both HTML and native-button rendering paths.
# ════════════════════════════════════════════════════════════════════

_ICON_PATHS: dict[str, str] = {
    "Overview":                        '<path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/>',
    "Singapore":                       '<circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>',
    "Indonesia":                       '<circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>',
    "Payroll":                         '<rect x="2" y="5" width="20" height="14" rx="2"/><line x1="2" y1="10" x2="22" y2="10"/>',
    "Employee DB":                     '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "Transaction":                     '<polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/>',
    "Leave Management":                '<rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
    "Employee Data Reconciliation":    '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>',
    "Head Count Report from MPC":      '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "Payroll Report Reconciliation":   '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>',
    "Payroll Input Creation":          '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="12" y1="18" x2="12" y2="12"/><line x1="9" y1="15" x2="15" y2="15"/>',
    "E Banking File Creation":         '<rect x="2" y="5" width="20" height="16" rx="2"/><path d="M2 10h20"/><path d="M6 15h2"/><path d="M10 15h6"/>',
    "Payroll Variance Runtime":        '<polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/>',
    "Payroll Summary Reconciliation":  '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>',
    "Cost Report Generation":          '<path d="M12 2v20M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>',
    "Head Count Report for Payroll":   '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "EDB Report Creation":             '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>',
    "Transaction Data":                '<polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/>',
    "Variation Report Creation":       '<path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>',
}
_FALLBACK_ICON = '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>'
_CHEVRON_RIGHT = '<polyline points="9 18 15 12 9 6"/>'
_CHEVRON_DOWN  = '<polyline points="6 9 12 15 18 9"/>'


def _svg(paths: str, size: int = 16, color: str = "currentColor") -> str:
    """Inline SVG string."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" '
        f'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" '
        f'style="flex-shrink:0;vertical-align:middle;">'
        f'{paths}</svg>'
    )


def _icon_html(label: str, color: str = "currentColor") -> str:
    """Return an inline SVG icon for the given label."""
    return _svg(_ICON_PATHS.get(label, _FALLBACK_ICON), size=16, color=color)


def _nav_row_html(
    label: str,
    *,
    is_active: bool = False,
    is_group: bool = False,
    is_open: bool = False,
    depth: int = 0,
    disabled: bool = False,
    show_icon: bool = True,
) -> str:
    """
    Render a complete nav row as an HTML div (for visual display only).
    A zero-height invisible st.button is rendered immediately after to
    capture clicks — the HTML row is the visual, the button is the hit target.
    """
    icon_color  = "#2563EB" if is_active else ("#6B7280" if depth == 0 else "#9CA3AF")
    text_color  = "#2563EB" if is_active else ("#374151" if depth == 0 else "#6B7280")
    bg_color    = "#EEF4FF" if is_active else "transparent"
    font_weight = "600" if is_active else ("600" if is_group and depth == 0 else "500")
    font_size   = "14px" if depth == 0 else "13px"
    opacity     = "0.4" if disabled else "1"
    indent_left = {0: 10, 1: 28, 2: 40, 3: 54}.get(depth, 54)

    icon_part = _icon_html(label, color=icon_color) if show_icon else (
        f'<span style="width:6px;height:6px;border-radius:50%;'
        f'background:{"#2563EB" if is_active else "#9CA3AF"};'
        f'display:inline-block;flex-shrink:0;margin-right:2px;"></span>'
    )

    chevron_part = ""
    if is_group:
        chev_paths = _CHEVRON_DOWN if is_open else _CHEVRON_RIGHT
        chevron_part = (
            f'<span style="margin-left:auto;display:flex;align-items:center;'
            f'transition:transform 0.2s ease;">'
            + _svg(chev_paths, size=14, color="#9CA3AF")
            + '</span>'
        )

    label_display = label.upper() if (is_group and depth == 0) else label
    label_color   = "#2563EB" if (is_group and depth == 0 and is_active) else (
                    "#2563EB" if (is_group and depth == 0 and not is_active) else text_color)
    if is_group and depth == 0:
        label_color = "#2563EB" if is_active else "#374151"

    return (
        f'<div style="'
        f'display:flex;align-items:center;gap:10px;'
        f'height:{"38px" if depth==0 else "36px"};'
        f'padding:0 10px 0 {indent_left}px;'
        f'border-radius:8px;margin-bottom:1px;'
        f'background:{bg_color};'
        f'opacity:{opacity};'
        f'pointer-events:none;'  # clicks go to the invisible button beneath
        f'box-sizing:border-box;'
        f'">'
        f'{icon_part}'
        f'<span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;'
        f'font-size:{font_size};font-weight:{font_weight};color:{label_color};'
        f'font-family:Inter,-apple-system,sans-serif;">'
        f'{label_display}</span>'
        f'{chevron_part}'
        f'</div>'
    )


# ════════════════════════════════════════════════════════════════════
# HELPERS
# ════════════════════════════════════════════════════════════════════

def _has_active_descendant(active_page: str, subtree: dict) -> bool:
    """Recursively check if active_page exists anywhere in subtree."""
    for label, children in subtree.items():
        if label == active_page:
            return True
        if isinstance(children, dict) and children:
            if _has_active_descendant(active_page, children):
                return True
    return False


def _get_subtree(ancestry: list[str]) -> dict:
    """
    Walk NAV_TREE along ancestry and return that node's children dict.
    Returns {} if the path does not exist.
    """
    from core.config.navigation_config import NAV_TREE as _NAV_TREE
    node = _NAV_TREE
    for step in ancestry:
        if not isinstance(node, dict):
            return {}
        node = node.get(step, {})
    return node if isinstance(node, dict) else {}


def _should_auto_open(ancestry: list[str], active_page: str, active_country: str | None) -> bool:
    """
    Decide whether a group should auto-open based on the active page.

    Two-gate check:
    1. Country gate: if this group belongs to a different country than
       active_country, return False immediately. This is the definitive
       fix for cross-country bleed — "Cost Report Generation" exists in
       both Singapore and Indonesia, so we MUST check country first.
    2. Descendant gate: only then check if active_page lives inside
       this specific group's subtree in NAV_TREE.

    ancestry example: ["Singapore", "Payroll"]
    active_country  : "Singapore"  → gate passes
    active_country  : "Indonesia"  → gate fails → Indonesia Payroll stays closed
    """
    if not ancestry:
        return False

    # Gate 1 — country match
    # ancestry[0] is always the top-level country label (e.g. "Singapore")
    group_country = ancestry[0]
    if active_country and group_country != active_country:
        return False  # Different country — never auto-open

    # Gate 2 — descendant check within this exact subtree
    subtree = _get_subtree(ancestry)
    return _has_active_descendant(active_page, subtree)
    return node if isinstance(node, dict) else {}


def _inject_invisible_button_css(key: str) -> None:
    """
    Make a specific button invisible + zero-height so it acts as a
    click target only. The visual row is the HTML div above it.
    The button still occupies the DOM for Streamlit interaction,
    but has zero visual footprint.
    """
    st.sidebar.markdown(
        f"""<style>
        section[data-testid="stSidebar"] button[aria-label="{key}"] {{
            position:   absolute !important;
            opacity:    0 !important;
            height:     38px !important;
            min-height: 38px !important;
            width:      calc(100% - 24px) !important;
            margin-top: -39px !important;
            z-index:    10 !important;
            cursor:     pointer !important;
            border:     none !important;
            background: transparent !important;
            padding:    0 !important;
        }}
        </style>""",
        unsafe_allow_html=True,
    )


def _render_sidebar_tree(
    tree: dict,
    parent_ancestry: list[str],
    depth: int,
    active_page: str,
    idx_counter: list,
) -> None:
    """
    Recursively render nav tree items.

    Strategy: render a styled HTML div (the visual), then immediately
    render an invisible st.sidebar.button() sized to overlay it
    (the click target). No JS required — pure CSS positioning.
    """
    for label, children in tree.items():
        idx = idx_counter[0]
        idx_counter[0] += 1

        if isinstance(children, dict) and children:
            # ── Group / accordion ──────────────────────────────────
            ancestry  = parent_ancestry + [label]
            scoped_id = make_group_id(ancestry)
            active_country = st.session_state.get("active_country")
            is_open = (
                is_group_expanded(scoped_id)
                or _should_auto_open(ancestry, active_page, active_country)
            )
            key       = f"nav_group__{idx}__{scoped_id}"

            # Visual row
            st.sidebar.markdown(
                _nav_row_html(label, is_group=True, is_open=is_open, depth=depth),
                unsafe_allow_html=True,
            )
            # Invisible click target (empty label prevents duplicate text rendering)
            _inject_invisible_button_css(key)
            if st.sidebar.button(" ", key=key):
                toggle_group(scoped_id)
                # Track active country when the top-level country group is clicked.
                # ancestry[0] is always the country label at depth 0.
                if depth == 0 and ancestry:
                    from core.state.session_manager import set_active_country
                    set_active_country(ancestry[0])
                st.rerun()

            if is_open:
                _render_sidebar_tree(children, ancestry, depth + 1, active_page, idx_counter)

        else:
            # ── Leaf / page item ───────────────────────────────────
            meta      = get_meta(label)
            disabled  = meta.get("disabled", False)
            is_active = label == active_page
            key       = f"nav_leaf__{idx}__{label}"

            if disabled:
                st.sidebar.markdown(
                    _nav_row_html(label, depth=depth, disabled=True),
                    unsafe_allow_html=True,
                )
                continue

            # Visual row
            st.sidebar.markdown(
                _nav_row_html(label, is_active=is_active, depth=depth),
                unsafe_allow_html=True,
            )
            # Invisible click target (empty label prevents duplicate text rendering)
            _inject_invisible_button_css(key)
            if st.sidebar.button(" ", key=key):
                set_active_page(label)
                # Track which country the user navigated into.
                # parent_ancestry[0] is always the country label (e.g. "Singapore").
                if parent_ancestry:
                    from core.state.session_manager import set_active_country
                    set_active_country(parent_ancestry[0])
                    # Expand all ancestor groups using the scoped ancestry we already
                    # have at render time — no guessing, always correct country.
                    ancestors = [
                        make_group_id(parent_ancestry[:i+1])
                        for i in range(len(parent_ancestry))
                    ]
                    expand_ancestry(ancestors)
                st.rerun()


# ════════════════════════════════════════════════════════════════════
# ENTERPRISE SIDEBAR — Native Streamlit
# ════════════════════════════════════════════════════════════════════

def render_sidebar() -> None:
    """
    Render the enterprise navigation sidebar using native Streamlit
    sidebar widgets styled to match the Modern Sidebar v1 reference.

    Each nav item is rendered as:
      1. A styled HTML div (visual — icon + label + chevron)
      2. An invisible overlaid st.button (click target)

    Interaction model:
      - Leaf button clicked  → set_active_page() → st.rerun()
      - Group button clicked → toggle_group()    → st.rerun()
    """
    active_page = get_active_page()
    cfg         = APP_CONFIG

    # ── Logo block ────────────────────────────────────────────────────
    st.sidebar.markdown(
        f"""
        <div class="sidebar-logo-block">
            <div class="sidebar-logo-icon">{cfg["logo_initials"]}</div>
            <div>
                <div class="sidebar-logo-title">{cfg["app_name"]}</div>
                <div class="sidebar-logo-subtitle">Enterprise Platform</div>
            </div>
        </div>
        <style>
        section[data-testid="stSidebar"] [data-testid="stSidebarContent"] > div {{
            padding: 0 12px 16px !important;
        }}
        /* Relative positioning context so invisible buttons can overlay rows */
        section[data-testid="stSidebar"] .stButton {{
            position: relative !important;
            margin:   0 !important;
            padding:  0 !important;
            width:    100% !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )

    idx_counter = [0]

    for section_label, section_children in NAV_TREE.items():

        # ── Overview ──────────────────────────────────────────────
        if section_label == "Overview":
            st.sidebar.markdown(
                '<div class="sidebar-section-header">MAIN</div>',
                unsafe_allow_html=True,
            )
            is_active = active_page == "Overview"
            key       = f"nav_leaf__{idx_counter[0]}__Overview"
            idx_counter[0] += 1

            st.sidebar.markdown(
                _nav_row_html("Overview", is_active=is_active, depth=0),
                unsafe_allow_html=True,
            )
            _inject_invisible_button_css(key)
            if st.sidebar.button(" ", key=key):
                if not is_active:
                    set_active_page("Overview")
                    st.rerun()
            continue

        # ── Country / module sections ─────────────────────────────
        if not isinstance(section_children, dict) or not section_children:
            header = SECTION_LABELS.get(section_label, section_label.upper())
            st.sidebar.markdown(
                f'<div class="sidebar-section-header">{header}</div>',
                unsafe_allow_html=True,
            )
            _render_sidebar_tree(
                {section_label: {}},
                [],
                depth=0,
                active_page=active_page,
                idx_counter=idx_counter,
            )
            continue

        _render_sidebar_tree(
            {section_label: section_children},
            parent_ancestry=[],
            depth=0,
            active_page=active_page,
            idx_counter=idx_counter,
        )

    # ── Footer ───────────────────────────────────────────────────────
    st.sidebar.markdown(
        """
        <div style="
            padding:     12px 16px 16px;
            border-top:  1px solid #E5E7EB;
            margin-top:  auto;
            font-family: Inter,-apple-system,sans-serif;
        ">
            <div style="
                display:       flex;
                align-items:   center;
                gap:           10px;
                background:    #F8FAFC;
                border:        1px solid #E5E7EB;
                border-radius: 10px;
                padding:       10px 12px;
            ">
                <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18"
                     viewBox="0 0 24 24" fill="none" stroke="#2563EB"
                     stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"
                     style="flex-shrink:0;">
                    <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
                    <polyline points="9 12 11 14 15 10"/>
                </svg>
                <div>
                    <div style="font-size:12px;font-weight:600;color:#111827;line-height:1.3;">
                        HR Ops Platform v2.0
                    </div>
                    <div style="font-size:11px;color:#9CA3AF;margin-top:1px;">
                        &copy; 2026 Global HR
                    </div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


render_sidebar()

# ════════════════════════════════════════════════════════════════════
# ROUTE RESOLUTION
# ════════════════════════════════════════════════════════════════════

from core.runtime.runtime_layer import render_runtime_layer

renderer = get_renderer()

# ════════════════════════════════════════════════════════════════════
# WORKSPACE — st.html() renders topbar + content only
# ════════════════════════════════════════════════════════════════════
top_shell = st.container()

with top_shell:
    render_page_layout(renderer)

runtime_mount = st.container()

with runtime_mount:
    render_runtime_layer()