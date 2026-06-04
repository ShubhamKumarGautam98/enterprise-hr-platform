"""
core/business_logic/variance/variance_exporter.py
───────────────────────────────────────────────────
Variance Excel export runtime.

Responsibilities
────────────────
- Build corporate-styled Excel workbook from processed variance data
- Preserve original styling (Soft Blue pastel palette)
- Per-company tabs with full pay-component detail
- Summary sheet across all companies
- Remarks included per cell
- Variance coloring (positive = green, negative = red)

Returns
───────
bytes — ready for st.download_button(data=...)

NO Streamlit. NO UI calls.
"""

from __future__ import annotations

import io
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

from .models import VarianceRow
from .variance_engine import KEY_ITEMS, SUMMARY_ITEMS


# ════════════════════════════════════════════════════════════════════
# COLOUR PALETTE  (Soft Blue pastel — preserved from original)
# ════════════════════════════════════════════════════════════════════

_C = {
    "TITLE_BG":  "B8D0E8",
    "TITLE_TXT": "0E2638",
    "TITLE_SUB": "3A6080",
    "HDR_BG":    "DAEaF6",
    "HDR_TXT":   "1A3A52",
    "SUM_BG":    "C8E2F4",
    "SUM_BDR":   "8AB4D4",
    "ROW_ODD":   "FFFFFF",
    "ROW_EVEN":  "F0F7FC",
    "BODY_TXT":  "1A2E3C",
    "NUM_TXT":   "2C4A5C",
    "POS_TXT":   "1A5030",
    "NEG_TXT":   "8B2020",
    "REM_TXT":   "90AABB",
    "BORDER":    "C8DFF0",
}

_FONT = "Aptos"
_NUM_FMT = "#,##0.00;(#,##0.00);\"-\""
_PCT_FMT = "+0.0%;-0.0%;\"-\""


# ════════════════════════════════════════════════════════════════════
# EXPORTER
# ════════════════════════════════════════════════════════════════════

