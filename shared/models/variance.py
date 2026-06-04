"""
shared/models/variance.py
──────────────────────────
Variance domain model.

Contains variance type enum and the canonical VarianceRecord —
the structural record for reconciliation discrepancies.

NO variance processing. NO calculation logic. Pure data container.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional


# ════════════════════════════════════════════════════════════════════
# VARIANCE ENUMS
# ════════════════════════════════════════════════════════════════════

class VarianceType(str, Enum):
    EMPLOYEE_MISSING = "employee_missing"
    AMOUNT_MISMATCH  = "amount_mismatch"
    FIELD_MISMATCH   = "field_mismatch"
    DUPLICATE_RECORD = "duplicate_record"
    EXTRA_RECORD     = "extra_record"


# ════════════════════════════════════════════════════════════════════
# VARIANCE RECORD
# ════════════════════════════════════════════════════════════════════

@dataclass
class VarianceRecord:
    """
    Canonical internal variance tracking record.

    Stores structural variance metadata only.
    NO variance processing or calculation logic.
    Produced by the reconciliation engine; consumed by review UIs.
    """

    variance_id:         str                        = field(default_factory=lambda: str(uuid.uuid4()))
    reconciliation_id:   str                        = ""
    employee_id:         Optional[str]              = None
    payroll_cycle:       str                        = ""
    country:             str                        = ""
    company_id:          str                        = ""
    variance_type:       VarianceType               = VarianceType.FIELD_MISMATCH
    field_name:          Optional[str]              = None
    value_source_a:      Optional[Any]              = None
    value_source_b:      Optional[Any]              = None
    is_resolved:         bool                       = False
    resolved_by:         Optional[str]              = None
    resolved_at:         Optional[datetime]         = None
    resolution_note:     Optional[str]              = None
    created_at:          datetime                   = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata:            dict                       = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "variance_id":        self.variance_id,
            "reconciliation_id":  self.reconciliation_id,
            "employee_id":        self.employee_id,
            "payroll_cycle":      self.payroll_cycle,
            "country":            self.country,
            "company_id":         self.company_id,
            "variance_type":      self.variance_type.value,
            "field_name":         self.field_name,
            "value_source_a":     self.value_source_a,
            "value_source_b":     self.value_source_b,
            "is_resolved":        self.is_resolved,
            "resolved_by":        self.resolved_by,
            "resolved_at":        self.resolved_at.isoformat() if self.resolved_at else None,
            "resolution_note":    self.resolution_note,
            "created_at":         self.created_at.isoformat(),
            "metadata":           self.metadata,
        }
