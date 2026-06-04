"""
components/cards/metric_card.py
────────────────────────────────
Reusable metric card — for secondary stats, percentages, and progress indicators.

Returns pure HTML. All CSS in assets/css/cards.css.
"""

from __future__ import annotations


def render_metric_card(
    title: str,
    value: str,
    *,
    percentage: float | None = None,
    description: str | None = None,
    status: str = "neutral",
    icon: str | None = None,
) -> str:
    """
    Render a metric card with optional progress bar.

    Parameters
    ----------
    title       : Metric label.
    value       : Primary value string.
    percentage  : 0–100 float; renders a progress bar if provided.
    description : Optional supporting text below value.
    status      : success | warning | danger | info | neutral — drives progress bar color.
    icon        : Optional icon string.
    """
    icon_html = f'<div class="metric-icon">{icon}</div>' if icon else ""

    progress_html = ""
    if percentage is not None:
        pct = max(0.0, min(100.0, percentage))
        progress_html = f"""
<div class="metric-progress-track">
    <div class="metric-progress-fill metric-progress-{status}" style="width:{pct:.1f}%"></div>
</div>
<div class="metric-progress-label">{pct:.0f}%</div>
"""

    desc_html = (
        f'<div class="metric-description">{description}</div>' if description else ""
    )

    return f"""
<div class="enterprise-card metric-card">
    <div class="metric-card-header">
        {icon_html}
        <div class="kpi-label">{title}</div>
    </div>
    <div class="kpi-value">{value}</div>
    {progress_html}
    {desc_html}
</div>
"""
