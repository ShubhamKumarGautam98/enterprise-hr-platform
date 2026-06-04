"""
core/routing/page_registry.py
──────────────────────────────
Centralized page registry.

PAGE_REGISTRY maps route slugs → renderer callables.

Renderer contract
─────────────────
Each renderer is a callable:
    def render_<page>(ctx: dict | None = None) -> str:
        ...
It receives an optional context dict and returns an HTML string.

Registration
─────────────
Pages self-register via register_page() at import time, OR
they are bulk-registered here in _bootstrap_registry().

Adding a new page
─────────────────
1. Create pages/<country>/<module>.py with a render_* function.
2. Call register_page("route_slug", render_fn) in that module, OR
   add it to _bootstrap_registry() below.

No other file needs to change.
"""

from __future__ import annotations

from typing import Callable

try:
    from pages.singapore.payroll.payroll_input_creation import (
        render_payroll_input_creation_page,
    )

    PAYROLL_IMPORT_ERROR = None

except Exception as e:
    PAYROLL_IMPORT_ERROR = str(e)

    def render_payroll_input_creation_page(ctx=None):
        return f'''
        <div style="
            padding:40px;
            font-family:monospace;
            color:red;
        ">
            <h2>Payroll Page Import Failed</h2>
            <pre>{PAYROLL_IMPORT_ERROR}</pre>
        </div>
        '''

try:
    from pages.singapore.payroll.edb_report_creation import (
        render_edb_report_creation_page,
    )

    EDB_IMPORT_ERROR = None

except Exception as e:
    EDB_IMPORT_ERROR = str(e)

    def render_edb_report_creation_page(ctx=None):
        return f'''
        <div style="padding:40px;font-family:monospace;color:red;">
            <h2>EDB Page Import Failed</h2>
            <pre>{EDB_IMPORT_ERROR}</pre>
        </div>
        '''


# ── Variance Runtime import ───────────────────────────────────────
try:
    from pages.singapore.payroll.variance_runtime import (
        render_variance_runtime_page,
    )

    VARIANCE_IMPORT_ERROR = None

except Exception as e:
    VARIANCE_IMPORT_ERROR = str(e)

    def render_variance_runtime_page(ctx=None):
        return f'''
        <div style="padding:40px;font-family:monospace;color:red;">
            <h2>Variance Runtime Page Import Failed</h2>
            <pre>{VARIANCE_IMPORT_ERROR}</pre>
        </div>
        '''


# ── Cost Report Generation import ────────────────────────────────
try:
    from pages.singapore.payroll.cost_report_generation import (
        render_cost_report_generation_page,
    )

    COST_REPORT_IMPORT_ERROR = None

except Exception as e:
    COST_REPORT_IMPORT_ERROR = str(e)

    def render_cost_report_generation_page(ctx=None):
        return f'''
        <div style="padding:40px;font-family:monospace;color:red;">
            <h2>Cost Report Generation Page Import Failed</h2>
            <pre>{COST_REPORT_IMPORT_ERROR}</pre>
        </div>
        '''


# ── Headcount Runtime import ─────────────────────────────────────
try:
    from pages.singapore.payroll.headcount_runtime import (
        render_headcount_runtime_page,
    )

    HEADCOUNT_IMPORT_ERROR = None

except Exception as e:
    import traceback as _tb
    HEADCOUNT_IMPORT_ERROR = _tb.format_exc()

    def render_headcount_runtime_page(ctx=None):
        import streamlit as _st
        _st.error(
            f"⛔ Payroll Headcount Runtime failed to load.\n\n"
            f"**Import error:**\n```\n{HEADCOUNT_IMPORT_ERROR}\n```"
        )
        return ""


# ── MPC Head Count Runtime import ────────────────────────────────
try:
    from pages.singapore.head_count_report_from_mpc import (
        render_head_count_report_from_mpc_page,
    )

    MPC_HEADCOUNT_IMPORT_ERROR = None

except Exception as e:
    MPC_HEADCOUNT_IMPORT_ERROR = str(e)

    def render_head_count_report_from_mpc_page(ctx=None):
        return f'''
        <div style="padding:40px;font-family:monospace;color:red;">
            <h2>MPC Head Count Runtime Import Failed</h2>
            <pre>{MPC_HEADCOUNT_IMPORT_ERROR}</pre>
        </div>
        '''


# ── E-Banking File Creation import ──────────────────────────────────
try:
    from pages.singapore.payroll.e_banking_file_creation import (
        render_e_banking_file_creation_page,
    )

    EBANKING_IMPORT_ERROR = None

except Exception as e:
    import traceback as _tb
    EBANKING_IMPORT_ERROR = _tb.format_exc()

    def render_e_banking_file_creation_page(ctx=None):
        import streamlit as _st
        _st.error(
            f"⛔ E-Banking Runtime failed to load.\n\n"
            f"**Import error:**\n```\n{EBANKING_IMPORT_ERROR}\n```"
        )
        return ""


# ── Payroll Report Reconciliation import (Singapore-only) ─────────────────────
try:
    from pages.singapore.payroll.payroll_report_reconciliation import (
        render_payroll_report_reconciliation_page,
    )

    PAYROLL_RECON_IMPORT_ERROR = None

