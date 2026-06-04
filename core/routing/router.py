"""
core/routing/router.py
───────────────────────
Dynamic router — resolves active session page → renderer callable.

Responsibilities
────────────────
1. Read active route from session state.
2. Look up renderer in PAGE_REGISTRY.
3. Fall back gracefully for unknown routes.
4. Build context dict passed to every renderer.
5. Return a zero-arg callable consumed by render_page_layout().

app.py calls:
    renderer = get_renderer()
    render_page_layout(renderer)

The renderer returned is always a zero-arg lambda that page_layout
can call to get the HTML string for the workspace area.
"""

from __future__ import annotations

from typing import Callable

from core.routing.page_registry import (
    get_renderer as _registry_get,
    get_fallback_renderer,
    has_page,
)
from core.state.session_manager import get_active_page
from core.state.app_state import (
    get_country_context,
    get_module_context,
    get_active_workflow,
    get_payroll_cycle,
    get_breadcrumbs,
)
from core.config.navigation_config import get_route_for_label


# ════════════════════════════════════════════════════════════════════
# PUBLIC API
# ════════════════════════════════════════════════════════════════════

def get_renderer() -> Callable[[], str]:
    """
    Resolve the current active page and return a zero-arg renderer.

    Returns
    -------
    Callable[[], str]
        Call it with no args → returns workspace HTML string.
    """
    label   = get_active_page()
    route   = get_route_for_label(label)
    ctx     = _build_context(label, route)

    page_fn = _resolve(route, label)

    # ── Debug validation — remove after confirming routes are stable ──
    print(f"[ROUTER] ACTIVE LABEL : {label!r}")
    print(f"[ROUTER] RESOLVED ROUTE: {route!r}")
    print(f"[ROUTER] RENDERER      : {getattr(page_fn, '__name__', repr(page_fn))}")

    # Wrap in zero-arg lambda for page_layout compatibility
    def _renderer() -> str:
        return page_fn(ctx)

    return _renderer


# ════════════════════════════════════════════════════════════════════
# RESOLUTION LOGIC
# ════════════════════════════════════════════════════════════════════

def _resolve(route: str, label: str):
    """
    Resolution priority:
    1. Exact route match in PAGE_REGISTRY
    2. Fallback placeholder renderer
    """
    if has_page(route):
        return _registry_get(route)

    # Route not yet implemented → friendly placeholder
    country = get_country_context()
    return get_fallback_renderer(label=label, country=country or "")


# ════════════════════════════════════════════════════════════════════
# CONTEXT BUILDER
# ════════════════════════════════════════════════════════════════════

def _build_context(label: str, route: str) -> dict:
    """
    Assemble the context dict passed to every page renderer.

    Provides a consistent, typed interface so pages don't need to
    query session state themselves.
    """
    return {
        "label":            label,
        "route":            route,
        "country":          get_country_context(),
        "module":           get_module_context(),
        "workflow":         get_active_workflow(),
        "payroll_cycle":    get_payroll_cycle(),
        "breadcrumbs":      get_breadcrumbs(),
    }


# ════════════════════════════════════════════════════════════════════
# ROUTE HELPERS  (for use by sidebar navigation JS → Streamlit bridge)
# ════════════════════════════════════════════════════════════════════

def resolve_route_from_query_params() -> str | None:
    """
    Future: read ?page=<route> from URL query params.
    Returns route slug or None.
    Kept as a stub for deep-link support in a future phase.
    """
    return None