class VarianceExporter:
    """
    Stateless Excel export engine.

    Usage
    -----
    exporter = VarianceExporter()
    file_bytes = exporter.export(normalized_data, variance_rows, remarks_store)
    """

    def export(
        self,
        normalized_data: dict[str, list[dict]],
        variance_rows:   list[VarianceRow],
        remarks_store:   dict[str, dict[str, str]] | None = None,
    ) -> bytes:
        """
        Build and return the corporate Excel workbook as bytes.

        Parameters
        ----------
        normalized_data : dict from VarianceParser
        variance_rows   : classified rows from VarianceClassifier
        remarks_store   : {company: {pay_component: remark_text}}

        Returns
        -------
        bytes — Excel workbook content.
        """
        remarks_store = remarks_store or {}
        wb = Workbook()
        wb.remove(wb.active)  # Remove default empty sheet

        # Index variance rows by (company, pay_component) for fast lookup
        row_index: dict[tuple[str, str], VarianceRow] = {
            (r.company, r.pay_component): r for r in variance_rows
        }

        # Per-company sheets
        for company, data_rows in normalized_data.items():
            self._build_company_sheet(wb, company, data_rows, row_index, remarks_store)

        # Summary sheet (appended last)
        self._build_summary_sheet(wb, normalized_data, row_index)

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return buf.read()

    # ────────────────────────────────────────────────────────────────
    # PER-COMPANY SHEET
    # ────────────────────────────────────────────────────────────────

    def _build_company_sheet(
        self,
        wb:            Workbook,
        company:       str,
        data_rows:     list[dict],
        row_index:     dict[tuple[str, str], VarianceRow],
        remarks_store: dict[str, dict[str, str]],
    ) -> None:
        legal = _extract_full(company)
        tab   = legal[:31].rsplit(" ", 1)[0] if len(legal) > 31 else legal
        ws    = wb.create_sheet(title=tab)
        ws.sheet_view.showGridLines = False

        ws.column_dimensions["A"].width = 26
        for col in "BCDE":
            ws.column_dimensions[col].width = 13
        ws.column_dimensions["F"].width = 28

        # ── Header block ──────────────────────────────────────────
        self._write_company_header(ws, legal)

        # ── Column headers ──────────────────────────────────────
        col_hdrs = ["Pay Component", "April 2026", "May 2026", "Variance", "Variance (%)", "Remarks"]
        for ci, h in enumerate(col_hdrs, 1):
            cell = ws.cell(row=5, column=ci, value=h)
            cell.font      = Font(name=_FONT, size=9, bold=True, color=_C["HDR_TXT"])
            cell.fill      = _fill(_C["HDR_BG"])
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border    = _border()
        ws.row_dimensions[5].height = 16

        # ── Data rows ─────────────────────────────────────────────
        company_remarks = remarks_store.get(company, {})
        dr = 6
        for raw in data_rows:
            item = raw.get("Item", "")
            if item not in KEY_ITEMS:
                continue

            april = float(raw.get("April", 0.0) or 0.0)
            may   = float(raw.get("May",   0.0) or 0.0)
            var   = may - april
            pct   = (var / april) if april != 0.0 else None

            is_sum   = item in SUMMARY_ITEMS
            is_count = item == "Employee Count"
            is_bold  = is_sum or is_count
            var_color = _C["POS_TXT"] if var >= 0 else _C["NEG_TXT"]
            remark = company_remarks.get(item, "")
            row_fill = _fill(_C["SUM_BG"]) if is_bold else _fill(_C["ROW_ODD"])
            tb = _border()

            vals   = [item, april, may, var, pct if pct is not None else "", remark]
            fmts   = [None, _NUM_FMT, _NUM_FMT, _NUM_FMT, _PCT_FMT, None]
            aligns = ["left", "right", "right", "right", "right", "left"]
            fonts  = [
                Font(name=_FONT, size=9, bold=is_bold,         color=_C["BODY_TXT"]),
                Font(name=_FONT, size=9, bold=is_bold, italic=not is_bold, color=_C["NUM_TXT"]),
                Font(name=_FONT, size=9, bold=is_bold, italic=not is_bold, color=_C["NUM_TXT"]),
                Font(name=_FONT, size=9, bold=is_bold,         color=var_color),
                Font(name=_FONT, size=9, bold=is_bold,         color=var_color),
                Font(name=_FONT, size=9, italic=True,           color=_C["REM_TXT"]),
            ]

            for ci, (val, fmt, aln, font_) in enumerate(zip(vals, fmts, aligns, fonts), 1):
                cell = ws.cell(row=dr, column=ci, value=val)
                cell.font      = font_
                cell.fill      = row_fill
                cell.alignment = Alignment(horizontal=aln, vertical="center")
                cell.border    = tb
                if fmt and val not in ("", None):
                    cell.number_format = fmt

            ws.row_dimensions[dr].height = 15
            dr += 1

    def _write_company_header(self, ws: Any, legal: str) -> None:
        """Write the 3-row title block for a company sheet."""
        # Row 1 — Legal name
        ws.merge_cells("A1:F1")
        ws["A1"] = legal
        ws["A1"].font      = Font(name=_FONT, size=11, bold=True, color=_C["TITLE_TXT"])
        ws["A1"].fill      = _fill(_C["TITLE_BG"])
        ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=2)
        ws.row_dimensions[1].height = 18

        # Row 2 — Period
        ws.merge_cells("A2:F2")
        ws["A2"] = "Period: April 2026  –  May 2026"
        ws["A2"].font      = Font(name=_FONT, size=9, color=_C["TITLE_SUB"])
        ws["A2"].fill      = _fill(_C["TITLE_BG"])
        ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=2)
        ws.row_dimensions[2].height = 14

        # Row 3 — Report title / Prepared by
        ws.merge_cells("A3:C3")
        ws["A3"] = "PAYMENT VARIANCE REPORT"
        ws["A3"].font      = Font(name=_FONT, size=8, bold=True, color=_C["TITLE_SUB"])
        ws["A3"].fill      = _fill(_C["TITLE_BG"])
        ws["A3"].alignment = Alignment(horizontal="left", vertical="center", indent=2)

        ws.merge_cells("D3:F3")
        ws["D3"] = "Prepared by: Finance & Accounts"
        ws["D3"].font      = Font(name=_FONT, size=8, color=_C["TITLE_SUB"])
        ws["D3"].fill      = _fill(_C["TITLE_BG"])
        ws["D3"].alignment = Alignment(horizontal="right", vertical="center", indent=1)
        ws.row_dimensions[3].height = 13

        # Row 4 — spacer
        ws.row_dimensions[4].height = 3

    # ────────────────────────────────────────────────────────────────
    # SUMMARY SHEET
    # ────────────────────────────────────────────────────────────────

    def _build_summary_sheet(
        self,
        wb:            Workbook,
        normalized_data: dict[str, list[dict]],
        row_index:     dict[tuple[str, str], VarianceRow],
    ) -> None:
        ws = wb.create_sheet(title="Summary")
        ws.sheet_view.showGridLines = False
        ws.column_dimensions["A"].width = 22
        for col in "BCDE":
            ws.column_dimensions[col].width = 14
        ws.column_dimensions["F"].width = 10

        # Title
        ws.merge_cells("A1:F1")
        ws["A1"] = "PAYROLL VARIANCE SUMMARY — APRIL 2026 vs MAY 2026"
        ws["A1"].font      = Font(name=_FONT, size=11, bold=True, color=_C["TITLE_TXT"])
        ws["A1"].fill      = _fill(_C["TITLE_BG"])
        ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=2)
        ws.row_dimensions[1].height = 20

        ws.merge_cells("A2:F2")
        ws["A2"] = "Prepared by: Finance & Accounts"
        ws["A2"].font      = Font(name=_FONT, size=9, color=_C["TITLE_SUB"])
        ws["A2"].fill      = _fill(_C["TITLE_BG"])
        ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=2)
        ws.row_dimensions[2].height = 13
        ws.row_dimensions[3].height = 3

        # Column headers
        hdrs = ["Company", "April Nett Wages", "May Nett Wages", "Variance", "Variance (%)", "HC (May)"]
        for ci, h in enumerate(hdrs, 1):
            cell = ws.cell(row=4, column=ci, value=h)
            cell.font      = Font(name=_FONT, size=9, bold=True, color=_C["HDR_TXT"])
            cell.fill      = _fill(_C["HDR_BG"])
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border    = _border()
        ws.row_dimensions[4].height = 16

        # Data rows
        dr = 5
        for company, data_rows in normalized_data.items():
            nw = next((r for r in data_rows if r.get("Item") == "NETT WAGES"), None)
            hc = next((r for r in data_rows if r.get("Item") == "Employee Count"), None)
            if nw is None:
                continue

            short  = _extract_short(company)
            april  = float(nw.get("April", 0.0) or 0.0)
            may    = float(nw.get("May",   0.0) or 0.0)
            var    = may - april
            pct    = (var / april) if april != 0.0 else None
            hc_may = int(hc.get("May", 0) or 0) if hc else 0
            var_color = _C["POS_TXT"] if var >= 0 else _C["NEG_TXT"]
            tb = _border()

            vals  = [short, april, may, var, pct if pct is not None else "", hc_may]
            fmts  = [None, _NUM_FMT, _NUM_FMT, _NUM_FMT, _PCT_FMT, "#,##0"]
            aligns = ["left", "right", "right", "right", "right", "center"]
            fonts = [
                Font(name=_FONT, size=9, bold=True,  color=_C["BODY_TXT"]),
                Font(name=_FONT, size=9, italic=True, color=_C["NUM_TXT"]),
                Font(name=_FONT, size=9, italic=True, color=_C["NUM_TXT"]),
                Font(name=_FONT, size=9, bold=True,   color=var_color),
                Font(name=_FONT, size=9, bold=True,   color=var_color),
                Font(name=_FONT, size=9,               color=_C["BODY_TXT"]),
            ]
            for ci, (val, fmt, aln, font_) in enumerate(zip(vals, fmts, aligns, fonts), 1):
                cell = ws.cell(row=dr, column=ci, value=val)
                cell.font      = font_
                cell.fill      = _fill(_C["ROW_ODD"] if dr % 2 == 1 else _C["ROW_EVEN"])
                cell.alignment = Alignment(horizontal=aln, vertical="center")
                cell.border    = tb
                if fmt and val not in ("", None):
                    cell.number_format = fmt

            ws.row_dimensions[dr].height = 15
            dr += 1


# ════════════════════════════════════════════════════════════════════
# STYLE HELPERS
# ════════════════════════════════════════════════════════════════════

def _fill(color: str) -> PatternFill:
    return PatternFill("solid", fgColor=color)


def _border(color: str = _C["BORDER"]) -> Border:
    side = Side(border_style="thin", color=color)
    return Border(left=side, right=side, top=side, bottom=side)


# ════════════════════════════════════════════════════════════════════
# UTILITIES
# ════════════════════════════════════════════════════════════════════

def _extract_short(company: str) -> str:
    idx = company.find("(")
    return company[:idx].strip() if idx > 0 else company.strip()


def _extract_full(company: str) -> str:
    first = company.find("(")
    last  = company.rfind(")")
    if first > 0 and last > first:
        return company[first + 1:last].strip()
    return company.strip()
