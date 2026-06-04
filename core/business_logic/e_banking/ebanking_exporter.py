"""
core/business_logic/e_banking/ebanking_exporter.py
────────────────────────────────────────────────────
E-Banking workbook generation.

Responsibilities
────────────────
- Build the Working Sheet (copy of source + 4 inserted columns).
- Build the Transactions Summary Sheet (aggregated company/currency totals).
- Build the E Banking Summary Sheet (pivot-style aggregation).
- Apply corporate styling matching the legacy reference workbook.
- Return the workbook as in-memory bytes for the Export Runtime.

Sheet ordering: Transactions Summary | E Banking Summary | Working | Source Sheet(s)

NO business logic lives here — transaction data and summary rows come in
pre-calculated from the processor.
"""

from __future__ import annotations

import io
from copy import copy

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from .constants import (
    EXPORT_FILENAME_TEMPLATE,
    SUMMARY_COL_WIDTHS,
    SUMMARY_HEADERS,
    WORKING_SHEET_ADDED_COL_HEADERS,
    WORKING_SHEET_ADDED_COL_WIDTHS,
)
from .models import (
    EBankingParseMetadata,
    EBankingSummaryRow,
    EBankingTransactionRow,
)


# ─── Colour constants (from reference workbook) ───────────────────────────────

_HEADER_FILL    = "FFDDEBF7"   # Blue header fill
_HEADER_FONT    = "FF1F4E78"   # Dark blue font
_TOTAL_FILL     = "FFE2F0D9"   # Green grand total fill
_ALT_ROW_FILL   = "FFF3F6FA"   # Light blue alternating row fill
_BODY_FONT      = "FF333333"   # Dark grey body font
_ADDED_COL_FILL = "FFD9EAD3"   # Green fill for inserted Working Sheet columns

# ─── Font constants (from reference workbook) ─────────────────────────────────
# Transactions Summary + Working sheet: Calibri 10
# E Banking Summary sheet:              Roboto 11
# Source sheet headers:                 Arial 10 bold
# Source sheet body:                    Arial 10

_FONT_TXN_SUMMARY  = "Calibri"
_SIZE_TXN_SUMMARY  = 10
_FONT_EBK_SUMMARY  = "Roboto"
_SIZE_EBK_SUMMARY  = 11
_FONT_WORKING      = "Calibri"
_SIZE_WORKING      = 10


def _thin_border() -> Border:
    thin = Side(style="thin")
    return Border(left=thin, right=thin, top=thin, bottom=thin)


def _header_style(cell, *, fill_hex: str = _HEADER_FILL,
                  font_name: str = _FONT_TXN_SUMMARY,
                  font_size: float = _SIZE_TXN_SUMMARY) -> None:
    """Apply blue header styling to a cell."""
    cell.fill      = PatternFill("solid", fgColor=fill_hex)
    cell.font      = Font(name=font_name, size=font_size, bold=True, color=_HEADER_FONT)
    cell.alignment = Alignment(horizontal="center", vertical="center")
    cell.border    = _thin_border()


def _total_style(cell, *, font_name: str = _FONT_TXN_SUMMARY,
                 font_size: float = _SIZE_TXN_SUMMARY) -> None:
    """Apply green grand total styling to a cell."""
    cell.fill   = PatternFill("solid", fgColor=_TOTAL_FILL)
    cell.font   = Font(name=font_name, size=font_size, bold=True, color=_HEADER_FONT)
    cell.border = _thin_border()


def _body_style(cell, *, alt: bool = False,
                font_name: str = _FONT_TXN_SUMMARY,
                font_size: float = _SIZE_TXN_SUMMARY) -> None:
    """Apply alternating body row styling."""
    if alt:
        cell.fill = PatternFill("solid", fgColor=_ALT_ROW_FILL)
    cell.font = Font(name=font_name, size=font_size, color=_BODY_FONT)


# ─── Style helpers ────────────────────────────────────────────────────────────

def _copy_style(src_cell, dst_cell) -> None:
    """Deep-copy openpyxl style attributes from src_cell to dst_cell."""
    if src_cell.has_style:
        dst_cell._style = copy(src_cell._style)
    dst_cell.font          = copy(src_cell.font)
    dst_cell.fill          = copy(src_cell.fill)
    dst_cell.border        = copy(src_cell.border)
    dst_cell.alignment     = copy(src_cell.alignment)
    dst_cell.number_format = src_cell.number_format


