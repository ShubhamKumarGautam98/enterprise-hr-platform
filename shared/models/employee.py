"""
shared/models/employee.py
──────────────────────────
Employee domain model.

Contains all employee-related enums and the canonical EmployeeRecord.

NO business logic. NO calculations. Pure data container.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
from typing import Optional


# ════════════════════════════════════════════════════════════════════
# EMPLOYEE ENUMS
# ════════════════════════════════════════════════════════════════════

class EmploymentStatus(str, Enum):
    ACTIVE     = "active"
    INACTIVE   = "inactive"
    TERMINATED = "terminated"
    ON_LEAVE   = "on_leave"


class EmploymentType(str, Enum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT  = "contract"
    INTERN    = "intern"


# ════════════════════════════════════════════════════════════════════
# EMPLOYEE RECORD
# ════════════════════════════════════════════════════════════════════

@dataclass
class EmployeeRecord:
    """Canonical internal employee model."""

    # Identity
    employee_id:         str
    full_name:           str
    first_name:          str
    last_name:           str
    national_id:         str
    date_of_birth:       date
    nationality:         str                        # ISO 3166-1 alpha-3
    gender:              Optional[str]              = None  # M / F / U

    # Employment
    employment_status:   EmploymentStatus           = EmploymentStatus.ACTIVE
    employment_type:     EmploymentType             = EmploymentType.FULL_TIME
    hire_date:           Optional[date]             = None
    termination_date:    Optional[date]             = None

    # Organisation
    company_id:          str                        = ""
    department:          str                        = ""
    job_title:           str                        = ""
    cost_center:         Optional[str]              = None
    manager_id:          Optional[str]              = None

    # Location
    work_country:        str                        = ""    # ISO 3166-1 alpha-3
    work_location:       Optional[str]              = None

    # Bank / disbursement
    bank_code:           Optional[str]              = None
    bank_account_number: Optional[str]              = None
    currency:            str                        = ""    # ISO 4217

    # Audit
    created_at:          datetime                   = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at:          datetime                   = field(default_factory=lambda: datetime.now(timezone.utc))
    source_system:       str                        = ""
    metadata:            dict                       = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "employee_id":          self.employee_id,
            "full_name":            self.full_name,
            "first_name":           self.first_name,
            "last_name":            self.last_name,
            "national_id":          self.national_id,
            "date_of_birth":        self.date_of_birth.isoformat() if self.date_of_birth else None,
            "nationality":          self.nationality,
            "gender":               self.gender,
            "employment_status":    self.employment_status.value,
            "employment_type":      self.employment_type.value,
            "hire_date":            self.hire_date.isoformat() if self.hire_date else None,
            "termination_date":     self.termination_date.isoformat() if self.termination_date else None,
            "company_id":           self.company_id,
            "department":           self.department,
            "job_title":            self.job_title,
            "cost_center":          self.cost_center,
            "manager_id":           self.manager_id,
            "work_country":         self.work_country,
            "work_location":        self.work_location,
            "bank_code":            self.bank_code,
            "bank_account_number":  self.bank_account_number,
            "currency":             self.currency,
            "created_at":           self.created_at.isoformat(),
            "updated_at":           self.updated_at.isoformat(),
            "source_system":        self.source_system,
            "metadata":             self.metadata,
        }