except Exception as e:
    import traceback as _tb
    PAYROLL_RECON_IMPORT_ERROR = _tb.format_exc()

    def render_payroll_report_reconciliation_page(ctx=None):
        import streamlit as _st
        _st.error(
            f"⛔ Payroll Report Reconciliation failed to load.\n\n"
            f"**Import error:**\n```\n{PAYROLL_RECON_IMPORT_ERROR}\n```"
        )
        return ""


# ── Type alias ───────────────────────────────────────────────────────────────
PageRenderer = Callable[[dict | None], str]

# ── Internal registry store ───────────────────────────────────────────────────
_REGISTRY: dict[str, PageRenderer] = {}


# ════════════════════════════════════════════════════════════════════
# REGISTRATION API
# ════════════════════════════════════════════════════════════════════

def register_page(route: str, renderer: PageRenderer) -> None:
    """
    Register a page renderer under a route slug.

    Parameters
    ----------
    route    : str           — route slug (e.g. "overview", "payroll_input_creation")
    renderer : PageRenderer  — callable(ctx) → HTML string
    """
    _REGISTRY[route] = renderer


def register_pages(mapping: dict[str, PageRenderer]) -> None:
    """Bulk-register multiple pages at once."""
    for route, renderer in mapping.items():
        register_page(route, renderer)


# ════════════════════════════════════════════════════════════════════
# LOOKUP API
# ════════════════════════════════════════════════════════════════════

def get_renderer(route: str) -> PageRenderer | None:
    """Return renderer for route, or None if not found."""
    return _REGISTRY.get(route)


def has_page(route: str) -> bool:
    return route in _REGISTRY


def list_routes() -> list[str]:
    """Return all registered route slugs."""
    return list(_REGISTRY.keys())


# ════════════════════════════════════════════════════════════════════
# FALLBACK / PLACEHOLDER RENDERER
# ════════════════════════════════════════════════════════════════════

def _render_coming_soon(ctx: dict | None = None) -> str:
    label = (ctx or {}).get("label", "This Page")
    country = (ctx or {}).get("country", "")
    country_badge = (
        f'<span class="page-badge">{country}</span>' if country else ""
    )
    return f"""
    <div class="page-heading">
        <div class="page-title">{label} {country_badge}</div>
        <div class="page-subtitle">This module is being prepared for the next release.</div>
    </div>
    <div class="enterprise-card placeholder-large">
        <div class="placeholder-title">Module Under Construction</div>
        <div class="placeholder-box">
            <strong>{label}</strong> will be available in an upcoming sprint.<br/>
            The enterprise routing and session infrastructure is already in place.
        </div>
    </div>
    """


def get_fallback_renderer(label: str = "", country: str = "") -> PageRenderer:
    """Return a closure that renders a coming-soon placeholder for the given label."""
    def _renderer(ctx: dict | None = None) -> str:
        merged_ctx = {"label": label, "country": country}
        if ctx:
            merged_ctx.update(ctx)
        return _render_coming_soon(merged_ctx)
    return _renderer


# ════════════════════════════════════════════════════════════════════
# BOOTSTRAP  — register all known pages at import time
# ════════════════════════════════════════════════════════════════════

def _bootstrap_registry() -> None:
    """
    Import and register all page renderers.

    Pattern:
    - Concrete pages: import their render_* function, register it.
    - Placeholder pages: register get_fallback_renderer(...).

    When a real page module is ready, swap its line from
    fallback → real import.
    """
    # ── Concrete pages ──────────────────────────────────────────────
    from pages.overview.overview import render_overview_page
    register_page("overview", render_overview_page)

    # ── Singapore ───────────────────────────────────────────────────
    _sg = "Singapore"
    register_pages(
        {
            "employee_data_reconciliation": get_fallback_renderer("Employee Data Reconciliation", _sg),
            # ↓ INTEGRATED — MPC Head Count Runtime replaces placeholder
            "head_count_report_from_mpc":   render_head_count_report_from_mpc_page,
            "transaction_data":             get_fallback_renderer("Transaction Data", _sg),
            "leave_management":             get_fallback_renderer("Leave Management", _sg),
            # Singapore → Payroll sub-pages
            "payroll_report_reconciliation":  lambda ctx=None: render_payroll_report_reconciliation_page({**(ctx or {}), "country_code": "SG"}),
            "payroll_input_creation":         render_payroll_input_creation_page,
            # ↓ INTEGRATED — E-Banking File Creation Runtime replaces placeholder
            "e_banking_file_creation":        render_e_banking_file_creation_page,
            "payroll_summary_reconciliation": get_fallback_renderer("Payroll Summary Reconciliation", _sg),
            "cost_report_generation":         render_cost_report_generation_page,
            "head_count_report_for_payroll":  render_headcount_runtime_page,
            "edb_report_creation":            render_edb_report_creation_page,
            "payroll_variance_runtime":       render_variance_runtime_page,
        }
    )

    # ── Indonesia ────────────────────────────────────────────────────
    _id = "Indonesia"
    register_pages(
        {
            "employee_data_reconciliation_id": get_fallback_renderer("Employee Data Reconciliation", _id),
            "payroll_report_reconciliation_id": get_fallback_renderer("Payroll Report Reconciliation", _id),
            "payroll_input_creation_id":        get_fallback_renderer("Payroll Input Creation", _id),
        }
    )


# Run bootstrap when this module is first imported
_bootstrap_registry()