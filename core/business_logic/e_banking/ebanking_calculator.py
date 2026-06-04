"""
core/business_logic/e_banking/ebanking_calculator.py
──────────────────────────────────────────────────────
Treasury Net Wages calculation.

Responsibilities
────────────────
- Calculate Net Wages by summing the configured salary component columns
  for each employee row.
- Produce per-row formula reference strings for the Working Sheet exporter.
- Build the full list of EBankingTransactionRows from the source worksheet.

This module does NOT write to any workbook — that is EBankingExporter's job.
This module does NOT classify currencies — that is CurrencyClassifier's job.
"""

from __future__ import annotations

from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from .constants import RECONCILIATION_ROUNDING_PLACES, DEFAULT_PAYMENT_MODE
from .ebanking_classifier import CurrencyClassifier
from .ebanking_parser import is_blank, safe_num
from .models import EBankingParseMetadata, EBankingTransactionRow


class EBankingCalculator:
    """
    Calculates Net Wages for every active employee row in the PAYHISTORY sheet.

    Usage
    -----
    calculator = EBankingCalculator()
    transaction_rows = calculator.calculate(ws, parse_metadata)
    """

    def __init__(self) -> None:
        self._classifier = CurrencyClassifier()

    def calculate(
        self,
        ws: Worksheet,
        meta: EBankingParseMetadata,
    ) -> list[EBankingTransactionRow]:
        """
        Iterate source worksheet rows and produce one EBankingTransactionRow
        per active employee.

        A row is skipped if either EMP NAME or COMPANYDESC is blank.

        Parameters
        ----------
        ws : openpyxl Worksheet
            The source (not the working copy) worksheet.
        meta : EBankingParseMetadata
            Output of EBankingParser.parse_payhistory().

        Returns
        -------
        list[EBankingTransactionRow]
        """
        rows: list[EBankingTransactionRow] = []

        for row_num in range(meta.header_row + 1, ws.max_row + 1):
            name    = ws.cell(row_num, meta.name_col).value
            company = ws.cell(row_num, meta.company_col).value

            # Skip blank / separator rows
            if is_blank(name) or is_blank(company):
                continue

            nett_wage_raw = ws.cell(row_num, meta.nett_col).value
            nett_wage     = safe_num(nett_wage_raw)

            # Sum of configured salary components
            net_wages = round(
                sum(safe_num(ws.cell(row_num, col).value) for col in meta.component_cols),
                RECONCILIATION_ROUNDING_PLACES,
            )

            # Formula reference strings for the exporter (e.g. ["B5", "C5", ...])
            formula_refs = [
                f"{get_column_letter(col)}{row_num}"
                for col in meta.component_cols
            ]

            currency = self._classifier.classify(
                employee_name=str(name),
                company=str(company),
            )

            rows.append(
                EBankingTransactionRow(
                    company=str(company),
                    employee_name=str(name),
                    nett_wages=nett_wage,
                    net_wages=net_wages,
                    currency=currency,
                    mode=DEFAULT_PAYMENT_MODE,
                    check=(
                        round(nett_wage, RECONCILIATION_ROUNDING_PLACES)
                        == net_wages
                    ),
                    row_number=row_num,
                    component_formula_refs=formula_refs,
                )
            )

        return rows
