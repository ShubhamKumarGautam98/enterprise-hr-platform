"""
core/orchestration/approval_runtime.py
────────────────────────────────────────
Approval Runtime — operational decision governance engine.

ApprovalRuntime is the SOLE authority for approval decisions within the
HR Operations Platform. It manages approval records, decision state
transitions, rejection handling, re-upload requests, and approval notes.

Architecture rule
─────────────────
Only ApprovalRuntime may finalize approval decisions.
WorkflowStateRuntime remains the lifecycle authority for state transitions.
RuntimeController orchestrates both — no business logic lives in the controller.

Approval lifecycle
──────────────────
NOT_STARTED → PENDING_APPROVAL → APPROVED
                               → REJECTED
                               → REUPLOAD_REQUESTED
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


# ════════════════════════════════════════════════════════════════════
# APPROVAL STATUS ENUM
# ════════════════════════════════════════════════════════════════════

class ApprovalStatus(str, Enum):
    NOT_STARTED        = "NOT_STARTED"
    PENDING_APPROVAL   = "PENDING_APPROVAL"
    APPROVED           = "APPROVED"
    REJECTED           = "REJECTED"
    REUPLOAD_REQUESTED = "REUPLOAD_REQUESTED"


# ════════════════════════════════════════════════════════════════════
# APPROVAL RECORD
# ════════════════════════════════════════════════════════════════════

@dataclass
class ApprovalRecord:
    """
    Immutable snapshot of approval state for a single workflow.

    Carries all approval decision metadata including audit trail,
    approver identity, notes, and timestamps.
    """

    workflow_id:      str

    approval_status:  ApprovalStatus = ApprovalStatus.NOT_STARTED

    approved_by:      str = ""

    approval_notes:   list[str] = field(default_factory=list)

    approved_at:      Optional[datetime] = None

    rejected_at:      Optional[datetime] = None

    rejection_reason: str = ""

    updated_by:       str = ""

    updated_at:       datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    # ── Serialization ────────────────────────────────────────────────

    def to_dict(self) -> dict:
        """
        Serialize the approval record to a plain dict.

        Suitable for passing to UI components and pipeline status snapshots.
        """
        return {
            "workflow_id":      self.workflow_id,
            "approval_status":  self.approval_status.value,
            "approved_by":      self.approved_by,
            "approval_notes":   self.approval_notes,
            "approved_at": (
                self.approved_at.isoformat()
                if self.approved_at
                else ""
            ),
            "rejected_at": (
                self.rejected_at.isoformat()
                if self.rejected_at
                else ""
            ),
            "rejection_reason": self.rejection_reason,
            "updated_by":       self.updated_by,
            "updated_at":       self.updated_at.isoformat(),
        }


# ════════════════════════════════════════════════════════════════════
# APPROVAL RUNTIME ENGINE
# ════════════════════════════════════════════════════════════════════

class ApprovalRuntime:
    """
    Operational approval decision engine.

    Manages approval records keyed by workflow_id. All decision methods
    are pure orchestration — no lifecycle transitions occur here.
    WorkflowStateRuntime governs those transitions via RuntimeController.

    Instantiated once per session via _get_or_create_approval_runtime()
    and stored in st.session_state under key:
        ``approval_runtime::{workflow_id}``
    """

    def __init__(self) -> None:
        self._approvals: dict[str, ApprovalRecord] = {}

    # ── Initialization ───────────────────────────────────────────────

    def initialize_approval(
        self,
        workflow_id: str,
    ) -> ApprovalRecord:
        """
        Ensure an ApprovalRecord exists for the given workflow.

        Idempotent — calling multiple times returns the same record.
        Sets status to PENDING_APPROVAL on first creation.

        Parameters
        ----------
        workflow_id : Workflow identifier.

        Returns
        -------
        ApprovalRecord for the workflow.
        """
        if workflow_id not in self._approvals:
            self._approvals[workflow_id] = ApprovalRecord(
                workflow_id     = workflow_id,
                approval_status = ApprovalStatus.PENDING_APPROVAL,
            )
        return self._approvals[workflow_id]

    # ── Read ─────────────────────────────────────────────────────────

    def get_approval(
        self,
        workflow_id: str,
    ) -> Optional[ApprovalRecord]:
        """
        Return the ApprovalRecord for a workflow, or None if not found.

        Parameters
        ----------
        workflow_id : Workflow identifier.
        """
        return self._approvals.get(workflow_id)

    # ── Decision: Approve ────────────────────────────────────────────

    def approve_workflow(
        self,
        *,
        workflow_id:  str,
        approved_by:  str,
        note:         str = "",
        updated_by:   str = "",
    ) -> ApprovalRecord:
        """
        Record an approval decision for the workflow.

        Sets approval_status → APPROVED, captures approver identity,
        timestamps the decision, and optionally appends an approval note.

        Parameters
        ----------
        workflow_id : Workflow identifier.
        approved_by : Identity of the approving user or role.
        note        : Optional approval note to append.
        updated_by  : Identity of the actor triggering this change.

        Returns
        -------
        Updated ApprovalRecord.
        """
        approval = self.initialize_approval(workflow_id)

        approval.approval_status = ApprovalStatus.APPROVED
        approval.approved_by     = approved_by
        approval.approved_at     = datetime.now(timezone.utc)

        if note:
            approval.approval_notes.append(note)

        approval.updated_by = updated_by
        approval.updated_at = datetime.now(timezone.utc)

        return approval

    # ── Decision: Reject ─────────────────────────────────────────────

    def reject_workflow(
        self,
        *,
        workflow_id: str,
        reason:      str,
        updated_by:  str = "",
    ) -> ApprovalRecord:
        """
        Record a rejection decision for the workflow.

        Sets approval_status → REJECTED and captures the rejection reason
        with a UTC timestamp.

        Parameters
        ----------
        workflow_id : Workflow identifier.
        reason      : Human-readable rejection reason for the audit trail.
        updated_by  : Identity of the actor triggering this change.

        Returns
        -------
        Updated ApprovalRecord.
        """
        approval = self.initialize_approval(workflow_id)

        approval.approval_status  = ApprovalStatus.REJECTED
        approval.rejection_reason = reason
        approval.rejected_at      = datetime.now(timezone.utc)
        approval.updated_by       = updated_by
        approval.updated_at       = datetime.now(timezone.utc)

        return approval

    # ── Decision: Request Re-upload ──────────────────────────────────

    def request_reupload(
        self,
        *,
        workflow_id: str,
        reason:      str,
        updated_by:  str = "",
    ) -> ApprovalRecord:
        """
        Request a re-upload for the workflow.

        Sets approval_status → REUPLOAD_REQUESTED and records the reason.
        Does not set rejected_at — this is a routing decision, not a rejection.

        Parameters
        ----------
        workflow_id : Workflow identifier.
        reason      : Human-readable reason for requesting re-upload.
        updated_by  : Identity of the actor triggering this change.

        Returns
        -------
        Updated ApprovalRecord.
        """
        approval = self.initialize_approval(workflow_id)

        approval.approval_status  = ApprovalStatus.REUPLOAD_REQUESTED
        approval.rejection_reason = reason
        approval.updated_by       = updated_by
        approval.updated_at       = datetime.now(timezone.utc)

        return approval

    # ── Notes ────────────────────────────────────────────────────────

    def add_approval_note(
        self,
        *,
        workflow_id: str,
        note:        str,
        updated_by:  str = "",
    ) -> ApprovalRecord:
        """
        Append an approval note to the record.

        Does not change approval_status. Used for commentary and
        audit trail enrichment independent of decision state.

        Parameters
        ----------
        workflow_id : Workflow identifier.
        note        : Note text to append.
        updated_by  : Identity of the actor adding the note.

        Returns
        -------
        Updated ApprovalRecord.
        """
        approval = self.initialize_approval(workflow_id)

        approval.approval_notes.append(note)
        approval.updated_by = updated_by
        approval.updated_at = datetime.now(timezone.utc)

        return approval

    # ── Reset ────────────────────────────────────────────────────────

    def reset_approval(self, workflow_id: str) -> None:
        """
        Remove the ApprovalRecord for a workflow.

        Called by RuntimeController.reset_workflow() to clear all runtime state.
        """
        self._approvals.pop(workflow_id, None)
