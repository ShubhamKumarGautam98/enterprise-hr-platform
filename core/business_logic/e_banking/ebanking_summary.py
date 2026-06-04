"""
core/business_logic/e_banking/ebanking_summary.py
───────────────────────────────────────────────────
Treasury summary aggregation and reconciliation metrics.

Responsibilities
────────────────
- Aggregate EBankingTransactionRows by COMPANYDESC + Currency.
- Generate company totals, currency totals, grand totals.
- Produce EBankingReconciliationResult (match / mismatch counts and rate).

Output is analytics-ready (typed models) — not a DataFrame or workbook.
"""

from __future__ import annotations

from .constants import RECONCILIATION_ROUNDING_PLACES
from .models import (
    EBankingReconciliationResult,
    EBankingSummaryRow,
    EBankingTransactionRow,
)


class TreasurySummary:
    """
    Aggregates transaction rows into a company/currency summary.

    Usage
    -----
    summary = TreasurySummary()
    summary_rows = summary.aggregate(transaction_rows)
    """

    def aggregate(
        self,
        transaction_rows: list[EBankingTransactionRow],
    ) -> list[EBankingSummaryRow]:
        """
        Group transaction rows by (COMPANYDESC, Currency) and sum Net Amount Payable.

        Result is sorted by COMPANYDESC, then Currency (stable sort, matching
        legacy workbook_builder behaviour).

        Returns
        -------
        list[EBankingSummaryRow]
        """
        aggregates: dict[tuple[str, str], EBankingSummaryRow] = {}

        for row in transaction_rows:
            key = (row.company, row.currency)
            if key not in aggregates:
                aggregates[key] = EBankingSummaryRow(
                    company=row.company,
                    currency=row.currency,
                    net_amount_payable=0.0,
                    transaction_count=0,
                )
            aggregates[key].net_amount_payable = round(
                aggregates[key].net_amount_payable + row.net_wages,
                RECONCILIATION_ROUNDING_PLACES,
            )
            aggregates[key].transaction_count += 1

        # Stable sort: COMPANYDESC asc, then Currency asc
        return sorted(
            aggregates.values(),
            key=lambda r: (r.company, r.currency),
        )


class TreasuryReconciliation:
    """
    Computes reconciliation metrics from the full transaction dataset.

    A row is reconciled when net_wages (calculated) == nett_wages (source),
    rounded to RECONCILIATION_ROUNDING_PLACES decimal places.

    Usage
    -----
    reconciliation = TreasuryReconciliation()
    result = reconciliation.reconcile(transaction_rows)
    """

    def reconcile(
        self,
        transaction_rows: list[EBankingTransactionRow],
    ) -> EBankingReconciliationResult:
        """
        Produce reconciliation metrics.

        Returns
        -------
        EBankingReconciliationResult
        """
        total   = len(transaction_rows)
        success = sum(1 for r in transaction_rows if r.check)
        failure = total - success
        rate    = round((success / total * 100), 2) if total > 0 else 0.0
        failed  = [r for r in transaction_rows if not r.check]

        return EBankingReconciliationResult(
            success_count=success,
            failure_count=failure,
            total_count=total,
            success_rate_pct=rate,
            failed_rows=failed,
        )