def _make_unique_sheet_name(workbook, base_name: str) -> str:
    """Return a sheet name guaranteed to be unique within the workbook."""
    if base_name not in workbook.sheetnames:
        return base_name
    suffix = 2
    while f"{base_name}{suffix}" in workbook.sheetnames:
        suffix += 1
    return f"{base_name}{suffix}"


# ─── Exporter ─────────────────────────────────────────────────────────────────

class EBankingExporter:
    """
    Builds the complete E-Banking Excel workbook from pre-calculated data.

    Usage
    -----
    exporter = EBankingExporter()
    workbook_bytes, filename = exporter.export(
        source_bytes, meta, transaction_rows, summary_rows
    )
    """

    def export(
        self,
        source_bytes: bytes,
        meta: EBankingParseMetadata,
        transaction_rows: list[EBankingTransactionRow],
        summary_rows: list[EBankingSummaryRow],
    ) -> tuple[bytes, str]:
        """
        Build the E-Banking workbook and return (bytes, filename).

        Sheet order: Transactions Summary | E Banking Summary | Working | Source Sheet(s)
        """
        workbook = load_workbook(io.BytesIO(source_bytes))
        source_ws: Worksheet = workbook[meta.sheet_name]

        # ── 1. Create Working Sheet ───────────────────────────────
        working_ws = workbook.copy_worksheet(source_ws)
        working_ws.title = _make_unique_sheet_name(workbook, "Working")
        self._build_working_sheet(working_ws, meta, transaction_rows)

        # ── 2. Create Transactions Summary Sheet ──────────────────
        txn_summary_ws = workbook.create_sheet("Transactions Summary")
        self._build_transactions_summary_sheet(txn_summary_ws, summary_rows)
        for letter, width in SUMMARY_COL_WIDTHS.items():
            txn_summary_ws.column_dimensions[letter].width = width

        # ── 3. Create E Banking Summary Sheet ─────────────────────
        ebanking_summary_ws = workbook.create_sheet("E Banking Summary")
        self._build_ebanking_summary_sheet(ebanking_summary_ws, summary_rows)
        for letter, width in SUMMARY_COL_WIDTHS.items():
            ebanking_summary_ws.column_dimensions[letter].width = width

        # ── 4. Sheet ordering: Transactions Summary, E Banking Summary, Working, source(s) ──
        other_sheets = [
            s for s in workbook.worksheets
            if s not in (txn_summary_ws, ebanking_summary_ws, working_ws)
        ]
        workbook._sheets = [txn_summary_ws, ebanking_summary_ws, working_ws] + other_sheets

        # ── 5. Serialize ──────────────────────────────────────────
        output = io.BytesIO()
        workbook.save(output)
        output.seek(0)

        filename = EXPORT_FILENAME_TEMPLATE.format(period=meta.period)
        return output.getvalue(), filename

    # ── Working Sheet ─────────────────────────────────────────────

    def _build_working_sheet(
        self,
        ws: Worksheet,
        meta: EBankingParseMetadata,
        transaction_rows: list[EBankingTransactionRow],
    ) -> None:
        """Insert 4 columns after NETT WAGES and populate formula values."""
        insert_col = meta.nett_col + 1
        ws.insert_cols(insert_col, 4)

        # Headers for inserted columns (green fill, matching reference)
        for offset, header in enumerate(WORKING_SHEET_ADDED_COL_HEADERS):
            target = ws.cell(meta.header_row, insert_col + offset, header)
            _copy_style(ws.cell(meta.header_row, meta.nett_col), target)
            # Override fill to green and apply Calibri 10 bold (matching reference)
            target.fill = PatternFill("solid", fgColor=_ADDED_COL_FILL)
            target.font = Font(name=_FONT_WORKING, size=_SIZE_WORKING, bold=True, color=_HEADER_FONT)

        for txn in transaction_rows:
            row_num      = txn.row_number
            formula_refs = txn.component_formula_refs

            values = [
                f"={'+'.join(formula_refs)}",
                f"={get_column_letter(meta.nett_col)}{row_num}"
                f"={get_column_letter(insert_col)}{row_num}",
                txn.currency,
                txn.mode,
            ]

            for offset, value in enumerate(values):
                target = ws.cell(row_num, insert_col + offset, value)
                _copy_style(ws.cell(row_num, meta.nett_col), target)
                if offset > 0:
                    target.number_format = "General"

        # Column widths for inserted columns
        for col, width in zip(
            range(insert_col, insert_col + 4),
            WORKING_SHEET_ADDED_COL_WIDTHS,
        ):
            ws.column_dimensions[
                ws.cell(meta.header_row, col).column_letter
            ].width = width

    # ── Transactions Summary Sheet ────────────────────────────────

    def _build_transactions_summary_sheet(
        self,
        ws: Worksheet,
        summary_rows: list[EBankingSummaryRow],
    ) -> None:
        """
        Build the Transactions Summary sheet.

        Structure:
          Row 2: Headers (blue)
          Rows 3+: Data (alternating fill)
          Last row: Grand Total (green)
        """
        # Row 2 — headers
        headers = ["COMPANYDESC", "Currency", "Net Amount Payable", "No Of Transactions"]
        for col, header in enumerate(headers, 1):
            cell = ws.cell(2, col, header)
            _header_style(cell)

        last_company: object = object()
        output_row = 3
        alt = False

        for item in summary_rows:
            company = item.company
            company_cell = ws.cell(output_row, 1, company if company != last_company else None)
            curr_cell    = ws.cell(output_row, 2, item.currency)
            amt_cell     = ws.cell(output_row, 3, item.net_amount_payable)
            txn_cell     = ws.cell(output_row, 4, int(item.transaction_count))

            amt_cell.number_format = "#,##0.00"
            for cell in (company_cell, curr_cell, amt_cell, txn_cell):
                _body_style(cell, alt=alt)

            last_company = company
            alt = not alt
            output_row += 1

        # Grand total row
        data_start = 3
        data_end   = output_row - 1
        total_amt_cell = ws.cell(output_row, 3, f"=SUM(C{data_start}:C{data_end})")
        total_txn_cell = ws.cell(output_row, 4, f"=SUM(D{data_start}:D{data_end})")
        label_cell     = ws.cell(output_row, 1, "Grand Total")
        total_amt_cell.number_format = "#,##0.00"

        for cell in (label_cell, ws.cell(output_row, 2), total_amt_cell, total_txn_cell):
            _total_style(cell)

    # ── E Banking Summary Sheet ───────────────────────────────────

    def _build_ebanking_summary_sheet(
        self,
        ws: Worksheet,
        summary_rows: list[EBankingSummaryRow],
    ) -> None:
        """
        Build the E Banking Summary sheet.

        Structure:
          A1 = "Mode",  B1 = "Bank"
          Row 2: blank
          C3 = "Values"
          Row 4: Headers
          Rows 5+: Data
          Last row: Grand Total
        """
        ws.cell(1, 1, "Mode").font   = Font(name=_FONT_EBK_SUMMARY, size=_SIZE_EBK_SUMMARY)
        ws.cell(1, 2, "Bank").font   = Font(name=_FONT_EBK_SUMMARY, size=_SIZE_EBK_SUMMARY)
        ws.cell(3, 3, "Values").font = Font(name=_FONT_EBK_SUMMARY, size=_SIZE_EBK_SUMMARY)

        # Row 4 — headers
        ebanking_headers = [
            "COMPANYDESC", "Currency", "Sum of Net Wages", "Sum of Employee Count"
        ]
        for col, header in enumerate(ebanking_headers, 1):
            ws.cell(4, col, header).font = Font(name=_FONT_EBK_SUMMARY, size=_SIZE_EBK_SUMMARY)

        last_company: object = object()
        output_row = 5

        for item in summary_rows:
            company = item.company
            c1 = ws.cell(output_row, 1, company if company != last_company else None)
            c2 = ws.cell(output_row, 2, item.currency)
            amt_cell = ws.cell(output_row, 3, item.net_amount_payable)
            c4 = ws.cell(output_row, 4, int(item.transaction_count))
            amt_cell.number_format = "#,##0.00"
            for cell in (c1, c2, amt_cell, c4):
                cell.font = Font(name=_FONT_EBK_SUMMARY, size=_SIZE_EBK_SUMMARY)
            last_company = company
            output_row += 1

        # Grand total row
        grand_total_pay = sum(r.net_amount_payable for r in summary_rows)
        grand_total_txn = sum(r.transaction_count  for r in summary_rows)
        g1 = ws.cell(output_row, 1, "Grand Total")
        total_amt = ws.cell(output_row, 3, float(grand_total_pay))
        g4 = ws.cell(output_row, 4, int(grand_total_txn))
        total_amt.number_format = "#,##0.00"
        for cell in (g1, ws.cell(output_row, 2), total_amt, g4):
            cell.font = Font(name=_FONT_EBK_SUMMARY, size=_SIZE_EBK_SUMMARY)