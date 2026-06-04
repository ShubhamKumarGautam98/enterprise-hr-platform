"""
shared/contracts/reconciliation_contract.py
────────────────────────────────────────────
Standardized reconciliation contract.

Defines the structural contract for reconciliation batch metadata.
No reconciliation logic. No variance processing. Pure data contract.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


class ReconciliationStatus(str, Enum):
    PENDING     = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED   = "completed"
    FAILED      = "failed"
    REQUIRES_REVIEW = "requires_review"


class ReconciliationSource(str, Enum):
    PAYROLL_PROVIDER = "payroll_provider"
    HR_SYSTEM        = "hr_system"
    BANK_STATEMENT   = "bank_statement"
    MANUAL_INPUT     = "manual_input"


@dataclass
class ReconciliationContract:
    """
    Metadata contract for a single reconciliation batch.

    Tracks identity, source systems, cycle, and status.
    Does NOT contain reconciliation logic or variance data.
    """
    reconciliation_id:  str
    workflow_id:        str
    country:            str
    payroll_cycle:      str                         # e.g. "2024-07"
    company_id:         str
    source_a:           ReconciliationSource
    source_b:           ReconciliationSource
    status:             ReconciliationStatus        = ReconciliationStatus.PENDING
    created_at:         datetime                    = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at:         datetime                    = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at:       Optional[datetime]          = None
    created_by:         str                         = ""
    approved_by:        Optional[str]               = None
    record_count_a:     int                         = 0     # row count from source A
    record_count_b:     int                         = 0     # row count from source B
    metadata:           dict                        = field(default_factory=dict)

    def touch(self) -> None:
        """Update the updated_at timestamp."""
        self.updated_at = datetime.now(timezone.utc)

    def mark_completed(self, approved_by: Optional[str] = None) -> None:
        self.status = ReconciliationStatus.COMPLETED
        self.completed_at = datetime.now(timezone.utc)
        self.approved_by = approved_by
        self.touch()

    def to_dict(self) -> dict:
        return {
            "reconciliation_id": self.reconciliation_id,
            "workflow_id":       self.workflow_id,
            "country":           self.country,
            "payroll_cycle":     self.payroll_cycle,
            "company_id":        self.company_id,
            "source_a":          self.source_a.value,
            "source_b":          self.source_b.value,
            "status":            self.status.value,
            "created_at":        self.created_at.isoformat(),
            "updated_at":        self.updated_at.isoformat(),
            "completed_at":      self.completed_at.isoformat() if self.completed_at else None,
            "created_by":        self.created_by,
            "approved_by":       self.approved_by,
            "record_count_a":    self.record_count_a,
            "record_count_b":    self.record_count_b,
            "metadata":          self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ReconciliationContract":
        return cls(
            reconciliation_id = data["reconciliation_id"],
            workflow_id       = data["workflow_id"],
            country           = data["country"],
            payroll_cycle     = data["payroll_cycle"],
            company_id        = data["company_id"],
            source_a          = ReconciliationSource(data["source_a"]),
            source_b          = ReconciliationSource(data["source_b"]),
            status            = ReconciliationStatus(data.get("status", "pending")),
            created_by        = data.get("created_by", ""),
            record_count_a    = data.get("record_count_a", 0),
            record_count_b    = data.get("record_count_b", 0),
            metadata          = data.get("metadata", {}),
        )