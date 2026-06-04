"""
core/staging/staging_session.py
─────────────────────────────────
Staging session data model and in-memory runtime store.

Defines the StagingBatch — the primary unit of staged data — and
StagingSessionStore, the in-process temporary storage for all active batches.

Design principles
──────────────────
- NO permanent persistence. All data lives in the Python process.
- StagingBatch is the bridge between validation output and preview input.
- One batch per (workflow_id, upload_id, payroll_cycle, dataset_type_id).
- Records are stored as plain dicts (serialised from domain models via .to_dict()).
  This keeps the session layer decoupled from model class changes.

Batch lifecycle
────────────────
    PENDING  →  STAGING  →  STAGED  →  READY_FOR_PREVIEW
                                     ↘  FAILED
                                     ↘  EXPIRED  (on session clear)
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from core.staging.staging_registry import StagingStatus


# ════════════════════════════════════════════════════════════════════
# STAGING BATCH  — primary runtime data unit
# ════════════════════════════════════════════════════════════════════

@dataclass
class StagingBatch:
    """
    A single staged dataset batch.

    Produced by StagingEngine after a validation-passing upload.
    Consumed by the preview engine (future) and workflow gates.

    Records are stored as serialised dicts so that this layer
    remains decoupled from domain model class definitions.
    """

    # ── Identity ─────────────────────────────────────────────────
    batch_id:         str                   = field(default_factory=lambda: str(uuid.uuid4()))
    dataset_type_id:  str                   = ""        # matches StagingDatasetType.dataset_type_id
    label:            str                   = ""        # human-readable label for UI

    # ── Linkage ──────────────────────────────────────────────────
    workflow_id:      str                   = ""
    upload_id:        Optional[str]         = None
    validation_id:    Optional[str]         = None
    payroll_cycle:    Optional[str]         = None      # YYYY-MM
    company_id:       str                   = ""
    country:          str                   = ""        # ISO 3166-1 alpha-3

    # ── Records ──────────────────────────────────────────────────
    records:          list[dict]            = field(default_factory=list)
    record_count:     int                   = 0         # maintained by engine

    # ── Validation summary snapshot ───────────────────────────────
    validation_summary: dict                = field(default_factory=dict)

    # ── Status ───────────────────────────────────────────────────
    status:           str                   = StagingStatus.PENDING
    failure_reason:   Optional[str]         = None

    # ── Timestamps ───────────────────────────────────────────────
    created_at:       datetime              = field(default_factory=lambda: datetime.now(timezone.utc))
    staged_at:        Optional[datetime]    = None
    preview_ready_at: Optional[datetime]    = None
    metadata:         dict                  = field(default_factory=dict)

    # ── Mutations ────────────────────────────────────────────────

    def set_records(self, records: list[dict]) -> None:
        """Replace the batch record list and sync the count."""
        self.records = records
        self.record_count = len(records)

    def append_records(self, records: list[dict]) -> None:
        """Append additional records to the batch."""
        self.records.extend(records)
        self.record_count = len(self.records)

    def mark_staged(self) -> None:
        self.status = StagingStatus.STAGED
        self.staged_at = datetime.now(timezone.utc)

    def mark_ready_for_preview(self) -> None:
        self.status = StagingStatus.READY_FOR_PREVIEW
        self.preview_ready_at = datetime.now(timezone.utc)

    def mark_failed(self, reason: str = "") -> None:
        self.status = StagingStatus.FAILED
        self.failure_reason = reason

    def mark_expired(self) -> None:
        self.status = StagingStatus.EXPIRED

    # ── Queries ──────────────────────────────────────────────────

    @property
    def is_preview_ready(self) -> bool:
        return self.status == StagingStatus.READY_FOR_PREVIEW

    @property
    def is_active(self) -> bool:
        return StagingStatus.is_active(self.status)

    @property
    def is_empty(self) -> bool:
        return self.record_count == 0

    def get_records_page(self, offset: int = 0, limit: int = 100) -> list[dict]:
        """Return a slice of records for paginated display."""
        return self.records[offset: offset + limit]

    def to_dict(self, include_records: bool = False) -> dict:
        """
        Serialise the batch.

        Parameters
        ----------
        include_records : Include full record list. False by default
                          to keep summary payloads lightweight.
        """
        d = {
            "batch_id":            self.batch_id,
            "dataset_type_id":     self.dataset_type_id,
            "label":               self.label,
            "workflow_id":         self.workflow_id,
            "upload_id":           self.upload_id,
            "validation_id":       self.validation_id,
            "payroll_cycle":       self.payroll_cycle,
            "company_id":          self.company_id,
            "country":             self.country,
            "record_count":        self.record_count,
            "validation_summary":  self.validation_summary,
            "status":              self.status,
            "failure_reason":      self.failure_reason,
            "created_at":          self.created_at.isoformat(),
            "staged_at":           self.staged_at.isoformat() if self.staged_at else None,
            "preview_ready_at":    self.preview_ready_at.isoformat() if self.preview_ready_at else None,
            "metadata":            self.metadata,
        }
        if include_records:
            d["records"] = self.records
        return d

    def to_summary_dict(self) -> dict:
        """Return a lightweight summary dict suitable for UI panels."""
        return {
            "batch_id":        self.batch_id,
            "dataset_type_id": self.dataset_type_id,
            "label":           self.label,
            "workflow_id":     self.workflow_id,
            "upload_id":       self.upload_id,
            "validation_id":   self.validation_id,
            "payroll_cycle":   self.payroll_cycle,
            "company_id":      self.company_id,
            "country":         self.country,
            "record_count":    self.record_count,
            "status":          self.status,
            "is_preview_ready": self.is_preview_ready,
            "staged_at":       self.staged_at.isoformat() if self.staged_at else None,
        }


# ════════════════════════════════════════════════════════════════════
# STAGING SESSION STORE  — in-process runtime storage
# ════════════════════════════════════════════════════════════════════

class StagingSessionStore:
    """
    In-process temporary store for all active StagingBatches.

    One store instance is held by StagingContext in Streamlit session_state.
    Provides indexed access by batch_id, workflow_id, upload_id,
    validation_id, and composite keys.

    NO disk I/O. NO database calls. Purely in-memory.
    """

    def __init__(self) -> None:
        # Primary store: batch_id → StagingBatch
        self._batches: dict[str, StagingBatch] = {}

        # Indexes for fast lookup (batch_id sets)
        self._by_workflow:   dict[str, set[str]] = {}   # workflow_id → {batch_ids}
        self._by_upload:     dict[str, set[str]] = {}   # upload_id   → {batch_ids}
        self._by_validation: dict[str, set[str]] = {}   # validation_id → {batch_ids}
        self._by_type:       dict[str, set[str]] = {}   # dataset_type_id → {batch_ids}

    # ── Write ─────────────────────────────────────────────────────

    def add(self, batch: StagingBatch) -> None:
        """Register a new batch and update all indexes."""
        self._batches[batch.batch_id] = batch
        self._index(batch.workflow_id,   self._by_workflow,   batch.batch_id)
        self._index(batch.dataset_type_id, self._by_type,     batch.batch_id)
        if batch.upload_id:
            self._index(batch.upload_id, self._by_upload, batch.batch_id)
        if batch.validation_id:
            self._index(batch.validation_id, self._by_validation, batch.batch_id)

    def update_indexes(self, batch: StagingBatch) -> None:
        """
        Re-sync indexes after a batch's linkage fields are mutated.

        Call after setting upload_id or validation_id post-construction.
        """
        if batch.upload_id:
            self._index(batch.upload_id, self._by_upload, batch.batch_id)
        if batch.validation_id:
            self._index(batch.validation_id, self._by_validation, batch.batch_id)

    def remove(self, batch_id: str) -> None:
        """Remove a batch and clean up indexes."""
        batch = self._batches.pop(batch_id, None)
        if not batch:
            return
        self._deindex(batch.workflow_id,     self._by_workflow,   batch_id)
        self._deindex(batch.dataset_type_id, self._by_type,       batch_id)
        if batch.upload_id:
            self._deindex(batch.upload_id,     self._by_upload,   batch_id)
        if batch.validation_id:
            self._deindex(batch.validation_id, self._by_validation, batch_id)

    def clear(self) -> None:
        """Wipe all batches and indexes."""
        self._batches.clear()
        self._by_workflow.clear()
        self._by_upload.clear()
        self._by_validation.clear()
        self._by_type.clear()

    # ── Read ──────────────────────────────────────────────────────

    def get(self, batch_id: str) -> Optional[StagingBatch]:
        return self._batches.get(batch_id)

    def get_by_workflow(self, workflow_id: str) -> list[StagingBatch]:
        ids = self._by_workflow.get(workflow_id, set())
        return [self._batches[bid] for bid in ids if bid in self._batches]

    def get_by_upload(self, upload_id: str) -> list[StagingBatch]:
        ids = self._by_upload.get(upload_id, set())
        return [self._batches[bid] for bid in ids if bid in self._batches]

    def get_by_validation(self, validation_id: str) -> list[StagingBatch]:
        ids = self._by_validation.get(validation_id, set())
        return [self._batches[bid] for bid in ids if bid in self._batches]

    def get_by_type(self, dataset_type_id: str) -> list[StagingBatch]:
        ids = self._by_type.get(dataset_type_id, set())
        return [self._batches[bid] for bid in ids if bid in self._batches]

    def get_latest_for_workflow(self, workflow_id: str) -> Optional[StagingBatch]:
        """Return the most recently created batch for a workflow."""
        batches = self.get_by_workflow(workflow_id)
        return max(batches, key=lambda b: b.created_at, default=None)

    def get_preview_ready_for_workflow(self, workflow_id: str) -> list[StagingBatch]:
        """Return all READY_FOR_PREVIEW batches for a workflow."""
        return [
            b for b in self.get_by_workflow(workflow_id)
            if b.is_preview_ready
        ]

    def all_batches(self) -> list[StagingBatch]:
        return list(self._batches.values())

    def batch_count(self) -> int:
        return len(self._batches)

    def has_any(self) -> bool:
        return bool(self._batches)

    # ── Internal helpers ─────────────────────────────────────────

    @staticmethod
    def _index(key: str, index: dict[str, set], value: str) -> None:
        if key:
            index.setdefault(key, set()).add(value)

    @staticmethod
    def _deindex(key: str, index: dict[str, set], value: str) -> None:
        if key and key in index:
            index[key].discard(value)
            if not index[key]:
                del index[key]