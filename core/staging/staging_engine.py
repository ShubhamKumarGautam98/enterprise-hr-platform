"""
core/staging/staging_engine.py
────────────────────────────────
Central staging orchestration engine.

The StagingEngine is the single entry point for all staging operations.
It connects:
    - StagingRegistry   (dataset type definitions)
    - StagingSession    (StagingBatch data model)
    - StagingContext    (Streamlit session persistence)
    - ValidationContext (validation status gating)
    - WorkflowContext   (workflow linkage)

Runtime flow
────────────
    Upload (raw file)
        ↓
    Adapter normalization → list[DomainRecord]
        ↓
    ValidationEngine.validate_upload() → ValidationResult
        ↓
    StagingEngine.stage_validated_records()   ← THIS LAYER
        ↓
    StagingBatch(status=READY_FOR_PREVIEW)
        ↓
    Preview Engine  [future]

Usage from a workflow page
──────────────────────────
    from core.staging.staging_engine import StagingEngine

    engine = StagingEngine()

    # After adapter normalization + validation pass:
    batch = engine.stage_validated_records(
        records          = normalized_payroll_records,   # list[PayrollRecord]
        dataset_type_id  = "PAYROLL_INPUT_RECORDS",
        workflow_id      = "payroll_input_creation",
        upload_id        = upload_record.upload_id,
        validation_id    = validation_result.validation_id,
        validation_summary = val_summary.to_dict(),
        payroll_cycle    = "2024-07",
        company_id       = "SG-TECH-001",
        country          = "SGP",
    )

    if batch.is_preview_ready:
        workflow_engine.next_step()

Architecture rules
───────────────────
- NO business calculations.
- NO payroll/leave/reconciliation logic.
- NO permanent persistence.
- All state lives in Streamlit session_state via StagingContext.
- Records stored as plain dicts (via .to_dict()) — model-agnostic.
"""

from __future__ import annotations

import uuid
from typing import Any, Optional

from core.staging.staging_registry import (
    StagingStatus,
    StagingDatasetType,
    get_dataset_type,
    get_dataset_types_for_workflow,
    WORKFLOW_STAGING_MAP,
)
from core.staging.staging_session import StagingBatch
from core.staging.staging_context import (
    init_staging_session,
    register_batch,
    update_batch,
    get_batch,
    get_batches_for_workflow,
    get_batches_for_upload,
    get_batches_for_validation,
    get_latest_batch_for_workflow,
    get_staging_status,
    staging_is_preview_ready,
    get_staging_summary,
    clear_staging_session,
)


