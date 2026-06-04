"""
components/layout/section_header.py
─────────────────────────────────────
Reusable page/section header component.

Returns pure HTML. All CSS in assets/css/layout.css.
"""

from __future__ import annotations

# Default page icons keyed by common title keywords
_PAGE_ICONS: dict[str, str] = {
    "headcount":   "👥",
    "head count":  "👥",
    "variance":    "📊",
    "cost":        "💹",
    "edb":         "🏦",
    "banking":     "🏦",
    "input":       "✏️",
    "reconcili":   "🔍",
    "leave":       "🏖️",
    "transaction": "💳",
    "overview":    "📊",
    "payroll":     "💰",
    "employee":    "📋",
}

def _resolve_icon(title: str) -> str:
    """Return the best matching icon for a page title, or a generic fallback."""
    lower = title.lower()
    for keyword, icon in _PAGE_ICONS.items():
        if keyword in lower:
            return icon
    return "📄"


def render_page_header(
    title: str,
    subtitle: str = "",
    *,
    breadcrumbs: list[tuple[str, str]] | None = None,
    actions_html: str = "",
    icon: str = "",
) -> str:
    """
    Render the top-of-page hero heading block.

    Parameters
    ----------
    title       : Main page title.
    subtitle    : Supporting description line.
    breadcrumbs : Optional list of (label, nav_page_key) tuples.
                  Last item is the active crumb (no link).
    actions_html: Optional raw HTML rendered on the right side (e.g. buttons).
    icon        : Optional override emoji/icon. Auto-resolved if not provided.
    """
    # ── Breadcrumb (left-aligned) ────────────────────────────────────
    breadcrumb_html = ""
    if breadcrumbs:
        crumbs = []
        for i, (label, page_key) in enumerate(breadcrumbs):
            if i == len(breadcrumbs) - 1:
                crumbs.append(f'<span class="breadcrumb-active">{label}</span>')
            else:
                nav_js = (
                    f"var u=new URL(window.parent.location.href);"
                    f"u.searchParams.set('nav_page','{page_key}');"
                    f"window.parent.history.pushState({{}},'',u.toString());"
                    f"window.parent.location.reload();"
                )
                crumbs.append(
                    f'<span class="breadcrumb-link" onclick="{nav_js}" style="cursor:pointer">{label}</span>'
                )
                crumbs.append('<span class="breadcrumb-sep">›</span>')
        breadcrumb_html = f'<div class="breadcrumb">{"".join(crumbs)}</div>'

    # ── Icon ─────────────────────────────────────────────────────────
    page_icon = icon or _resolve_icon(title)

    # ── Subtitle ─────────────────────────────────────────────────────
    subtitle_html = (
        f'<div class="page-subtitle">{subtitle}</div>' if subtitle else ""
    )

    # ── Actions (right-aligned, above hero if provided) ──────────────
    actions_wrapper = (
        f'<div class="page-header-actions">{actions_html}</div>'
        if actions_html
        else ""
    )

    return f"""
<div class="page-hero">
    {breadcrumb_html}
    {actions_wrapper}
    <div class="page-hero-content">
        <div class="page-hero-icon">{page_icon}</div>
        <div class="page-title">{title}</div>
        <div class="page-title-divider"></div>
        {subtitle_html}
    </div>
</div>
"""


def render_section_header(
    title: str,
    subtitle: str = "",
    *,
    actions_html: str = "",
) -> str:
    """
    Render an in-page section divider with optional action buttons.

    Lighter-weight than the full page header — used inside cards or sections.
    """
    subtitle_html = (
        f'<div class="section-header-subtitle">{subtitle}</div>' if subtitle else ""
    )
    actions_html_block = (
        f'<div class="section-header-actions">{actions_html}</div>'
        if actions_html
        else ""
    )

    return f"""
<div class="section-header">
    <div class="section-header-text">
        <div class="section-header-title">{title}</div>
        {subtitle_html}
    </div>
    {actions_html_block}
</div>
"""