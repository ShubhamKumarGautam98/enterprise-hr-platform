"""
components/layout/split_layout.py
───────────────────────────────────
Reusable split-column layout primitives.

Wraps content into the standard two-column and three-column grid containers.
Returns pure HTML. All CSS in assets/css/layout.css.
"""

from __future__ import annotations


def render_two_column(
    left_html: str,
    right_html: str,
    *,
    ratio: str = "2-1",   # "2-1" | "1-1" | "1-2" | "3-1" | "1-3"
) -> str:
    """
    Render content in a two-column grid.

    Parameters
    ----------
    left_html  : HTML for the left column.
    right_html : HTML for the right column.
    ratio      : Column-width ratio class suffix.
    """
    return f"""
<div class="two-column-grid two-column-{ratio}">
    <div class="two-column-left">{left_html}</div>
    <div class="two-column-right">{right_html}</div>
</div>
"""


def render_three_column(
    col1_html: str,
    col2_html: str,
    col3_html: str,
) -> str:
    """Render content in an equal three-column grid."""
    return f"""
<div class="three-column-grid">
    <div>{col1_html}</div>
    <div>{col2_html}</div>
    <div>{col3_html}</div>
</div>
"""


def render_action_bar(
    left_html: str = "",
    right_html: str = "",
    *,
    sticky: bool = False,
) -> str:
    """
    Render a horizontal action bar with left and right slots.

    Parameters
    ----------
    left_html  : HTML for the left side (labels, counts, filters).
    right_html : HTML for the right side (action buttons).
    sticky     : If True, adds a sticky-top class.
    """
    sticky_class = "action-bar-sticky" if sticky else ""
    return f"""
<div class="action-bar {sticky_class}">
    <div class="action-bar-left">{left_html}</div>
    <div class="action-bar-right">{right_html}</div>
</div>
"""