class StagingEngine:
    """
    Orchestrates the staging lifecycle for normalized dataset batches.

    Instantiate once per page render cycle or per workflow step.
    All state persistence is delegated to StagingContext.
    """

    def __init__(self) -> None:
        init_staging_session()

    # ════════════════════════════════════════════════════════════════
    # PRIMARY STAGING ENTRY POINT
    # ════════════════════════════════════════════════════════════════

    def stage_validated_records(
        self,
        *,
        records:            list[Any],          # list of domain model instances
        dataset_type_id:    str,
        workflow_id:        str,
        upload_id:          Optional[str]   = None,
        validation_id:      Optional[str]   = None,
        validation_summary: dict            = None,
        payroll_cycle:      Optional[str]   = None,
        company_id:         str             = "",
        country:            str             = "",
        label:              Optional[str]   = None,
        metadata:           dict            = None,
    ) -> StagingBatch:
        """
        Stage a list of normalized domain model records.

        This is the primary method called after a successful validation run.
        Records are serialised via .to_dict() and stored in a StagingBatch,
        which is then persisted to the session via StagingContext.

        Parameters
        ----------
        records             : Normalized domain model instances (PayrollRecord,
                              EmployeeRecord, etc.). Must implement .to_dict().
        dataset_type_id     : StagingDatasetType identifier from the registry.
        workflow_id         : Active workflow identifier.
        upload_id           : UploadRecord.upload_id for traceability.
        validation_id       : ValidationResult.validation_id for traceability.
        validation_summary  : Serialised ValidationSummary dict to embed.
        payroll_cycle       : YYYY-MM payroll cycle (if applicable).
        company_id          : Legal entity identifier.
        country             : ISO 3166-1 alpha-3 country code.
        label               : Human-readable label override. Auto-derived if None.
        metadata            : Extra metadata to attach to the batch.

        Returns
        -------
        StagingBatch with status READY_FOR_PREVIEW on success,
        or FAILED if the dataset type is not registered.
        """
        # Resolve dataset type
        dataset_type = get_dataset_type(dataset_type_id)
        if dataset_type is None:
            return self._create_failed_batch(
                dataset_type_id = dataset_type_id,
                workflow_id     = workflow_id,
                reason          = f"Unknown dataset_type_id: '{dataset_type_id}'. "
                                  "Register it in staging_registry.py first.",
            )

        # Build the batch
        batch = StagingBatch(
            batch_id         = str(uuid.uuid4()),
            dataset_type_id  = dataset_type_id,
            label            = label or dataset_type.label,
            workflow_id      = workflow_id,
            upload_id        = upload_id,
            validation_id    = validation_id,
            payroll_cycle    = payroll_cycle,
            company_id       = company_id,
            country          = country,
            validation_summary = validation_summary or {},
            metadata         = metadata or {},
        )

        batch.status = StagingStatus.STAGING

        # Serialise records — model-agnostic via .to_dict()
        serialised = self._serialise_records(records)
        batch.set_records(serialised)

        # Advance status
        batch.mark_staged()
        batch.mark_ready_for_preview()

        # Persist
        register_batch(batch)
        return batch

    def stage_raw_dicts(
        self,
        *,
        records:            list[dict],
        dataset_type_id:    str,
        workflow_id:        str,
        upload_id:          Optional[str]   = None,
        validation_id:      Optional[str]   = None,
        validation_summary: dict            = None,
        payroll_cycle:      Optional[str]   = None,
        company_id:         str             = "",
        country:            str             = "",
        label:              Optional[str]   = None,
        metadata:           dict            = None,
    ) -> StagingBatch:
        """
        Stage pre-serialised record dicts directly.

        Use when records are already in dict form (e.g. from a CSV parser
        that produces row dicts before adapter normalization).
        """
        dataset_type = get_dataset_type(dataset_type_id)
        if dataset_type is None:
            return self._create_failed_batch(
                dataset_type_id = dataset_type_id,
                workflow_id     = workflow_id,
                reason          = f"Unknown dataset_type_id: '{dataset_type_id}'.",
            )

        batch = StagingBatch(
            batch_id         = str(uuid.uuid4()),
            dataset_type_id  = dataset_type_id,
            label            = label or dataset_type.label,
            workflow_id      = workflow_id,
            upload_id        = upload_id,
            validation_id    = validation_id,
            payroll_cycle    = payroll_cycle,
            company_id       = company_id,
            country          = country,
            validation_summary = validation_summary or {},
            metadata         = metadata or {},
        )

        batch.status = StagingStatus.STAGING
        batch.set_records(records)
        batch.mark_staged()
        batch.mark_ready_for_preview()

        register_batch(batch)
        return batch

    # ════════════════════════════════════════════════════════════════
    # BATCH MANAGEMENT
    # ════════════════════════════════════════════════════════════════

    def get_batch(self, batch_id: str) -> Optional[StagingBatch]:
        """Return a StagingBatch by ID, or None."""
        return get_batch(batch_id)

    def get_batches_for_workflow(self, workflow_id: str) -> list[StagingBatch]:
        """Return all staging batches for a workflow."""
        return get_batches_for_workflow(workflow_id)

    def get_latest_batch(self, workflow_id: str) -> Optional[StagingBatch]:
        """Return the most recently staged batch for a workflow."""
        return get_latest_batch_for_workflow(workflow_id)

    def get_batches_for_upload(self, upload_id: str) -> list[StagingBatch]:
        """Return all batches linked to an upload_id."""
        return get_batches_for_upload(upload_id)

    def get_batches_for_validation(self, validation_id: str) -> list[StagingBatch]:
        """Return all batches linked to a validation_id."""
        return get_batches_for_validation(validation_id)

    def fail_batch(self, batch_id: str, reason: str = "") -> Optional[StagingBatch]:
        """Mark a batch as FAILED."""
        batch = get_batch(batch_id)
        if batch:
            batch.mark_failed(reason)
            update_batch(batch)
        return batch

    def expire_workflow_batches(self, workflow_id: str) -> int:
        """
        Mark all batches for a workflow as EXPIRED and remove them.

        Call when a workflow is reset or cancelled.
        Returns the number of batches expired.
        """
        batches = get_batches_for_workflow(workflow_id)
        clear_staging_session(workflow_id)
        return len(batches)

    # ════════════════════════════════════════════════════════════════
    # STATUS & READINESS QUERIES
    # ════════════════════════════════════════════════════════════════

    def get_status(self, workflow_id: str) -> str:
        """Return the staging status for a workflow's latest batch."""
        return get_staging_status(workflow_id)

    def is_preview_ready(self, workflow_id: str) -> bool:
        """Return True if the workflow has a READY_FOR_PREVIEW batch."""
        return staging_is_preview_ready(workflow_id)

    def get_summary(self, workflow_id: str) -> Optional[dict]:
        """Return a lightweight summary dict for the workflow's latest batch."""
        return get_staging_summary(workflow_id)

    def get_expected_dataset_types(self, workflow_id: str) -> list[StagingDatasetType]:
        """Return the dataset types registered for a given workflow."""
        return get_dataset_types_for_workflow(workflow_id)

    # ════════════════════════════════════════════════════════════════
    # WORKFLOW GATING
    # ════════════════════════════════════════════════════════════════

    def build_step_validator(self, workflow_id: str):
        """
        Return a WorkflowController-compatible validator callable.

        Delegates to StagingContext.build_staging_validator().

        Usage:
            engine.register_step_validator("review", staging.build_step_validator(wf_id))
        """
        from core.staging.staging_context import build_staging_validator
        return build_staging_validator(workflow_id)

    # ════════════════════════════════════════════════════════════════
    # UI DATA PROVIDERS
    # ════════════════════════════════════════════════════════════════

    def get_ui_batch_summaries(self, workflow_id: str) -> list[dict]:
        """
        Return a list of summary dicts for all batches of a workflow.

        Ready for rendering in staging status panels or data preview cards.
        """
        return [b.to_summary_dict() for b in get_batches_for_workflow(workflow_id)]

    def get_ui_records_page(
        self,
        batch_id: str,
        offset:   int = 0,
        limit:    int = 100,
    ) -> list[dict]:
        """
        Return a paginated slice of records from a batch.

        Suitable for data grid / table rendering without loading the
        full record list into the Streamlit render cycle.
        """
        batch = get_batch(batch_id)
        return batch.get_records_page(offset, limit) if batch else []

    def get_ui_status_badge(self, workflow_id: str) -> tuple[str, str]:
        """
        Return (badge_css_class, status_text) for a workflow's staging status.

        Mirrors WorkflowEngine.get_ui_status_badge() for consistent UI patterns.
        """
        from core.staging.staging_context import get_staging_status_badge
        return get_staging_status_badge(workflow_id)

    # ════════════════════════════════════════════════════════════════
    # FACTORY CLASSMETHOD
    # ════════════════════════════════════════════════════════════════

    @classmethod
    def for_workflow(cls, workflow_id: str) -> "StagingEngine":
        """
        Convenience factory returning an engine instance.

        Mirrors WorkflowEngine.for_workflow() for consistent API patterns.
        """
        return cls()

    # ════════════════════════════════════════════════════════════════
    # INTERNAL HELPERS
    # ════════════════════════════════════════════════════════════════

    @staticmethod
    def _serialise_records(records: list[Any]) -> list[dict]:
        """
        Serialise domain model instances to plain dicts.

        Calls .to_dict() on each record. Falls back to the raw object
        if it is already a dict or does not implement .to_dict().
        """
        serialised: list[dict] = []
        for rec in records:
            if isinstance(rec, dict):
                serialised.append(rec)
            elif hasattr(rec, "to_dict") and callable(rec.to_dict):
                serialised.append(rec.to_dict())
            else:
                # Last resort — should not happen with canonical models
                serialised.append({"_raw": str(rec)})
        return serialised

    @staticmethod
    def _create_failed_batch(
        dataset_type_id: str,
        workflow_id:     str,
        reason:          str,
    ) -> StagingBatch:
        """Create and register a FAILED batch for error surfacing."""
        from core.staging.staging_context import register_batch as _register
        batch = StagingBatch(
            dataset_type_id = dataset_type_id,
            workflow_id     = workflow_id,
        )
        batch.mark_failed(reason)
        _register(batch)
        return batch


