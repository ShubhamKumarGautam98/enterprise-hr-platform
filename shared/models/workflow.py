"""
shared/models/workflow.py
──────────────────────────
Workflow domain model.

Contains the canonical WorkflowRecord — the audit/tracking record
for a workflow instance lifecycle. This is distinct from the runtime
WorkflowState managed by the workflow engine; WorkflowRecord is a
serialisable data snapshot for reporting and dashboards.

NO business logic. NO state mutation. Pure data container.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


# ════════════════════════════════════════════════════════════════════
# WORKFLOW RECORD
# ════════════════════════════════════════════════════════════════════

@dataclass
class WorkflowRecord:
    """
    Canonical internal workflow audit record.

    Represents a point-in-time snapshot of a workflow instance,
    used for dashboards, history views, and reporting engines.
    Distinct from WorkflowState (the live runtime object).
    """

    workflow_record_id: str                         = field(default_factory=lambda: str(uuid.uuid4()))
    workflow_id:        str                         = ""
    workflow_title:     str                         = ""
    company_id:         str                         = ""
    country:            str                         = ""
    payroll_cycle:      Optional[str]               = None
    status:             str                         = "not_started"
    current_step_id:    Optional[str]               = None
    total_steps:        int                         = 0
    completed_steps:    int                         = 0
    progress_percent:   float                       = 0.0
    started_at:         Optional[datetime]          = None
    completed_at:       Optional[datetime]          = None
    initiated_by:       str                         = ""
    metadata:           dict                        = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "workflow_record_id": self.workflow_record_id,
            "workflow_id":        self.workflow_id,
            "workflow_title":     self.workflow_title,
            "company_id":         self.company_id,
            "country":            self.country,
            "payroll_cycle":      self.payroll_cycle,
            "status":             self.status,
            "current_step_id":    self.current_step_id,
            "total_steps":        self.total_steps,
            "completed_steps":    self.completed_steps,
            "progress_percent":   self.progress_percent,
            "started_at":         self.started_at.isoformat() if self.started_at else None,
            "completed_at":       self.completed_at.isoformat() if self.completed_at else None,
            "initiated_by":       self.initiated_by,
            "metadata":           self.metadata,
        }
