"""
components/tables/status_table.py
───────────────────────────────────
Convenience wrapper — enterprise table pre-configured for status-heavy views
(e.g. payroll run status, validation results, review queues).

Returns pure HTML. All CSS in assets/css/tables.css.
"""

from __future__ import annotations

from components.tables.enterprise_table import (
    TableColumn,
    render_enterprise_table,
)


def render_status_table(
    rows: list[dict[str, str]],
    *,
    title: str | None = None,
    extra_columns: list[TableColumn | dict] | None = None,
    show_row_numbers: bool = True,
) -> str:
    """
    Render a status-focused table with standard columns:
    Name | Status | Updated | Actions

    Extra columns are inserted before the Actions column.

    Parameters
    ----------
    rows           : List of row dicts.  Expected keys:
                     name, status (badge format "type:text"), updated, actions.
    title          : Optional card heading.
    extra_columns  : Additional columns inserted between Updated and Actions.
    show_row_numbers: Prepend a # index column (default True).
    """
    base_cols: list[TableColumn] = [
        TableColumn(key="name",    label="Name",    cell_type="text"),
        TableColumn(key="status",  label="Status",  cell_type="badge",  width="140px", align="center"),
        TableColumn(key="updated", label="Updated", cell_type="date",   width="140px"),
    ]
    extras: list[TableColumn] = [
        TableColumn(**c) if isinstance(c, dict) else c
        for c in (extra_columns or [])
    ]
    action_col = TableColumn(key="actions", label="", cell_type="action", width="80px", align="center")

    columns = base_cols + extras + [action_col]

    return render_enterprise_table(
        columns,
        rows,
        title=title,
        show_row_numbers=show_row_numbers,
    )