# ════════════════════════════════════════════════════════════════════
# MODULE-LEVEL CONVENIENCE FUNCTIONS
# ════════════════════════════════════════════════════════════════════

def stage_records(
    records:            list[Any],
    dataset_type_id:    str,
    workflow_id:        str,
    upload_id:          Optional[str] = None,
    validation_id:      Optional[str] = None,
    validation_summary: dict          = None,
    payroll_cycle:      Optional[str] = None,
    company_id:         str           = "",
    country:            str           = "",
) -> StagingBatch:
    """
    Module-level shortcut for staging normalized records.

    Equivalent to: StagingEngine().stage_validated_records(...)
    """
    engine = StagingEngine()
    return engine.stage_validated_records(
        records            = records,
        dataset_type_id    = dataset_type_id,
        workflow_id        = workflow_id,
        upload_id          = upload_id,
        validation_id      = validation_id,
        validation_summary = validation_summary,
        payroll_cycle      = payroll_cycle,
        company_id         = company_id,
        country            = country,
    )


def get_staging_status_for_workflow(workflow_id: str) -> str:
    """Module-level shortcut to get staging status without the full engine."""
    return get_staging_status(workflow_id)


def workflow_is_staging_ready(workflow_id: str) -> bool:
    """Module-level shortcut to check READY_FOR_PREVIEW status."""
    return staging_is_preview_ready(workflow_id)