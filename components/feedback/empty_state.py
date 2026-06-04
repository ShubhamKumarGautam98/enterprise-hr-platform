"""
components/feedback/empty_state.py
────────────────────────────────────
Reusable empty state component.

Used when a list, table, or workspace has no content yet.
Returns pure HTML. All CSS in assets/css/feedback.css.
"""

from __future__ import annotations


def render_empty_state(
    title: str,
    description: str = "",
    *,
    icon: str = "○",
    action_label: str | None = None,
    action_nav_page: str | None = None,
    size: str = "medium",   # small | medium | large
) -> str:
    """
    Render a centred empty state block.

    Parameters
    ----------
    title           : Primary empty-state heading.
    description     : Supporting text.
    icon            : Large decorative icon/emoji.
    action_label    : Optional CTA button text.
    action_nav_page : Page key to navigate to on CTA click.
    size            : Controls padding: small | medium | large.
    """
    desc_html = (
        f'<div class="empty-state-description">{description}</div>'
        if description
        else ""
    )

    action_html = ""
    if action_label:
        if action_nav_page:
            action_html = f"""
<button
    class="action-btn action-btn-primary"
    onclick="var u=new URL(window.parent.location.href);
             u.searchParams.set('nav_page','{action_nav_page}');
             window.parent.history.pushState({{}}, '', u.toString());
             window.parent.location.reload();"
>{action_label}</button>
"""
        else:
            action_html = f'<button class="action-btn action-btn-primary">{action_label}</button>'

    return f"""
<div class="empty-state empty-state-{size}">
    <div class="empty-state-icon">{icon}</div>
    <div class="empty-state-title">{title}</div>
    {desc_html}
    {action_html}
</div>
"""
