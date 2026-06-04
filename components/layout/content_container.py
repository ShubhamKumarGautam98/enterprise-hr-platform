"""
components/layout/content_container.py
────────────────────────────────────────
Reusable enterprise content container.

A titled card wrapper with consistent radius, shadow, padding, and optional
header actions — used wherever a logical section needs visual containment.

Returns pure HTML. All CSS in assets/css/layout.css + cards.css.
"""

from __future__ import annotations


def render_content_container(
    body_html: str,
    *,
    title: str | None = None,
    subtitle: str | None = None,
    actions_html: str = "",
    size: str = "auto",        # auto | small | medium | large
    flush: bool = False,       # remove padding from body
) -> str:
    """
    Wrap content in an enterprise card container.

    Parameters
    ----------
    body_html    : HTML content rendered inside the container body.
    title        : Optional card title.
    subtitle     : Optional card sub-heading.
    actions_html : Optional HTML rendered top-right (action buttons, badges).
    size         : auto (default) | small | medium | large — adds a fixed height class.
    flush        : If True, body padding is removed (useful for tables/charts).
    """
    header_html = ""
    if title or actions_html:
        subtitle_part = (
            f'<div class="container-subtitle">{subtitle}</div>' if subtitle else ""
        )
        title_part = (
            f'<div class="container-title">{title}</div>'
            f'{subtitle_part}'
            if title
            else ""
        )
        actions_part = (
            f'<div class="container-actions">{actions_html}</div>'
            if actions_html
            else ""
        )
        header_html = f"""
<div class="container-header">
    <div class="container-title-block">{title_part}</div>
    {actions_part}
</div>
"""

    size_class = f"container-size-{size}" if size != "auto" else ""
    flush_class = "container-body-flush" if flush else ""

    return f"""
<div class="enterprise-card content-container {size_class}">
    {header_html}
    <div class="container-body {flush_class}">
        {body_html}
    </div>
</div>
"""


def render_placeholder_container(
    title: str,
    placeholder_text: str = "",
    *,
    size: str = "medium",
    actions_html: str = "",
) -> str:
    """
    Render a titled container with a dashed placeholder body.
    Convenience wrapper for in-progress page sections.
    """
    size_map = {
        "small":  "placeholder-small",
        "medium": "placeholder-medium",
        "large":  "placeholder-large",
    }
    height_class = size_map.get(size, "placeholder-medium")
    placeholder_body = (
        f'<div class="placeholder-box {height_class}">'
        f'{placeholder_text or title}'
        f'</div>'
    )
    return render_content_container(
        placeholder_body,
        title=title,
        actions_html=actions_html,
    )
