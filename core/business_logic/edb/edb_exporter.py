"""
core/business_logic/edb/edb_exporter.py
─────────────────────────────────────────
Enterprise EDB Export Generation Layer.

Responsibility
──────────────
Generate the legacy-equivalent two-sheet Excel workbook from the EDB
summary and working DataFrames. Returns a BytesIO object ready for
Streamlit download_button consumption.

Workbook structure
──────────────────
Sheet 1 — "EDB Summary"   (legacy sheet name)
    Row 1: Title banner — "Employee Benefit Declaration — Headcount Summary"
           Dark navy fill, white bold text, merged across all columns.
    Row 2: Metadata row — "Reporting period: … • Classified on: Full Basic • Threshold: S$ 4,000"
           Dark navy fill, white italic text, merged across all columns.
    Row 3: Multi-level header level 1 — Company | Headcount by Monthly Wage (merged B:C) | Total
           Light blue fill, navy bold text.
    Row 4: Multi-level header level 2 — (blank) | S$ 4,000 & above | Below S$ 4,000 | (blank)
           Light blue fill, navy bold text.
    Row 5+: Company data rows (alternating fill for body columns, blue fill for Total column)
    Final:  Grand total row — dark navy fill, white bold text.

Sheet 2 — "Working"   (legacy sheet name)
    Row 1: Column headers (light blue fill, navy bold text)
    Row 2+: Employee records (alternating row fill, always-blue Wage Band column)

Design rules
────────────
- NO Streamlit imports or references.
- Returns BytesIO only — caller handles download interaction.
- All colors, fonts, and structure match EDB_Report_202605.xlsx exactly.
- Report period is passed dynamically by EDBProcessor.

Color palette (from EDB_Report_202605.xlsx)
────────────────────────────────────────────
NAVY        = 2E5E8C  (title, total row, header text)
HEADER_BG   = DCEAF6  (column headers)
ALT_ROW     = F4F9FD  (alternating row fill — odd rows; even rows = no fill)
TOTAL_COL   = EAF2FA  (Total column body cells)
ABOVE_COL   = C5DCEF  (Wage Band column in working; Above column alternating)
BELOW_COL   = E7F1FB  (Below column — alternating)
"""

from __future__ import annotations

from io import BytesIO

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, Border, Side, PatternFill


# ════════════════════════════════════════════════════════════════════
# COLOR + STYLE CONSTANTS
# ════════════════════════════════════════════════════════════════════

FONT_FAMILY     = "Calibri"

COLOR_NAVY      = "2E5E8C"   # title banner, total row, header text
COLOR_WHITE     = "FFFFFF"
COLOR_HEADER_BG = "DCEAF6"   # column header background
COLOR_ALT_ROW   = "F4F9FD"   # alternating body row (odd rows)
COLOR_TOTAL_COL = "EAF2FA"   # Total column per data row
COLOR_ABOVE_COL = "C5DCEF"   # Above column per data row / working Wage Band
COLOR_BELOW_COL = "E7F1FB"   # Below column per data row

# Summary sheet canonical column keys (from EDBSummary)
COMPANY_COL     = "Company_Display"
REPORT_ABOVE    = "(S$ 4,000 & above)"
REPORT_BELOW    = "(Below S$ 4,000)"
REPORT_TOTAL    = "Total"

# Working sheet canonical column keys (from EDBSummary)
WORK_EMP_NO      = "Emp No"
WORK_EMP_NAME    = "Employee Name"
WORK_COMPANY     = "Company"
WORK_FULL_BASIC  = "Full Basic (S$)"
WORK_BASIC_SALARY= "Basic Salary (S$)"
WORK_WAGE_BAND   = "Wage Band"


# ════════════════════════════════════════════════════════════════════
# EDB EXPORTER
# ════════════════════════════════════════════════════════════════════

