"""
headcount_exporter.py
─────────────────────
Generates a styled, enterprise-quality Excel workbook from headcount data.

Sheets produced:
1. Summary
2. Employee Detail
3. Missing Mapping
4. Analytics

Styling:
- Professional header row (dark background, white bold text)
- Alternating row shading on data sheets
- Auto-sized columns
- Freeze panes on header row
- AutoFilter on tabular sheets
- Named, ordered sheets
"""

from __future__ import annotations

import io
import logging
from typing import Dict, List

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .constants import (
    SHEET_ANALYTICS,
    SHEET_EMPLOYEE_DETAIL,
    SHEET_MISSING_MAPPING,
    SHEET_SUMMARY,
)
from .exceptions import HeadcountExportError
from .models import HeadcountExportResult, HeadcountMetrics

logger = logging.getLogger(__name__)

# ── Colour palette ─────────────────────────────────────────────────────────────
HEADER_FILL = PatternFill("solid", fgColor="1F3864")   # dark navy
ALT_ROW_FILL = PatternFill("solid", fgColor="EBF0FA")  # light blue-grey
MISSING_FILL = PatternFill("solid", fgColor="FFF2CC")  # soft amber
SUMMARY_LABEL_FILL = PatternFill("solid", fgColor="2E75B6")  # medium blue
ANALYTICS_SECTION_FILL = PatternFill("solid", fgColor="2E75B6")

HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
LABEL_FONT = Font(bold=True, color="FFFFFF", size=11)
SECTION_FONT = Font(bold=True, color="FFFFFF", size=10)
BOLD_FONT = Font(bold=True, size=10)
NORMAL_FONT = Font(size=10)

THIN_BORDER_SIDE = Side(style="thin", color="B8CCE4")
CELL_BORDER = Border(
    left=THIN_BORDER_SIDE,
    right=THIN_BORDER_SIDE,
    bottom=THIN_BORDER_SIDE,
)


# ── Low-level helpers ─────────────────────────────────────────────────────────


def _write_header_row(ws, headers: List[str], row: int = 1) -> None:
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=row, column=col_idx, value=header)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=False)
        cell.border = CELL_BORDER


def _write_data_rows(
    ws,
    df: pd.DataFrame,
    start_row: int = 2,
    alt_fill: bool = True,
    missing_fill_col: str | None = None,
) -> None:
    for r_idx, (_, row) in enumerate(df.iterrows()):
        excel_row = start_row + r_idx
        is_alt = r_idx % 2 == 1
        for c_idx, value in enumerate(row, start=1):
            val = None if (isinstance(value, float) and pd.isna(value)) else value
            cell = ws.cell(row=excel_row, column=c_idx, value=val)
            cell.font = NORMAL_FONT
            cell.alignment = Alignment(vertical="center")
            cell.border = CELL_BORDER
            if alt_fill and is_alt:
                cell.fill = ALT_ROW_FILL


def _auto_size_columns(ws, min_width: int = 12, max_width: int = 50) -> None:
    for col_cells in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col_cells[0].column)
        for cell in col_cells:
            try:
                cell_len = len(str(cell.value)) if cell.value is not None else 0
                max_len = max(max_len, cell_len)
            except Exception:  # noqa: BLE001
                pass
        ws.column_dimensions[col_letter].width = max(min_width, min(max_len + 4, max_width))


def _apply_autofilter(ws, headers: List[str]) -> None:
    last_col = get_column_letter(len(headers))
    ws.auto_filter.ref = f"A1:{last_col}1"


def _freeze_header(ws) -> None:
    ws.freeze_panes = "A2"


# ── Sheet builders ─────────────────────────────────────────────────────────────


