"""
components/tables/enterprise_table.py
───────────────────────────────────────
Reusable enterprise data table component.

Supports: status pills, action columns, summary rows, enterprise spacing.
Returns pure HTML. All CSS in assets/css/tables.css.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class TableColumn:
    key: str
    label: str
    width: str = ""           # e.g. "120px" or "20%"
    align: str = "left"       # left | center | right
    cell_type: str = "text"   # text | badge | action | number | date


@dataclass
class TableSummaryRow:
    """Optional footer summary row."""
    cells: dict[str, str] = field(default_factory=dict)
    label: str = "Total"


def _render_cell(value: str, col: TableColumn) -> str:
    if col.cell_type == "badge":
        # value format: "success:Active" or just "Active" (defaults neutral)
        if ":" in value:
            badge_type, badge_text = value.split(":", 1)
        else:
            badge_type, badge_text = "neutral", value
        return f'<td class="table-cell table-cell-{col.align}"><span class="badge badge-{badge_type}">{badge_text}</span></td>'

    if col.cell_type == "action":
        # value is raw HTML (buttons/links)
        return f'<td class="table-cell table-cell-actions">{value}</td>'

    if col.cell_type == "number":
        return f'<td class="table-cell table-cell-right table-cell-number">{value}</td>'

    return f'<td class="table-cell table-cell-{col.align}">{value}</td>'


def render_enterprise_table(
    columns: list[TableColumn | dict],
    rows: list[dict[str, str]],
    *,
    title: str | None = None,
    summary_row: TableSummaryRow | dict | None = None,
    empty_message: str = "No records found.",
    show_row_numbers: bool = False,
) -> str:
    """
    Render a full enterprise data table.

    Parameters
    ----------
    columns        : Ordered column definitions.
    rows           : List of dicts mapping column key → cell value.
    title          : Optional card heading.
    summary_row    : Optional footer totals row.
    empty_message  : Text shown when rows is empty.
    show_row_numbers: Prepend a # column.
    """
    cols: list[TableColumn] = [
        TableColumn(**c) if isinstance(c, dict) else c for c in columns
    ]
    if isinstance(summary_row, dict):
        summary_row = TableSummaryRow(**summary_row)

    title_html = f'<div class="placeholder-title">{title}</div>' if title else ""

    # Header
    header_cells = "".join(
        f'<th class="table-header table-cell-{col.align}" style="{f"width:{col.width}" if col.width else ""}">{col.label}</th>'
        for col in cols
    )
    if show_row_numbers:
        header_cells = '<th class="table-header table-cell-center" style="width:48px">#</th>' + header_cells

    # Body
    if not rows:
        colspan = len(cols) + (1 if show_row_numbers else 0)
        body_html = f'<tr><td colspan="{colspan}" class="table-empty-state">{empty_message}</td></tr>'
    else:
        body_rows = []
        for idx, row in enumerate(rows, start=1):
            cells = "".join(_render_cell(row.get(col.key, ""), col) for col in cols)
            if show_row_numbers:
                cells = f'<td class="table-cell table-cell-center table-row-num">{idx}</td>' + cells
            body_rows.append(f'<tr class="table-row">{cells}</tr>')
        body_html = "".join(body_rows)

    # Summary row
    summary_html = ""
    if summary_row:
        summary_cells = "".join(
            f'<td class="table-cell table-summary-cell table-cell-{col.align}">{summary_row.cells.get(col.key, "")}</td>'
            for col in cols
        )
        if show_row_numbers:
            summary_cells = f'<td class="table-cell table-summary-cell">{summary_row.label}</td>' + summary_cells
        summary_html = f'<tfoot><tr class="table-summary-row">{summary_cells}</tr></tfoot>'

    return f"""
<div class="enterprise-card enterprise-table-card">
    {title_html}
    <div class="enterprise-table-wrapper">
        <table class="enterprise-table">
            <thead><tr>{header_cells}</tr></thead>
            <tbody>{body_html}</tbody>
            {summary_html}
        </table>
    </div>
</div>
"""
