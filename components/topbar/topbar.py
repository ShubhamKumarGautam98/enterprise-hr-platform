"""
components/topbar/topbar.py
────────────────────────────
Enterprise topbar renderer — 3-zone layout.

LEFT   : Brand block (icon + title + subtitle)
CENTER : Payroll cycle selector
RIGHT  : Notifications · Help · Profile

Reads all display values from app_config and session_manager.
No hardcoded strings — CSS from assets/css/topbar.css.
"""

from core.config.app_config import APP_CONFIG
from core.state.session_manager import get_payroll_cycle


def get_topbar_html() -> str:
    cfg      = APP_CONFIG
    title    = cfg["topbar_title"]
    subtitle = cfg["topbar_subtitle"]
    cycle    = get_payroll_cycle()
    initials = cfg["default_user_initials"]

    show_notifications = cfg["features"].get("notifications", True)
    show_help          = cfg["features"].get("help_panel", True)

    # ── Notification button ──────────────────────────────────────────
    notif_html = ""
    if show_notifications:
        notif_html = """
        <div class="action-btn" title="Notifications">
            🔔
            <span class="notif-badge">3</span>
        </div>"""

    # ── Help button ──────────────────────────────────────────────────
    help_html = ""
    if show_help:
        help_html = """
        <div class="action-btn" title="Help Center">
            ❔
        </div>"""

    return f"""
<div class="enterprise-topbar">

    <!-- LEFT: Brand -->
    <div class="topbar-brand">
        <div class="brand-icon">{initials}</div>
        <div class="brand-text">
            <div class="brand-title">{title}</div>
            <div class="brand-subtitle">{subtitle}</div>
        </div>
    </div>

    <!-- CENTER: Cycle selector -->
    <div class="topbar-center">
        <div class="cycle-selector" title="Switch payroll cycle">
            <span class="cycle-icon">📅</span>
            <span>{cycle} Payroll Cycle</span>
            <span class="cycle-chevron">▼</span>
        </div>
    </div>

    <!-- RIGHT: Actions -->
    <div class="topbar-actions">
        {notif_html}
        {help_html}
        <div class="profile-menu" title="User profile">
            <div class="avatar">{initials}</div>
            <span class="profile-chevron">▼</span>
        </div>
    </div>

</div>
"""