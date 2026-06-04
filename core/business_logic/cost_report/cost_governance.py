"""
core/business_logic/cost_report/cost_governance.py
────────────────────────────────────────────────────
Enterprise Governance Resolution Engine for Cost Report.

Responsibilities
────────────────
- Determine workflow state from result signals
- Detect reconciliation failures
- Detect review conditions
- Build governance summary payloads for the UI layer

NO rendering.  NO Streamlit.  NO business logic.
Reads from already-computed CostReportResult fields only.
"""

from __future__ import annotations

import pandas as pd

from .cost_models import CostReportResult, CostValidationResult, WorkflowState
from .cost_constants import GOVERNANCE_LABELS
from .cost_ui_contracts import GovernanceAlert, GovernanceSummary


class CostGovernanceEngine:
    """
    Enterprise governance decision layer.

    Usage
    ─────
        gov = CostGovernanceEngine()
        summary = gov.build_governance_summary(result)
    """

    # ── Primary entry point ───────────────────────────────────────────────────

    def build_governance_summary(self, result: CostReportResult) -> GovernanceSummary:
        """
        Build a complete governance summary from a CostReportResult.
        Returns a GovernanceSummary ready for the governance runtime renderer.
        """
        state  = result.workflow_state
        labels = GOVERNANCE_LABELS.get(
            state,
            {
                "label": state, "icon": "⚪",
                "css_class": "failed",
                "description": "Unknown workflow state.",
            },
        )

        vr = result.validation_result
        return GovernanceSummary(
            workflow_state = state,
            label          = labels["label"],
            icon           = labels["icon"],
            css_class      = labels["css_class"],
            description    = labels["description"],
            blocker_count  = len(vr.blocker_errors),
            critical_count = len(vr.critical_errors),
            warning_count  = len(vr.warnings),
            is_exportable  = self._is_exportable(state),
            issue_summary  = vr.issue_summary,
        )

    # ── Workflow state determination ──────────────────────────────────────────

    def determine_workflow_state(
        self,
        validation_result: CostValidationResult,
        reconciled: bool,
        high_insight_count: int,
        medium_insight_count: int,
    ) -> str:
        """
        Resolve workflow state from input signals.

        Priority
        ────────
        1. Validation blockers           → VALIDATION_FAILED
        2. Reconciliation mismatch       → REVIEW_PENDING
        3. High-severity insights        → UNDER_REVIEW
        4. No blocking conditions        → APPROVAL_PENDING
        """
        if validation_result.has_blockers:
            return WorkflowState.VALIDATION_FAILED

        if not reconciled:
            return WorkflowState.REVIEW_PENDING

        if high_insight_count > 0:
            return WorkflowState.UNDER_REVIEW

        return WorkflowState.APPROVAL_PENDING

    # ── Reconciliation detection ──────────────────────────────────────────────

    def detect_reconciliation_failures(
        self, nett_recon: pd.DataFrame | None
    ) -> list[GovernanceAlert]:
        """
        Scan the NETT reconciliation DataFrame for mismatches.
        Returns a list of GovernanceAlert for each failing company.
        """
        alerts: list[GovernanceAlert] = []

        if nett_recon is None or nett_recon.empty:
            return alerts

        if "Difference" not in nett_recon.columns:
            return alerts

        mismatch = nett_recon[
            (~nett_recon["Company"].isin(["** TOTAL **"])) &
            (nett_recon["Difference"].apply(
                lambda v: abs(self._safe_float(v)) > 0.05
            ))
        ]

        for _, row in mismatch.iterrows():
            company = str(row.get("Company", "Unknown"))
            diff    = self._safe_float(row.get("Difference", 0))
            severity = "error" if abs(diff) > 1.0 else "warning"

            alerts.append(GovernanceAlert(
                category         = "Reconciliation",
                message          = f"NETT WAGES mismatch of {diff:,.4f} for {company}.",
                suggested_action = "Review allocation percentages and check for missing employees.",
                severity         = severity,
            ))

        return alerts

    # ── Review condition detection ────────────────────────────────────────────

    def detect_review_conditions(
        self, insights: list
    ) -> list[GovernanceAlert]:
        """
        Convert high and medium insights into GovernanceAlerts for the
        governance panel, without duplicating the full review runtime.
        """
        alerts: list[GovernanceAlert] = []

        for ins in insights:
            if ins.severity not in ("high", "medium"):
                continue
            if ins.insight_type == "override_audit":
                continue

            severity = "error" if ins.severity == "high" else "warning"
            alerts.append(GovernanceAlert(
                category         = ins.category,
                message          = ins.title,
                suggested_action = ins.recommendation,
                severity         = severity,
            ))

        return alerts

    # ── Validation alerts ─────────────────────────────────────────────────────

    def build_validation_alerts(
        self, validation_result: CostValidationResult
    ) -> list[GovernanceAlert]:
        """Convert CostValidationResult issues into GovernanceAlerts."""
        alerts: list[GovernanceAlert] = []

        for issue in validation_result.blocker_errors:
            alerts.append(GovernanceAlert(
                category         = issue.category,
                message          = issue.message,
                suggested_action = issue.suggested_action,
                severity         = "error",
            ))

        for issue in validation_result.critical_errors:
            alerts.append(GovernanceAlert(
                category         = issue.category,
                message          = issue.message,
                suggested_action = issue.suggested_action,
                severity         = "error",
                column_name      = issue.column_name,
                row_number       = issue.row_number,
            ))

        for issue in validation_result.warnings:
            alerts.append(GovernanceAlert(
                category         = issue.category,
                message          = issue.message,
                suggested_action = issue.suggested_action,
                severity         = "warning",
            ))

        return alerts

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _is_exportable(workflow_state: str) -> bool:
        return workflow_state in (
            WorkflowState.APPROVAL_PENDING,
            WorkflowState.APPROVED,
            WorkflowState.COMPLETED,
        )

    @staticmethod
    def _safe_float(v) -> float:
        try:
            return float(v)
        except (TypeError, ValueError):
            return 0.0