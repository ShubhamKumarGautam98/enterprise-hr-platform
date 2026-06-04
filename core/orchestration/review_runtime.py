"""
core/orchestration/review_runtime.py
──────────────────────────────────────
Review Runtime — operational review coordination engine.

ReviewRuntime coordinates the review lifecycle for workflows within the
HR Operations Platform. It manages review records, reviewer assignment,
commentary, escalation, and review completion.

Architecture rule
─────────────────
ReviewRuntime controls review coordination only.
WorkflowStateRuntime governs all lifecycle state transitions.
RuntimeController orchestrates both and maintains separation of concerns.

Review lifecycle
────────────────
PENDING → IN_REVIEW → REVIEW_COMPLETED

RuntimeController integrations:
- initialize_review()  → creates PENDING record; assigns default reviewer
- start_review()       → IN_REVIEW; triggers WorkflowState REVIEW_PENDING → UNDER_REVIEW
- add_comment()        → appends reviewer comment (no state change)
- escalate_review()    → records escalation reason (no state change)
- complete_review()    → REVIEW_COMPLETED; triggers WorkflowState UNDER_REVIEW → APPROVAL_PENDING
- reset_review()       → clears record for workflow reset
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


# ════════════════════════════════════════════════════════════════════
# REVIEW STATUS ENUM
# ════════════════════════════════════════════════════════════════════

class ReviewStatus(str, Enum):
    PENDING          = "PENDING"
    IN_REVIEW        = "IN_REVIEW"
    REVIEW_COMPLETED = "REVIEW_COMPLETED"
    ESCALATED        = "ESCALATED"


# ════════════════════════════════════════════════════════════════════
# REVIEW RECORD
# ════════════════════════════════════════════════════════════════════

@dataclass
class ReviewRecord:
    """
    Operational review coordination record for a single workflow.

    Carries reviewer identity, status, comments, escalation metadata,
    and a full audit trail.
    """

    workflow_id:        str

    review_status:      ReviewStatus = ReviewStatus.PENDING

    assigned_reviewer:  str = ""

    review_comments:    list[str] = field(default_factory=list)

    escalation_reason:  str = ""

    started_at:         Optional[datetime] = None

    completed_at:       Optional[datetime] = None

    updated_by:         str = ""

    updated_at:         datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    def to_dict(self) -> dict:
        """Serialize to a plain dict for UI components and pipeline snapshots."""
        return {
            "workflow_id":       self.workflow_id,
            "review_status":     self.review_status.value,
            "assigned_reviewer": self.assigned_reviewer,
            "review_comments":   self.review_comments,
            "escalation_reason": self.escalation_reason,
            "started_at": (
                self.started_at.isoformat() if self.started_at else ""
            ),
            "completed_at": (
                self.completed_at.isoformat() if self.completed_at else ""
            ),
            "updated_by": self.updated_by,
            "updated_at": self.updated_at.isoformat(),
        }


# ════════════════════════════════════════════════════════════════════
# REVIEW RUNTIME ENGINE
# ════════════════════════════════════════════════════════════════════

class ReviewRuntime:
    """
    Operational review coordination engine.

    Manages ReviewRecords keyed by workflow_id. All methods are pure
    coordination — no lifecycle transitions occur here.
    WorkflowStateRuntime governs those transitions via RuntimeController.

    Persisted in st.session_state under key:
        ``review_runtime::{workflow_id}``
    """

    def __init__(self) -> None:
        self._reviews: dict[str, ReviewRecord] = {}

    # ── Initialization ───────────────────────────────────────────────

    def initialize_review(
        self,
        workflow_id: str,
    ) -> ReviewRecord:
        """
        Ensure a ReviewRecord exists for the given workflow.

        Idempotent — calling multiple times returns the same record.
        Status starts at PENDING.
        """
        if workflow_id not in self._reviews:
            self._reviews[workflow_id] = ReviewRecord(
                workflow_id   = workflow_id,
                review_status = ReviewStatus.PENDING,
            )
        return self._reviews[workflow_id]

    # ── Read ─────────────────────────────────────────────────────────

    def get_review(
        self,
        workflow_id: str,
    ) -> Optional[ReviewRecord]:
        """Return the ReviewRecord for a workflow, or None if not initialized."""
        return self._reviews.get(workflow_id)

    # ── Reviewer assignment ──────────────────────────────────────────

    def assign_reviewer(
        self,
        *,
        workflow_id: str,
        reviewer:    str,
        updated_by:  str = "",
    ) -> ReviewRecord:
        """
        Assign a reviewer to the workflow without changing review status.

        Parameters
        ----------
        workflow_id : Workflow identifier.
        reviewer    : Reviewer identity or role name.
        updated_by  : Actor triggering this change.
        """
        record = self.initialize_review(workflow_id)
        record.assigned_reviewer = reviewer
        record.updated_by        = updated_by
        record.updated_at        = datetime.now(timezone.utc)
        return record

    # ── Lifecycle: Start review ──────────────────────────────────────

    def start_review(
        self,
        *,
        workflow_id: str,
        updated_by:  str = "",
    ) -> ReviewRecord:
        """
        Mark the review as actively in progress (IN_REVIEW).

        WorkflowStateRuntime must transition REVIEW_PENDING → UNDER_REVIEW
        after calling this method (orchestrated by RuntimeController).

        Parameters
        ----------
        workflow_id : Workflow identifier.
        updated_by  : Actor triggering this change.
        """
        record = self.initialize_review(workflow_id)
        record.review_status = ReviewStatus.IN_REVIEW
        record.started_at    = datetime.now(timezone.utc)
        record.updated_by    = updated_by
        record.updated_at    = datetime.now(timezone.utc)
        return record

    # ── Comments ─────────────────────────────────────────────────────

    def add_comment(
        self,
        *,
        workflow_id: str,
        comment:     str,
        updated_by:  str = "",
    ) -> ReviewRecord:
        """
        Append a reviewer comment without changing review status.

        Parameters
        ----------
        workflow_id : Workflow identifier.
        comment     : Comment text to append.
        updated_by  : Actor adding the comment.
        """
        record = self.initialize_review(workflow_id)
        record.review_comments.append(comment)
        record.updated_by = updated_by
        record.updated_at = datetime.now(timezone.utc)
        return record

    # ── Escalation ───────────────────────────────────────────────────

    def escalate_review(
        self,
        *,
        workflow_id: str,
        reason:      str,
        updated_by:  str = "",
    ) -> ReviewRecord:
        """
        Record an escalation reason and set status to ESCALATED.

        Parameters
        ----------
        workflow_id : Workflow identifier.
        reason      : Human-readable escalation reason.
        updated_by  : Actor triggering the escalation.
        """
        record = self.initialize_review(workflow_id)
        record.review_status      = ReviewStatus.ESCALATED
        record.escalation_reason  = reason
        record.updated_by         = updated_by
        record.updated_at         = datetime.now(timezone.utc)
        return record

    # ── Lifecycle: Complete review ───────────────────────────────────

    def complete_review(
        self,
        *,
        workflow_id: str,
        updated_by:  str = "",
    ) -> ReviewRecord:
        """
        Mark the review as completed (REVIEW_COMPLETED).

        WorkflowStateRuntime must transition UNDER_REVIEW → APPROVAL_PENDING
        after calling this method (orchestrated by RuntimeController).

        Parameters
        ----------
        workflow_id : Workflow identifier.
        updated_by  : Actor completing the review.
        """
        record = self.initialize_review(workflow_id)
        record.review_status = ReviewStatus.REVIEW_COMPLETED
        record.completed_at  = datetime.now(timezone.utc)
        record.updated_by    = updated_by
        record.updated_at    = datetime.now(timezone.utc)
        return record

    # ── Reset ────────────────────────────────────────────────────────

    def reset_review(self, workflow_id: str) -> None:
        """
        Remove the ReviewRecord for a workflow.

        Called by RuntimeController.reset_workflow() to clear all runtime state.
        """
        self._reviews.pop(workflow_id, None)