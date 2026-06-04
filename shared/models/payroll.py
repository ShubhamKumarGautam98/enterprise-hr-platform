"""
shared/models/payroll.py
─────────────────────────
Payroll domain model.

Contains all payroll-related enums and the canonical PayrollRecord.

NO business logic. NO calculations. NO country-specific rules.
Pure data container.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
from typing import Optional


# ════════════════════════════════════════════════════════════════════
# PAYROLL ENUMS
# ════════════════════════════════════════════════════════════════════

class PayrollStatus(str, Enum):
    DRAFT      = "draft"
    APPROVED   = "approved"
    PROCESSED  = "processed"
    PAID       = "paid"
    CANCELLED  = "cancelled"


# ════════════════════════════════════════════════════════════════════
# PAYROLL RECORD
# ════════════════════════════════════════════════════════════════════

@dataclass
class PayrollRecord:
    """Canonical internal payroll model."""

    # Identity
    payroll_record_id:   str
    employee_id:         str
    company_id:          str
    payroll_cycle:       str                        # YYYY-MM
    country:             str                        # ISO 3166-1 alpha-3
    currency:            str                        # ISO 4217
    payroll_provider:    str

    # Earnings — raw values, no derived calculations here
    basic_salary:        float                      = 0.0
    gross_salary:        float                      = 0.0
    allowances_total:    Optional[float]            = None
    overtime_pay:        Optional[float]            = None
    bonus:               Optional[float]            = None
    commission:          Optional[float]            = None

    # Deductions
    deductions_total:    float                      = 0.0
    employee_cpf:        Optional[float]            = None
    employer_cpf:        Optional[float]            = None
    income_tax:          Optional[float]            = None

    # Net
    net_salary:          float                      = 0.0

    # Leave adjustments
    unpaid_leave_days:   Optional[float]            = None
    unpaid_leave_amount: Optional[float]            = None

    # Payment
    payment_date:        Optional[date]             = None
    payment_method:      str                        = "bank_transfer"

    # Status & audit
    payroll_status:      PayrollStatus              = PayrollStatus.DRAFT
    processed_at:        Optional[datetime]         = None
    created_at:          datetime                   = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at:          datetime                   = field(default_factory=lambda: datetime.now(timezone.utc))
    source_system:       str                        = ""
    upload_id:           Optional[str]              = None
    metadata:            dict                       = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "payroll_record_id":    self.payroll_record_id,
            "employee_id":          self.employee_id,
            "company_id":           self.company_id,
            "payroll_cycle":        self.payroll_cycle,
            "country":              self.country,
            "currency":             self.currency,
            "payroll_provider":     self.payroll_provider,
            "basic_salary":         self.basic_salary,
            "gross_salary":         self.gross_salary,
            "allowances_total":     self.allowances_total,
            "overtime_pay":         self.overtime_pay,
            "bonus":                self.bonus,
            "commission":           self.commission,
            "deductions_total":     self.deductions_total,
            "employee_cpf":         self.employee_cpf,
            "employer_cpf":         self.employer_cpf,
            "income_tax":           self.income_tax,
            "net_salary":           self.net_salary,
            "unpaid_leave_days":    self.unpaid_leave_days,
            "unpaid_leave_amount":  self.unpaid_leave_amount,
            "payment_date":         self.payment_date.isoformat() if self.payment_date else None,
            "payment_method":       self.payment_method,
            "payroll_status":       self.payroll_status.value,
            "processed_at":         self.processed_at.isoformat() if self.processed_at else None,
            "created_at":           self.created_at.isoformat(),
            "updated_at":           self.updated_at.isoformat(),
            "source_system":        self.source_system,
            "upload_id":            self.upload_id,
            "metadata":             self.metadata,
        }
