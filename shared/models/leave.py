"""
shared/models/leave.py
───────────────────────
Leave domain model.

Contains all leave-related enums and the canonical LeaveRecord.

NO business logic. NO entitlement calculations. Pure data container.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
from typing import Optional


# ════════════════════════════════════════════════════════════════════
# LEAVE ENUMS
# ════════════════════════════════════════════════════════════════════

class LeaveType(str, Enum):
    ANNUAL          = "annual"
    MEDICAL         = "medical"
    CHILDCARE       = "childcare"
    MATERNITY       = "maternity"
    PATERNITY       = "paternity"
    COMPASSIONATE   = "compassionate"
    UNPAID          = "unpaid"
    HOSPITALISATION = "hospitalisation"
    OTHER           = "other"


class LeaveStatus(str, Enum):
    PENDING   = "pending"
    APPROVED  = "approved"
    REJECTED  = "rejected"
    CANCELLED = "cancelled"


# ════════════════════════════════════════════════════════════════════
# LEAVE RECORD
# ════════════════════════════════════════════════════════════════════

@dataclass
class LeaveRecord:
    """Canonical internal leave model."""

    leave_record_id: str
    employee_id:     str
    company_id:      str
    country:         str
    leave_type:      LeaveType
    leave_status:    LeaveStatus
    start_date:      date
    end_date:        date
    days_taken:      float
    is_unpaid:       bool                           = False

    # Balance snapshot — point-in-time; not calculated here
    balance_before:  Optional[float]                = None
    balance_after:   Optional[float]                = None

    # Payroll linkage
    payroll_cycle:   Optional[str]                  = None

    # Approval
    applied_by:      str                            = ""
    approved_by:     Optional[str]                  = None
    applied_at:      Optional[datetime]             = None
    approved_at:     Optional[datetime]             = None
    remarks:         Optional[str]                  = None

    # Audit
    created_at:      datetime                       = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at:      datetime                       = field(default_factory=lambda: datetime.now(timezone.utc))
    source_system:   str                            = ""
    metadata:        dict                           = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "leave_record_id": self.leave_record_id,
            "employee_id":     self.employee_id,
            "company_id":      self.company_id,
            "country":         self.country,
            "leave_type":      self.leave_type.value,
            "leave_status":    self.leave_status.value,
            "start_date":      self.start_date.isoformat(),
            "end_date":        self.end_date.isoformat(),
            "days_taken":      self.days_taken,
            "is_unpaid":       self.is_unpaid,
            "balance_before":  self.balance_before,
            "balance_after":   self.balance_after,
            "payroll_cycle":   self.payroll_cycle,
            "applied_by":      self.applied_by,
            "approved_by":     self.approved_by,
            "applied_at":      self.applied_at.isoformat() if self.applied_at else None,
            "approved_at":     self.approved_at.isoformat() if self.approved_at else None,
            "remarks":         self.remarks,
            "created_at":      self.created_at.isoformat(),
            "updated_at":      self.updated_at.isoformat(),
            "source_system":   self.source_system,
            "metadata":        self.metadata,
        }
