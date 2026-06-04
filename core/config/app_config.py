"""
core/config/app_config.py
──────────────────────────
Central application configuration registry.

All app-level constants live here.
Components read from APP_CONFIG — no magic strings scattered in components.
"""

APP_CONFIG: dict = {
    # ── Streamlit page settings ──────────────────────────────────────
    "page_title":            "HR Ops Platform",
    "page_icon":             "🏢",
    "layout":                "wide",
    "initial_sidebar_state": "collapsed",

    # ── Branding ─────────────────────────────────────────────────────
    "app_name":              "HR Ops",
    "logo_initials":         "HR",

    # ── Topbar ───────────────────────────────────────────────────────
    "topbar_title":          "HR Operations Platform",
    "topbar_subtitle":       "Enterprise Payroll & Workforce Management",

    # ── User defaults (replaced by auth layer in future) ─────────────
    "default_user_initials": "AD",
    "default_payroll_cycle": "May 2026",

    # ── Feature flags ─────────────────────────────────────────────────
    "features": {
        "notifications": True,
        "help_panel":    True,
        "dark_mode":     False,
        "audit_trail":   True,
    },
}
