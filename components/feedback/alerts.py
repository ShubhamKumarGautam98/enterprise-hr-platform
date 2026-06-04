"""
components/feedback/alerts.py
──────────────────────────────
Reusable alert / banner components.

Types: success | warning | danger | info
Returns pure HTML. All CSS in assets/css/feedback.css.
"""

from __future__ import annotations


_TYPE_ICONS = {
    "success": "✓",
    "warning": "⚠",
    "danger":  "✕",
    "info":    "ℹ",
}


def render_alert(
    message: str,
    alert_type: str = "info",
    *,
    title: str | None = None,
    dismissible: bool = False,
    alert_id: str = "",
) -> str:
    """
    Render an inline alert banner.

    Parameters
    ----------
    message     : Alert body text (may contain HTML).
    alert_type  : success | warning | danger | info.
    title       : Optional bold heading before the message.
    dismissible : Adds an × close button.
    alert_id    : HTML id attribute (needed for dismiss JS).
    """
    icon = _TYPE_ICONS.get(alert_type, "ℹ")
    title_html = f'<strong>{title}:</strong> ' if title else ""
    id_attr = f'id="{alert_id}"' if alert_id else ""

    dismiss_html = ""
    if dismissible and alert_id:
        dismiss_html = f"""
<button
    class="alert-dismiss"
    onclick="document.getElementById('{alert_id}').style.display='none'"
>×</button>
"""

    return f"""
<div class="alert alert-{alert_type}" {id_attr}>
    <span class="alert-icon">{icon}</span>
    <div class="alert-body">{title_html}{message}</div>
    {dismiss_html}
</div>
"""


def render_alert_stack(alerts: list[dict]) -> str:
    """
    Render a vertical stack of alert banners from a list of config dicts.

    Each dict supports the same kwargs as render_alert().
    """
    return "".join(render_alert(**a) for a in alerts)
