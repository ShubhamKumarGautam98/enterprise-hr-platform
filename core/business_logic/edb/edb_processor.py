"""
core/business_logic/edb/edb_processor.py
──────────────────────────────────────────
Enterprise EDB Runtime Orchestration Layer.

Responsibility
──────────────
Orchestrate the full EDB processing pipeline by coordinating the four
business logic layers (Validator → Classifier → Summary → Exporter)
and mapping their outputs to the top-level EDBProcessingResult contract.

This module is the ONLY entry point the workspace page calls. It
abstracts the pipeline entirely so the page contains zero business logic.

Execution pipeline
──────────────────
1. validate()    → EDBValidationResult  (governance gate)
2. classify()    → enriched DataFrame   (business rules)
3. summarise()   → summary + working    (aggregation)
4. export()      → BytesIO workbook     (export artifact)
5. route()       → workflow_state       (lifecycle routing)

Workflow state routing rules
────────────────────────────
BLOCKER errors present    → VALIDATION_FAILED
CRITICAL errors present   → REVIEW_PENDING
No blocking issues        → APPROVAL_PENDING

Design rules
────────────
- NO Streamlit imports or references.
- NO UI rendering — orchestration only.
- Defensive: if any stage fails unexpectedly, returns a safe partial
  EDBProcessingResult with VALIDATION_FAILED state rather than raising.
- EDBProcessor is stateless; the workspace page manages session persistence.

Future extensibility
────────────────────
- Accept `workflow_id: str` to tag results for RuntimeController routing.
- Add `audit_trail: list[AuditEvent]` to EDBProcessingResult for review runtime.
- Inject dependencies via constructor for test isolation.
"""

from __future__ import annotations

import pandas as pd

from core.business_logic.edb.models import (
    EDBProcessingResult,
    EDBValidationResult,
    ValidationIssue,
    IssueSeverity,
)
from core.business_logic.edb.edb_validator import EDBValidator
from core.business_logic.edb.edb_classifier import EDBClassifier
from core.business_logic.edb.edb_summary import EDBSummary
from core.business_logic.edb.edb_exporter import EDBExporter


# ════════════════════════════════════════════════════════════════════
# WORKFLOW STATE CONSTANTS
# ════════════════════════════════════════════════════════════════════

STATE_VALIDATION_FAILED = "VALIDATION_FAILED"
STATE_REVIEW_PENDING    = "REVIEW_PENDING"
STATE_APPROVAL_PENDING  = "APPROVAL_PENDING"


# ════════════════════════════════════════════════════════════════════
# EDB PROCESSOR
# ════════════════════════════════════════════════════════════════════

class EDBProcessor:
    """
    Runtime orchestration bridge for the EDB processing pipeline.

    The workspace page calls EDBProcessor.execute(df) and receives a
    fully populated EDBProcessingResult. No pipeline internals are
    exposed to the presentation layer.

    Instantiate once per request — stateless.
    """

    def __init__(self) -> None:
        self._validator  = EDBValidator()
        self._classifier = EDBClassifier()
        self._summary    = EDBSummary()
        self._exporter   = EDBExporter()

    # ── Primary entry point ──────────────────────────────────────────

    def execute(self, normalized_dataframe: pd.DataFrame) -> EDBProcessingResult:
        """
        Execute the full EDB processing pipeline.

        Parameters
        ----------
        normalized_dataframe : Raw DataFrame from the upload intake layer.
                               Column names should be stripped but otherwise
                               as read from the source file.

        Returns
        -------
        EDBProcessingResult — always returned; check `.workflow_state`
        to determine downstream routing.
        """
        total_records = len(normalized_dataframe)

        # ── Stage 1: Governance validation ──────────────────────────
        validation_result: EDBValidationResult = self._validator.validate(
            normalized_dataframe
        )

        # ── Validation failed — return early ─────────────────────────
        if validation_result.cleaned_dataframe is None:
            return EDBProcessingResult(
                total_records     = total_records,
                eligible_records  = 0,
                excluded_records  = total_records,
                validation_result = validation_result,
                summary_dataframe = None,
                working_dataframe = None,
                export_file       = None,
                workflow_state    = STATE_VALIDATION_FAILED,
            )

        cleaned_df = validation_result.cleaned_dataframe

        # ── Stage 2: Business classification ────────────────────────
        classified_df = self._classifier.classify(cleaned_df)

        # ── Stage 3: Reporting aggregation ──────────────────────────
        summary_result = self._summary.generate(classified_df)

        # ── Stage 4: Export generation ───────────────────────────────
        export_file = self._exporter.export(
            summary_df    = summary_result.summary_dataframe,
            working_df    = summary_result.working_dataframe,
        )

        # ── Stage 5: KPI derivation ───────────────────────────────────
        eligible_records = len(classified_df)
        excluded_records = total_records - eligible_records

        # ── Stage 6: Workflow state routing ──────────────────────────
        workflow_state = self._determine_workflow_state(validation_result)

        return EDBProcessingResult(
            total_records     = total_records,
            eligible_records  = eligible_records,
            excluded_records  = excluded_records,
            validation_result = validation_result,
            summary_dataframe = summary_result.summary_dataframe,
            working_dataframe = summary_result.working_dataframe,
            export_file       = export_file,
            workflow_state    = workflow_state,
        )

    # ── Workflow state routing ────────────────────────────────────────

    @staticmethod
    def _determine_workflow_state(
        validation_result: EDBValidationResult,
    ) -> str:
        """
        Map validation outcome to workflow lifecycle state.

        Routing rules (strictly ordered by severity):
            BLOCKER errors  → VALIDATION_FAILED   (pipeline halted)
            CRITICAL errors → REVIEW_PENDING      (human review required)
            Clean           → APPROVAL_PENDING    (ready for approval)
        """
        if validation_result.blocker_errors:
            return STATE_VALIDATION_FAILED

        if validation_result.critical_errors:
            return STATE_REVIEW_PENDING

        return STATE_APPROVAL_PENDING
