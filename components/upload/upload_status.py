"""
components/upload/upload_status.py
────────────────────────────────────
Reusable upload summary / validation status panel.

Shows counts of uploaded, validated, and failed files with a progress bar.
Returns pure HTML. All CSS in assets/css/upload.css + cards.css.
"""

from __future__ import annotations


def render_upload_status(
    total: int,
    validated: int,
    failed: int,
    *,
    title: str = "Upload Summary",
    show_progress: bool = True,
) -> str:
    """
    Render an upload status summary panel.

    Parameters
    ----------
    total      : Total number of files in the batch.
    validated  : Number that passed validation.
    failed     : Number that failed.
    title      : Panel heading.
    show_progress : Whether to render the progress bar.
    """
    pending = max(0, total - validated - failed)
    pct = int((validated / total) * 100) if total > 0 else 0

    progress_html = ""
    if show_progress:
        progress_html = f"""
<div class="upload-progress-track">
    <div class="upload-progress-fill upload-progress-success" style="width:{pct}%"></div>
</div>
<div class="upload-progress-label">{pct}% validated</div>
"""

    return f"""
<div class="enterprise-card upload-status-card">
    <div class="placeholder-title">{title}</div>
    <div class="upload-status-stats">
        <div class="upload-stat">
            <div class="upload-stat-value">{total}</div>
            <div class="upload-stat-label">Total Files</div>
        </div>
        <div class="upload-stat upload-stat-success">
            <div class="upload-stat-value">{validated}</div>
            <div class="upload-stat-label">Validated</div>
        </div>
        <div class="upload-stat upload-stat-warning">
            <div class="upload-stat-value">{pending}</div>
            <div class="upload-stat-label">Pending</div>
        </div>
        <div class="upload-stat upload-stat-danger">
            <div class="upload-stat-value">{failed}</div>
            <div class="upload-stat-label">Failed</div>
        </div>
    </div>
    {progress_html}
</div>
"""