class EDBExporter:
    """
    Legacy-equivalent export generation engine for EDB payroll workbooks.

    Produces a two-sheet Excel workbook visually and structurally identical
    to EDB_Report_202605.xlsx.

    Stateless — safe to instantiate once and reuse across runs.
    """

    def export(
        self,
        summary_df: pd.DataFrame,
        working_df: pd.DataFrame,
        report_period: str = "May 2026",
    ) -> BytesIO:
        """
        Generate the legacy-equivalent EDB Excel workbook.

        Parameters
        ----------
        summary_df    : Company-grouped summary with totals row (from EDBSummary).
        working_df    : Employee-level working sheet (from EDBSummary).
        report_period : Human-readable period label, e.g. "May 2026".

        Returns
        -------
        BytesIO — in-memory Excel workbook, seeked to position 0.
        """
        wb = Workbook()
        styles = self._build_styles()

        self._write_summary_sheet(wb, summary_df, styles, report_period)
        self._write_working_sheet(wb, working_df, styles)

        output = BytesIO()
        wb.save(output)
        output.seek(0)
        return output

    # ── Sheet 1: EDB Summary ─────────────────────────────────────────

    def _write_summary_sheet(
        self,
        wb: Workbook,
        df: pd.DataFrame,
        styles: dict,
        report_period: str,
    ) -> None:
        """Build the legacy-equivalent EDB Summary sheet."""
        ws = wb.active
        ws.title = "EDB Summary"

        s = styles

        # ── Row 1: Title banner ───────────────────────────────────────
        ws["A1"] = "Employee Benefit Declaration — Headcount Summary"
        ws.merge_cells("A1:D1")
        ws["A1"].font      = s["title_font"]
        ws["A1"].fill      = s["navy_fill"]
        ws["A1"].alignment = s["left_wrap"]

        # ── Row 2: Metadata ───────────────────────────────────────────
        ws["A2"] = (
            f"Reporting period: {report_period}"
            "      \u2022      "
            "Classified on: Full Basic"
            "      \u2022      "
            "Threshold: S$ 4,000"
        )
        ws.merge_cells("A2:D2")
        ws["A2"].font      = s["meta_font"]
        ws["A2"].fill      = s["navy_fill"]
        ws["A2"].alignment = s["left_wrap"]

        # ── Row 3: Header level 1 ─────────────────────────────────────
        # A3:A4 merged (Company), B3:C3 merged (Headcount by Monthly Wage),
        # D3:D4 merged (Total)
        ws["A3"] = "Company"
        ws.merge_cells("A3:A4")
        ws["A3"].font      = s["header_font"]
        ws["A3"].fill      = s["header_fill"]
        ws["A3"].alignment = s["left_mid"]

        ws["B3"] = "Headcount by Monthly Wage"
        ws.merge_cells("B3:C3")
        ws["B3"].font      = s["header_font"]
        ws["B3"].fill      = s["header_fill"]
        ws["B3"].alignment = s["center"]

        ws["D3"] = "Total"
        ws.merge_cells("D3:D4")
        ws["D3"].font      = s["header_font"]
        ws["D3"].fill      = s["header_fill"]
        ws["D3"].alignment = s["center"]

        # ── Row 4: Header level 2 ─────────────────────────────────────
        ws["B4"] = "S$ 4,000 & above"
        ws["B4"].font      = s["header_font"]
        ws["B4"].fill      = s["header_fill"]
        ws["B4"].alignment = s["center"]

        ws["C4"] = "Below S$ 4,000"
        ws["C4"].font      = s["header_font"]
        ws["C4"].fill      = s["header_fill"]
        ws["C4"].alignment = s["center"]

        # Apply borders to header rows
        for r in [3, 4]:
            for c in range(1, 5):
                ws.cell(row=r, column=c).border = s["thin"]

        # ── Data rows ─────────────────────────────────────────────────
        data_rows   = df[df[COMPANY_COL] != "Total"]
        totals_row  = df[df[COMPANY_COL] == "Total"]

        start_row = 5
        for i, (_, row) in enumerate(data_rows.iterrows()):
            r          = start_row + i
            above_val  = row.get(REPORT_ABOVE, 0)
            below_val  = row.get(REPORT_BELOW, 0)
            total_val  = row.get(REPORT_TOTAL, 0)

            # Company cell
            c_company = ws.cell(row=r, column=1, value=row.get(COMPANY_COL, ""))
            c_company.font      = Font(name=FONT_FAMILY, size=11)
            c_company.alignment = s["left"]
            c_company.border    = s["thin"]
            if i % 2 != 0:   # odd index → alternating fill (matches legacy: row 3 = alt)
                c_company.fill = s["alt_fill"]

            # Above column
            c_above = ws.cell(row=r, column=2, value=above_val)
            c_above.font      = Font(name=FONT_FAMILY, size=11)
            c_above.alignment = s["center"]
            c_above.border    = s["thin"]
            c_above.fill      = s["above_fill"]   # always blue

            # Below column
            c_below = ws.cell(row=r, column=3, value=below_val)
            c_below.font      = Font(name=FONT_FAMILY, size=11)
            c_below.alignment = s["center"]
            c_below.border    = s["thin"]
            c_below.fill      = s["below_fill"]   # always light blue

            # Total column
            c_total = ws.cell(row=r, column=4, value=total_val)
            c_total.font      = Font(name=FONT_FAMILY, size=11, bold=True, color=COLOR_NAVY)
            c_total.alignment = s["center"]
            c_total.border    = s["thin"]
            c_total.fill      = s["total_col_fill"]

        # ── Grand total row ────────────────────────────────────────────
        if not totals_row.empty:
            max_r = ws.max_row + 1
            tot   = totals_row.iloc[0]

            values = [
                ("Total", 1, s["left"]),
                (self._safe_int(tot.get(REPORT_ABOVE)), 2, s["center"]),
                (self._safe_int(tot.get(REPORT_BELOW)), 3, s["center"]),
                (self._safe_int(tot.get(REPORT_TOTAL)), 4, s["center"]),
            ]
            for val, col, align in values:
                cell            = ws.cell(row=max_r, column=col, value=val)
                cell.font       = s["total_row_font"]
                cell.fill       = s["navy_fill"]
                cell.alignment  = align
                cell.border     = s["thin"]

        # ── Column widths ─────────────────────────────────────────────
        ws.column_dimensions["A"].width = 42
        ws.column_dimensions["B"].width = 22
        ws.column_dimensions["C"].width = 22
        ws.column_dimensions["D"].width = 14

    # ── Sheet 2: Working ─────────────────────────────────────────────

    def _write_working_sheet(
        self,
        wb: Workbook,
        df: pd.DataFrame,
        styles: dict,
    ) -> None:
        """Build the employee-level working detail sheet (legacy-equivalent)."""
        ws = wb.create_sheet(title="Working")
        s  = styles

        headers = [
            WORK_EMP_NO, WORK_EMP_NAME, WORK_COMPANY,
            WORK_FULL_BASIC, WORK_BASIC_SALARY, WORK_WAGE_BAND,
        ]

        # ── Header row ────────────────────────────────────────────────
        for col_idx, header in enumerate(headers, 1):
            cell           = ws.cell(row=1, column=col_idx, value=header)
            cell.font      = s["header_font"]
            cell.alignment = s["center"]
            cell.fill      = s["header_fill"]
            cell.border    = s["thin"]

        # ── Data rows ─────────────────────────────────────────────────
        for row_idx, (_, row) in enumerate(df.iterrows(), start=2):
            is_alt = (row_idx % 2 != 0)   # row 3, 5, 7 … get alt fill (matches legacy)
            alt_fill = s["alt_fill"] if is_alt else None

            for col_idx, col_name in enumerate(headers, 1):
                val  = row.get(col_name, "")
                cell = ws.cell(row=row_idx, column=col_idx, value=val)
                cell.border = s["thin"]

                # Wage Band column always gets the above-band blue fill
                if col_name == WORK_WAGE_BAND:
                    cell.fill      = s["above_fill"]
                    cell.font      = Font(name=FONT_FAMILY, size=11)
                    cell.alignment = s["center"]
                elif col_name in (WORK_FULL_BASIC, WORK_BASIC_SALARY):
                    cell.font      = Font(name=FONT_FAMILY, size=11)
                    cell.alignment = s["right"]
                    if alt_fill:
                        cell.fill = alt_fill
                elif col_name == WORK_EMP_NO:
                    cell.font      = Font(name=FONT_FAMILY, size=11)
                    cell.alignment = s["center"]
                    if alt_fill:
                        cell.fill = alt_fill
                else:
                    cell.font      = Font(name=FONT_FAMILY, size=11)
                    cell.alignment = s["left"]
                    if alt_fill:
                        cell.fill = alt_fill

        # ── Column widths ─────────────────────────────────────────────
        ws.column_dimensions["A"].width = 18   # Emp No
        ws.column_dimensions["B"].width = 28   # Employee Name
        ws.column_dimensions["C"].width = 28   # Company
        ws.column_dimensions["D"].width = 18   # Full Basic
        ws.column_dimensions["E"].width = 18   # Basic Salary
        ws.column_dimensions["F"].width = 18   # Wage Band

    # ── Style factory ──────────────────────────────────────────────────

    def _build_styles(self) -> dict:
        """Construct and return all shared openpyxl style objects."""
        thin_side = Side(style="thin")
        thin = Border(
            left=thin_side, right=thin_side,
            top=thin_side, bottom=thin_side,
        )

        def fill(hex_color: str) -> PatternFill:
            return PatternFill(start_color=hex_color, end_color=hex_color, fill_type="solid")

        return {
            "thin":           thin,
            "center":         Alignment(horizontal="center", vertical="center"),
            "left":           Alignment(horizontal="left",   vertical="center"),
            "left_mid":       Alignment(horizontal="left",   vertical="center"),
            "left_wrap":      Alignment(horizontal="left",   vertical="center", wrap_text=True),
            "right":          Alignment(horizontal="right",  vertical="center"),

            # Fonts
            "title_font":     Font(name=FONT_FAMILY, size=13, bold=True,   color=COLOR_WHITE),
            "meta_font":      Font(name=FONT_FAMILY, size=10, italic=True,  color=COLOR_WHITE),
            "header_font":    Font(name=FONT_FAMILY, size=10, bold=True,    color=COLOR_NAVY),
            "total_row_font": Font(name=FONT_FAMILY, size=10, bold=True,    color=COLOR_WHITE),

            # Fills
            "navy_fill":      fill(COLOR_NAVY),
            "header_fill":    fill(COLOR_HEADER_BG),
            "alt_fill":       fill(COLOR_ALT_ROW),
            "total_col_fill": fill(COLOR_TOTAL_COL),
            "above_fill":     fill(COLOR_ABOVE_COL),
            "below_fill":     fill(COLOR_BELOW_COL),
        }

    # ── Helpers ────────────────────────────────────────────────────────

    @staticmethod
    def _safe_int(value) -> int:
        """Convert to int safely; returns 0 on failure."""
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0