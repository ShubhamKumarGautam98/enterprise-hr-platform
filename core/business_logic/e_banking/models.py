"""
core/business_logic/e_banking/models.py
─────────────────────────────────────────
Typed data-transfer objects for the E-Banking domain.

All models are plain dataclasses — no business logic, no I/O.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# ─── Parser Output ────────────────────────────────────────────────────────────

@dataclass
class EBankingParseMetadata:
    """
    Output of EBankingParser.parse().
    Carries sheet name, header position, column indices, and period.
    """

    sheet_name:    str
    header_row:    int              # 1-based Excel row number
    nett_col:      int              # 1-based column index
    name_col:      int
    company_col:   int
    component_cols: list[int]       # 1-based column indices for each wage component
    period:        str              # YYYYMM


# ─── Validation Output ────────────────────────────────────────────────────────

@dataclass
class EBankingValidationFinding:
    """A single governance finding produced by EBankingValidator."""

    category:         str            # e.g. "STRUCTURE", "COLUMN", "COMPONENT"
    severity:         str            # "BLOCKER" | "CRITICAL" | "WARNING"
    message:          str
    suggested_action: str
    column_name:      str = ""
    row_number:       int = -1


@dataclass
class EBankingValidationResult:
    """Aggregate validation output."""

    is_valid:         bool
    blocker_errors:   list[EBankingValidationFinding] = field(default_factory=list)
    critical_errors:  list[EBankingValidationFinding] = field(default_factory=list)
    warnings:         list[EBankingValidationFinding] = field(default_factory=list)

    @property
    def has_issues(self) -> bool:
        return bool(
            self.blocker_errors or self.critical_errors or self.warnings
        )

    @property
    def issue_count(self) -> int:
        return (
            len(self.blocker_errors)
            + len(self.critical_errors)
            + len(self.warnings)
        )


# ─── Calculation / Classification Output ──────────────────────────────────────

@dataclass
class EBankingTransactionRow:
    """
    One processed employee transaction row.
    Produced by EBankingCalculator after currency classification.
    """

    company:      str
    employee_name: str
    nett_wages:   float          # original NETT WAGES value from source
    net_wages:    float          # calculated from component columns
    currency:     str            # "SGD" | "USD"
    mode:         str            # "Bank"
    check:        bool           # net_wages == nett_wages (rounded)
    row_number:   int            # source sheet row (1-based)
    component_formula_refs: list[str]   # e.g. ["B5", "C5", ...]


# ─── Reconciliation Output ────────────────────────────────────────────────────

@dataclass
class EBankingReconciliationResult:
    """Treasury reconciliation metrics over the full employee dataset."""

    success_count:       int
    failure_count:       int
    total_count:         int
    success_rate_pct:    float
    failed_rows:         list[EBankingTransactionRow] = field(default_factory=list)

    @property
    def has_failures(self) -> bool:
        return self.failure_count > 0


# ─── Summary Output ───────────────────────────────────────────────────────────

@dataclass
class EBankingSummaryRow:
    """One row of the company/currency summary aggregation."""

    company:              str
    currency:             str
    net_amount_payable:   float
    transaction_count:    int


# ─── Processor Output (top-level result) ──────────────────────────────────────

@dataclass
class EBankingProcessingResult:
    """
    Complete output of EBankingProcessor.execute().
    Consumed by the page renderer — no business logic in the renderer.
    """

    # ── Core data ─────────────────────────────────────────────────
    parse_metadata:        EBankingParseMetadata
    validation_result:     EBankingValidationResult
    transaction_rows:      list[EBankingTransactionRow]
    reconciliation_result: EBankingReconciliationResult
    summary_rows:          list[EBankingSummaryRow]

    # ── Export ────────────────────────────────────────────────────
    workbook_bytes:        Optional[bytes]     # None if export failed
    output_filename:       str
    period:                str

    # ── Audit ─────────────────────────────────────────────────────
    audit_entries:         list[dict[str, str]] = field(default_factory=list)

    # ── Workflow state ────────────────────────────────────────────
    workflow_state:        str = "IDLE"        # IDLE | PROCESSING | REVIEW_PENDING | APPROVAL_PENDING | VALIDATION_FAILED

    # ── Error passthrough ─────────────────────────────────────────
    error:                 Optional[str] = None

    # ── Derived KPIs ──────────────────────────────────────────────

    @property
    def employee_count(self) -> int:
        return len(self.transaction_rows)

    @property
    def company_count(self) -> int:
        seen: set[str] = set()
        for row in self.transaction_rows:
            seen.add(row.company)
        return len(seen)

    @property
    def transaction_count(self) -> int:
        return sum(s.transaction_count for s in self.summary_rows)

    @property
    def total_net_pay(self) -> float:
        return sum(s.net_amount_payable for s in self.summary_rows)

    @property
    def reconciliation_success_rate(self) -> float:
        return self.reconciliation_result.success_rate_pct

    @property
    def reconciliation_failure_count(self) -> int:
        return self.reconciliation_result.failure_count

    @property
    def currency_distribution(self) -> dict[str, int]:
        dist: dict[str, int] = {}
        for row in self.transaction_rows:
            dist[row.currency] = dist.get(row.currency, 0) + 1
        return dist
