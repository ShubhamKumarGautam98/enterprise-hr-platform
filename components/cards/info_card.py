"""
components/cards/info_card.py
──────────────────────────────
Reusable info/detail card — for descriptive panels, summaries, and highlights.

Returns pure HTML. All CSS in assets/css/cards.css.
"""

from __future__ import annotations


def render_info_card(
    title: str,
    body: str,
    *,
    subtitle: str | None = None,
    action_label: str | None = None,
    action_href: str = "#",
    badge_label: str | None = None,
    badge_type: str = "info",
    icon: str | None = None,
) -> str:
    """
    Render a descriptive info card.

    Parameters
    ----------
    title        : Card heading.
    body         : Main body HTML/text content.
    subtitle     : Optional sub-heading.
    action_label : Optional CTA link text.
    action_href  : Link target for the CTA.
    badge_label  : Optional status badge.
    badge_type   : success | warning | danger | info | neutral.
    icon         : Optional leading icon.
    """
    icon_html = f'<div class="info-card-icon">{icon}</div>' if icon else ""
    subtitle_html = f'<div class="info-card-subtitle">{subtitle}</div>' if subtitle else ""
    badge_html = (
        f'<span class="badge badge-{badge_type}">{badge_label}</span>' if badge_label else ""
    )
    action_html = (
        f'<a class="info-card-action" href="{action_href}">{action_label} →</a>'
        if action_label
        else ""
    )

    return f"""
<div class="enterprise-card info-card">
    <div class="info-card-header">
        {icon_html}
        <div class="info-card-titles">
            <div class="placeholder-title">{title}</div>
            {subtitle_html}
        </div>
        {badge_html}
    </div>
    <div class="info-card-body">{body}</div>
    {action_html}
</div>
"""
