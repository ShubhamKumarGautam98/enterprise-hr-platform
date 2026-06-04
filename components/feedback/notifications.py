"""
components/feedback/notifications.py
──────────────────────────────────────
Reusable notification feed / activity-feed cards.

Returns pure HTML. All CSS in assets/css/feedback.css + cards.css.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class NotificationItem:
    message: str
    timestamp: str
    category: str = "info"    # success | warning | danger | info | neutral
    actor: str = ""
    read: bool = False


def render_notification_item(item: NotificationItem | dict) -> str:
    """Render a single notification row."""
    if isinstance(item, dict):
        item = NotificationItem(**item)

    unread_dot = (
        '<span class="notif-unread-dot"></span>' if not item.read else ""
    )
    actor_html = (
        f'<span class="notif-actor">{item.actor}</span> ' if item.actor else ""
    )

    return f"""
<div class="notif-item notif-item-{item.category} {'notif-unread' if not item.read else ''}">
    <div class="notif-indicator notif-indicator-{item.category}"></div>
    <div class="notif-body">
        <div class="notif-message">{actor_html}{item.message}</div>
        <div class="notif-timestamp">{item.timestamp}</div>
    </div>
    {unread_dot}
</div>
"""


def render_notification_feed(
    items: list[NotificationItem | dict],
    *,
    title: str = "Activity & Alerts",
    max_items: int | None = None,
) -> str:
    """
    Render a notification/activity feed card.

    Parameters
    ----------
    items    : List of notification items.
    title    : Card heading.
    max_items: Truncate feed to this many items if set.
    """
    if max_items is not None:
        items = items[:max_items]

    if not items:
        rows_html = '<div class="notif-empty">No notifications.</div>'
    else:
        rows_html = "".join(
            render_notification_item(item) for item in items
        )

    return f"""
<div class="enterprise-card notif-feed-card">
    <div class="placeholder-title">{title}</div>
    <div class="notif-feed-list">
        {rows_html}
    </div>
</div>
"""