def _build_summary_sheet(ws, metrics: HeadcountMetrics) -> None:
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 22
    ws.column_dimensions["C"].width = 40

    title_cell = ws.cell(row=1, column=1, value="Payroll Headcount — Summary Report")
    title_cell.font = Font(bold=True, size=14, color="1F3864")
    title_cell.alignment = Alignment(horizontal="left")
    ws.merge_cells("A1:C1")
    ws.row_dimensions[1].height = 28

    ws.cell(row=2, column=1, value="")

    kpi_data = [
        ("Total Employees", metrics.total_employees, "Records from Payroll Report"),
        ("Employees Mapped", metrics.employees_mapped, "Matched to Operating Group via MPC"),
        ("Missing Org Group", metrics.missing_org_group, "No MPC match — Unassigned"),
        ("Mapping Percentage", f"{metrics.mapping_percentage:.1f}%", "% of payroll successfully mapped"),
        ("Total Headcount", metrics.total_headcount, "Verified headcount total"),
    ]

    header_row = 3
    for c, h in enumerate(["Metric", "Value", "Description"], start=1):
        cell = ws.cell(row=header_row, column=c, value=h)
        cell.fill = SUMMARY_LABEL_FILL
        cell.font = LABEL_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = CELL_BORDER
    ws.row_dimensions[header_row].height = 20

    for r_idx, (label, value, desc) in enumerate(kpi_data):
        r = header_row + 1 + r_idx
        is_alt = r_idx % 2 == 1
        for c, val in enumerate([label, value, desc], start=1):
            cell = ws.cell(row=r, column=c, value=val)
            cell.font = BOLD_FONT if c == 1 else NORMAL_FONT
            cell.alignment = Alignment(vertical="center", horizontal="center" if c == 2 else "left")
            cell.border = CELL_BORDER
            if is_alt:
                cell.fill = ALT_ROW_FILL
        ws.row_dimensions[r].height = 18

    # Operating group breakdown
    og_start = header_row + len(kpi_data) + 3
    og_title = ws.cell(row=og_start, column=1, value="Operating Group Distribution")
    og_title.font = Font(bold=True, size=11, color="1F3864")

    for c, h in enumerate(["Operating Group", "Headcount"], start=1):
        cell = ws.cell(row=og_start + 1, column=c, value=h)
        cell.fill = SUMMARY_LABEL_FILL
        cell.font = LABEL_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = CELL_BORDER

    for r_idx, (og, count) in enumerate(
        sorted(metrics.operating_group_distribution.items(), key=lambda x: -x[1])
    ):
        r = og_start + 2 + r_idx
        for c, val in enumerate([og, count], start=1):
            cell = ws.cell(row=r, column=c, value=val)
            cell.font = NORMAL_FONT
            cell.alignment = Alignment(vertical="center", horizontal="center" if c == 2 else "left")
            cell.border = CELL_BORDER
            if r_idx % 2 == 1:
                cell.fill = ALT_ROW_FILL


def _build_detail_sheet(ws, detail_df: pd.DataFrame) -> None:
    ws.sheet_view.showGridLines = False

    display_df = detail_df.drop(
        columns=[c for c in ["mapped"] if c in detail_df.columns],
        errors="ignore",
    ).copy()

    # Friendly column headers
    col_rename = {
        "employee_id": "Employee ID",
        "employee_name": "Employee Name",
        "operating_group": "Operating Group",
    }
    display_df.rename(columns=col_rename, inplace=True)

    headers = list(display_df.columns)
    _write_header_row(ws, headers, row=1)
    _write_data_rows(ws, display_df, start_row=2)
    _apply_autofilter(ws, headers)
    _freeze_header(ws)
    _auto_size_columns(ws)
    ws.row_dimensions[1].height = 20


