"""
components/workflow/approval_notes_panel.py
────────────────────────────────────────────
Approval notes panel.

Renders the list of approval notes from an ApprovalRecord.
Displays an ordered timeline of notes with empty state handling.

Design rules
────────────
1. Presentation only — no business logic, no state mutations.
2. Accepts a plain serialized dict (ApprovalRecord.to_dict()).
3. Handles empty dict and empty notes list gracefully.
4. All formatting follows the enterprise UI design system.
5. No imports from runtime or orchestration layers.
"""

from __future__ import annotations


# ════════════════════════════════════════════════════════════════════
# MAIN RENDERER
# ════════════════════════════════════════════════════════════════════

def render_approval_notes_panel(
    approval_record: dict,
    *,
    show_header: bool = True,
) -> str:
    """
    Render the approval notes timeline panel.

    Displays an ordered list of approval notes with a sequential index.
    Shows an empty state when no notes are present.

    Parameters
    ----------
    approval_record : Serialized ApprovalRecord dict from
                      ApprovalRecord.to_dict() or
                      RuntimeController.get_approval_record().
                      Accepts an empty dict gracefully.
    show_header     : Whether to render the panel section header.

    Returns
    -------
    Pure HTML string. CSS lives in assets/css/workflow.css.
    """
    notes: list[str] = []
    if approval_record:
        notes = approval_record.get("approval_notes", []) or []

    # ── Header ────────────────────────────────────────────────────
    header_html = ""
    if show_header:
        header_html = """
<div class="approval-notes-header">
    <span class="approval-notes-title">Approval Notes</span>
</div>
"""

    # ── Notes list ────────────────────────────────────────────────
    if not notes:
        notes_body = """
<div class="approval-notes-empty">
    <span class="approval-notes-empty-icon">📋</span>
    <span class="approval-notes-empty-text">No approval notes yet.</span>
</div>
"""
    else:
        items_html = "".join(
            f"""
<div class="approval-note-item">
    <span class="approval-note-index">{i + 1}</span>
    <span class="approval-note-text">{note}</span>
</div>
"""
            for i, note in enumerate(notes)
        )
        notes_body = f'<div class="approval-notes-list">{items_html}</div>'

    return f"""
<div class="enterprise-card approval-notes-panel">
    {header_html}
    <div class="approval-notes-body">
        {notes_body}
    </div>
</div>
"""
