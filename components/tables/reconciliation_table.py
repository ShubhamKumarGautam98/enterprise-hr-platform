"""
components/tables/reconciliation_table.py
──────────────────────────────────────────
Enterprise table pre-configured for reconciliation and variance views.

Shows expected vs actual values with a computed variance column and
colour-coded discrepancy indicators.

Returns pure HTML. All CSS in assets/css/tables.css.
"""

from __future__ import annotations

from components.tables.enterprise_table import (
    TableColumn,
    TableSummaryRow,
    render_enterprise_table,
)


def render_reconciliation_table(
    rows: list[dict[str, str]],
    *,
    title: str | None = None,
    summary_row: TableSummaryRow | dict | None = None,
    label_column_name: str = "Item",
) -> str:
    """
    Render a reconciliation variance table.

    Expected row dict keys:
        label    : item name
        expected : expected value string
        actual   : actual value string
        variance : pre-formatted variance string (positive/negative)
        status   : badge format "type:text" (e.g. "danger:Mismatch")
        notes    : free-text annotation

    Parameters
    ----------
    rows               : List of reconciliation row dicts.
    title              : Optional card heading.
    summary_row        : Optional footer totals row.
    label_column_name  : Header text for the label column (default "Item").
    """
    columns: list[TableColumn] = [
        TableColumn(key="label",    label=label_column_name, cell_type="text"),
        TableColumn(key="expected", label="Expected",        cell_type="number", width="140px"),
        TableColumn(key="actual",   label="Actual",          cell_type="number", width="140px"),
        TableColumn(key="variance", label="Variance",        cell_type="number", width="120px"),
        TableColumn(key="status",   label="Status",          cell_type="badge",  width="140px", align="center"),
        TableColumn(key="notes",    label="Notes",           cell_type="text",   width="200px"),
    ]

    return render_enterprise_table(
        columns,
        rows,
        title=title,
        summary_row=summary_row,
        show_row_numbers=True,
    )
