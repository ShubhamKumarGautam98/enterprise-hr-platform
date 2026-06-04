"""
components/cards/kpi_card.py
─────────────────────────────
Reusable KPI card component.

Renders a single KPI metric card with title, value, delta, icon, and trend.
Returns pure HTML — no inline styles.
All visual styling lives in assets/css/cards.css.
"""

from __future__ import annotations


def render_kpi_card(
    title: str,
    value: str,
    *,
    delta: str | None = None,
    delta_positive: bool | None = None,
    icon: str | None = None,
    badge_label: str | None = None,
    badge_type: str = "neutral",
    subtitle: str | None = None,
) -> str:
    """
    Render a single KPI card.

    Parameters
    ----------
    title            : Metric label shown above the value.
    value            : Primary metric value (e.g. "12,540").
    delta            : Optional change string (e.g. "+3.2%").
    delta_positive   : True → green, False → red, None → no delta shown.
    icon             : Optional emoji or SVG string shown top-right.
    badge_label      : Optional status badge text.
    badge_type       : One of success | warning | danger | info | neutral.
    subtitle         : Optional small text below the value.
    """
    icon_html = f'<div class="kpi-icon">{icon}</div>' if icon else ""
    badge_html = (
        f'<span class="badge badge-{badge_type}">{badge_label}</span>'
        if badge_label
        else ""
    )

    delta_html = ""
    if delta is not None and delta_positive is not None:
        direction = "positive" if delta_positive else "negative"
        arrow = "↑" if delta_positive else "↓"
        delta_html = f'<div class="kpi-delta {direction}">{arrow} {delta}</div>'

    subtitle_html = (
        f'<div class="kpi-subtitle">{subtitle}</div>' if subtitle else ""
    )

    return f"""
<div class="enterprise-card kpi-card">
    <div class="kpi-card-header">
        <div class="kpi-label">{title}</div>
        {icon_html}
    </div>
    <div class="kpi-value">{value}</div>
    {delta_html}
    {subtitle_html}
    {badge_html}
</div>
"""


def render_kpi_grid(cards: list[dict]) -> str:
    """
    Render a responsive KPI grid.
    """

    cards_html = "".join(
        render_kpi_card(**card)
        for card in cards
    )

    return f"""
<div class="kpi-grid">
    {cards_html}
</div>
"""
