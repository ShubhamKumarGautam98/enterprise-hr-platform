"""
components/upload/file_card.py
───────────────────────────────
Reusable uploaded-file card.

Shows file name, size, type icon, and optional remove/preview actions.
Returns pure HTML. All CSS in assets/css/upload.css.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class UploadedFile:
    name: str
    size: str              # e.g. "2.4 MB"
    file_type: str = ""    # e.g. "CSV", "XLSX"
    status: str = "ready"  # ready | processing | validated | error
    rows: int | None = None
    error_message: str = ""


_TYPE_ICONS = {
    "csv":  "📄",
    "xlsx": "📊",
    "xls":  "📊",
    "pdf":  "📕",
    "json": "📋",
    ""    : "📁",
}


def render_file_card(file: UploadedFile | dict) -> str:
    """Render a single uploaded-file card."""
    if isinstance(file, dict):
        file = UploadedFile(**file)

    icon = _TYPE_ICONS.get(file.file_type.lower(), "📁")
    rows_html = (
        f'<span class="file-card-meta-item">{file.rows:,} rows</span>'
        if file.rows is not None
        else ""
    )
    error_html = (
        f'<div class="file-card-error">{file.error_message}</div>'
        if file.error_message
        else ""
    )

    badge_map = {
        "ready":      ("neutral",  "Ready"),
        "processing": ("info",     "Processing"),
        "validated":  ("success",  "Validated"),
        "error":      ("danger",   "Error"),
    }
    badge_type, badge_text = badge_map.get(file.status, ("neutral", file.status))

    return f"""
<div class="file-card file-card-{file.status}">
    <div class="file-card-icon">{icon}</div>
    <div class="file-card-body">
        <div class="file-card-name">{file.name}</div>
        <div class="file-card-meta">
            <span class="file-card-meta-item">{file.size}</span>
            {f'<span class="file-card-meta-sep">·</span>' if file.file_type else ""}
            {f'<span class="file-card-meta-item">{file.file_type.upper()}</span>' if file.file_type else ""}
            {rows_html}
        </div>
        {error_html}
    </div>
    <div class="file-card-status">
        <span class="badge badge-{badge_type}">{badge_text}</span>
    </div>
</div>
"""


def render_file_card_list(files: list[UploadedFile | dict]) -> str:
    """Render a vertical list of uploaded-file cards."""
    if not files:
        return ""
    cards = "".join(render_file_card(f) for f in files)
    return f'<div class="file-card-list">{cards}</div>'
