"""
core/business_logic/mpc_headcount/mpc_exporter.py
───────────────────────────────────────────────────
Excel export service for the MPC Head Count Runtime.

Renders the allocation pivot matrix into a corporate-styled
Excel workbook.

Sheet: "Head Count Matrix"

Styling
───────
- Header row:  Calibri 10pt Bold, dark blue (#1F4E78), light blue fill (#DDEBF7)
- Body rows:   Calibri 10pt, dark grey (#333333), alternating light fill (#F3F6FA)
- Grand Total: Calibri 10pt Bold, dark blue (#1F4E78), blue fill (#D6E4F7)
- Column A width: 52  (Cost Allocation Cost Center labels)
- Data col width: 22  (company values)
- Freeze panes at B2

No business logic lives here — pure DataFrame → bytes transform.
"""

from __future__ import annotations

from io import BytesIO

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from .constants import EXCEL_COLUMN_WIDTHS, EXCEL_FILLS, EXCEL_FONTS, EXCEL_SHEET_NAME, GRAND_TOTAL_LABEL
from .exceptions import MPCExportError


def build_excel(pivot_df: pd.DataFrame) -> bytes:
    """
    Render the pivot matrix into a corporate-styled Excel workbook.

    Parameters
    ----------
    pivot_df : pd.DataFrame
        Output of mpc_allocation_engine.build_allocation_pivot(),
        with "Cost Allocation Cost Center" as a plain column (not index).

    Returns
    -------
    bytes — .xlsx workbook ready for st.download_button()

    Raises
    ------
    MPCExportError
        If workbook construction fails for any reason.
    """
    try:
        # The exporter expects Cost Allocation Cost Center as the index
        indexed_df = pivot_df.set_index("Cost Allocation Cost Center")
        return _build_excel_from_indexed(indexed_df)
    except MPCExportError:
        raise
    except Exception as exc:
        raise MPCExportError(f"Excel export failed: {exc}") from exc


def _build_excel_from_indexed(pivot_df: pd.DataFrame) -> bytes:
    """
    Internal workbook renderer operating on an indexed pivot DataFrame.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = EXCEL_SHEET_NAME

    # ── Style objects ──────────────────────────────────────────────────────────
    thin = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"),  bottom=Side(style="thin"),
    )
    center_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left_align   = Alignment(horizontal="left",   vertical="center", wrap_text=True)

    header_font = Font(**EXCEL_FONTS["header"])
    body_font   = Font(**EXCEL_FONTS["body"])
    total_font  = Font(**EXCEL_FONTS["total"])

    def _fill(hex_color: str) -> PatternFill:
        return PatternFill(start_color=hex_color, end_color=hex_color, fill_type="solid")

    header_fill = _fill(EXCEL_FILLS["header"])
    alt_fill    = _fill(EXCEL_FILLS["alt_row"])
    total_fill  = _fill(EXCEL_FILLS["total"])

    columns = list(pivot_df.columns)  # includes "Grand Total"

    # ── Header row ─────────────────────────────────────────────────────────────
    cell = ws.cell(row=1, column=1, value="Cost Allocation Cost Center")
    cell.font      = header_font
    cell.fill      = header_fill
    cell.alignment = left_align
    cell.border    = thin

    for j, col_name in enumerate(columns, start=2):
        cell           = ws.cell(row=1, column=j, value=col_name)
        cell.font      = header_font
        cell.fill      = header_fill
        cell.alignment = center_align
        cell.border    = thin

    # ── Data rows ──────────────────────────────────────────────────────────────
    for i, (idx, row) in enumerate(pivot_df.iterrows()):
        r = i + 2
        is_total_row = str(idx).strip().lower() == GRAND_TOTAL_LABEL.lower()
        fill = total_fill if is_total_row else (alt_fill if i % 2 == 0 else None)

        idx_cell           = ws.cell(row=r, column=1, value=str(idx))
        idx_cell.font      = total_font if is_total_row else body_font
        idx_cell.alignment = left_align
        idx_cell.border    = thin
        if fill:
            idx_cell.fill = fill

        for j, col_name in enumerate(columns, start=2):
            val = row[col_name]
            if isinstance(val, float) and abs(val) < 1e-9:
                val = 0.0
            cell           = ws.cell(row=r, column=j, value=val)
            cell.font      = total_font if is_total_row else body_font
            cell.alignment = center_align
            cell.border    = thin
            if fill:
                cell.fill = fill

    # ── Column widths and freeze panes ─────────────────────────────────────────
    ws.column_dimensions["A"].width = EXCEL_COLUMN_WIDTHS["row_label"]
    for j in range(2, len(columns) + 2):
        ws.column_dimensions[
            ws.cell(row=1, column=j).column_letter
        ].width = EXCEL_COLUMN_WIDTHS["data_col"]

    ws.freeze_panes = "B2"

    # ── Serialise ──────────────────────────────────────────────────────────────
    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return output.read()