def _build_missing_sheet(ws, missing_df: pd.DataFrame) -> None:
    ws.sheet_view.showGridLines = False

    if missing_df.empty:
        ws.cell(row=1, column=1, value="✅ All employees are mapped to an Operating Group.")
        ws.cell(row=1, column=1).font = Font(bold=True, color="375623", size=11)
        return

    display_df = missing_df.drop(
        columns=[c for c in ["mapped", "operating_group"] if c in missing_df.columns],
        errors="ignore",
    ).copy()

    col_rename = {
        "employee_id": "Employee ID",
        "employee_name": "Employee Name",
    }
    display_df.rename(columns=col_rename, inplace=True)
    display_df["Reason"] = "No match found in MPC Report"

    headers = list(display_df.columns)
    _write_header_row(ws, headers, row=1)

    for r_idx, (_, row) in enumerate(display_df.iterrows()):
        excel_row = 2 + r_idx
        for c_idx, value in enumerate(row, start=1):
            val = None if (isinstance(value, float) and pd.isna(value)) else value
            cell = ws.cell(row=excel_row, column=c_idx, value=val)
            cell.font = NORMAL_FONT
            cell.alignment = Alignment(vertical="center")
            cell.fill = MISSING_FILL
            cell.border = CELL_BORDER

    _apply_autofilter(ws, headers)
    _freeze_header(ws)
    _auto_size_columns(ws)
    ws.row_dimensions[1].height = 20


def _build_analytics_sheet(ws, analytics_df: pd.DataFrame) -> None:
    ws.sheet_view.showGridLines = False

    title_cell = ws.cell(row=1, column=1, value="Payroll Headcount — Analytics")
    title_cell.font = Font(bold=True, size=13, color="1F3864")
    ws.merge_cells("A1:C1")
    ws.row_dimensions[1].height = 24

    for r_idx, (_, row) in enumerate(analytics_df.iterrows()):
        r = 3 + r_idx
        vals = list(row)
        is_section_header = (
            vals[0] not in (None, "", "Metric")
            and vals[1] in (None, "", "Value")
            and str(vals[0]).strip() != ""
        )
        for c_idx, val in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=c_idx, value=val)
            if is_section_header and c_idx == 1:
                cell.font = SECTION_FONT
                cell.fill = ANALYTICS_SECTION_FILL
                ws.merge_cells(f"A{r}:C{r}")
                break
            else:
                cell.font = BOLD_FONT if c_idx == 1 else NORMAL_FONT
                cell.alignment = Alignment(vertical="center")
                if r_idx % 2 == 1:
                    cell.fill = ALT_ROW_FILL

    for col_letter, width in [("A", 34), ("B", 20), ("C", 44)]:
        ws.column_dimensions[col_letter].width = width


# ── Main export function ───────────────────────────────────────────────────────


def generate_excel_workbook(
    detail_df: pd.DataFrame,
    missing_df: pd.DataFrame,
    metrics: HeadcountMetrics,
    analytics_df: pd.DataFrame,
) -> HeadcountExportResult:
    """
    Build the full styled Excel workbook and return it as bytes.

    Returns HeadcountExportResult with excel_bytes populated on success.
    """
    try:
        wb = Workbook()

        # Remove default sheet
        wb.remove(wb.active)

        # Sheet 1 – Summary
        ws_summary = wb.create_sheet(SHEET_SUMMARY)
        _build_summary_sheet(ws_summary, metrics)

        # Sheet 2 – Employee Detail
        ws_detail = wb.create_sheet(SHEET_EMPLOYEE_DETAIL)
        _build_detail_sheet(ws_detail, detail_df)

        # Sheet 3 – Missing Mapping
        ws_missing = wb.create_sheet(SHEET_MISSING_MAPPING)
        _build_missing_sheet(ws_missing, missing_df)

        # Sheet 4 – Analytics
        ws_analytics = wb.create_sheet(SHEET_ANALYTICS)
        _build_analytics_sheet(ws_analytics, analytics_df)

        # Serialise to bytes
        buffer = io.BytesIO()
        wb.save(buffer)
        buffer.seek(0)
        excel_bytes = buffer.read()

        sheet_names = [SHEET_SUMMARY, SHEET_EMPLOYEE_DETAIL, SHEET_MISSING_MAPPING, SHEET_ANALYTICS]
        logger.info("Excel workbook generated successfully (%d bytes).", len(excel_bytes))

        return HeadcountExportResult(
            success=True,
            excel_bytes=excel_bytes,
            sheet_names=sheet_names,
        )

    except Exception as exc:  # noqa: BLE001
        logger.exception("Excel export failed: %s", exc)
        raise HeadcountExportError(f"Excel generation failed: {exc}") from exc
