"""
components/upload/upload_zone.py
─────────────────────────────────
Reusable drag-and-drop upload zone component.

States: idle | dragover | uploading | success | error
Returns pure HTML + inline JS event wiring. All CSS in assets/css/upload.css.
"""

from __future__ import annotations


def render_upload_zone(
    zone_id: str,
    *,
    accept: str = ".csv,.xlsx,.xls",
    label: str = "Drop files here or click to upload",
    sublabel: str | None = None,
    icon: str = "⬆",
    state: str = "idle",   # idle | success | error
    nav_page: str | None = None,
) -> str:
    """
    Render a drag-and-drop upload zone.

    Parameters
    ----------
    zone_id  : Unique HTML id for this upload zone (required for JS wiring).
    accept   : File type filter shown in label and used for input[accept].
    label    : Primary instruction text.
    sublabel : Secondary hint text (e.g. "Max 50 MB").
    icon     : Upload icon character or SVG.
    state    : Visual state: idle | success | error.
    nav_page : If set, successful upload navigates to this page key.
    """
    sublabel_html = (
        f'<div class="upload-zone-sublabel">{sublabel}</div>' if sublabel else ""
    )

    nav_attr = f'data-nav-page="{nav_page}"' if nav_page else ""

    return f"""
<div
    id="{zone_id}"
    class="upload-zone upload-zone-{state}"
    data-zone-id="{zone_id}"
    {nav_attr}
    onclick="document.getElementById('{zone_id}-input').click()"
    ondragover="event.preventDefault(); this.classList.add('upload-zone-dragover')"
    ondragleave="this.classList.remove('upload-zone-dragover')"
    ondrop="handleUploadDrop(event, '{zone_id}')"
>
    <input
        id="{zone_id}-input"
        type="file"
        accept="{accept}"
        style="display:none"
        onchange="handleUploadChange(event, '{zone_id}')"
    />
    <div class="upload-zone-icon">{icon}</div>
    <div class="upload-zone-label">{label}</div>
    {sublabel_html}
    <div class="upload-zone-accept">{accept}</div>
</div>
"""


_UPLOAD_JS = """
<script>
function handleUploadDrop(event, zoneId) {
    event.preventDefault();
    var zone = document.getElementById(zoneId);
    zone.classList.remove('upload-zone-dragover');
    var files = event.dataTransfer.files;
    if (files.length > 0) {
        _processUploadFiles(zoneId, files);
    }
}

function handleUploadChange(event, zoneId) {
    var files = event.target.files;
    if (files.length > 0) {
        _processUploadFiles(zoneId, files);
    }
}

function _processUploadFiles(zoneId, files) {
    var zone = document.getElementById(zoneId);
    zone.classList.add('upload-zone-uploading');
    // Visual feedback — actual upload handled by Streamlit
    setTimeout(function() {
        zone.classList.remove('upload-zone-uploading');
        zone.classList.add('upload-zone-success');
        var navPage = zone.getAttribute('data-nav-page');
        if (navPage) {
            var url = new URL(window.parent.location.href);
            url.searchParams.set('nav_page', navPage);
            window.parent.history.pushState({}, '', url.toString());
            window.parent.location.reload();
        }
    }, 800);
}
</script>
"""


def get_upload_js() -> str:
    """Return the upload JS block — include once per page."""
    return _UPLOAD_JS
