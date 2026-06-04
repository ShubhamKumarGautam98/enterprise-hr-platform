"""
core/business_logic/cost_report/cost_processor.py
───────────────────────────────────────────────────
CostReportProcessor — Enterprise Orchestration Layer.

This is the single authoritative entry point for the cost report
processing runtime. It coordinates all subsystems — validation,
loading, processing, review, analytics, export — and returns a
fully-hydrated CostReportResult.

Architecture compliance
───────────────────────
✅ ORCHESTRATION ONLY — zero finance logic in this file
✅ All processing delegated to legacy.processor via processor_adapter
✅ All export workbook logic delegated to legacy.reporter via reporter_adapter
✅ Governance-ready WorkflowState transitions
✅ Full AuditEntry trail for every runtime event
✅ CostReportResult is the single return contract

Workflow state transitions
──────────────────────────
  VALIDATION_FAILED  ← missing uploads / invalid structures
  REVIEW_PENDING     ← reconciliation mismatch
  UNDER_REVIEW       ← flags detected / missing MPC employees
  APPROVAL_PENDING   ← all validations passed
  COMPLETED          ← export successfully generated
"""

from __future__ import annotations

import io
import traceback
from datetime import datetime, timezone
from typing import Any, Callable

import pandas as pd

from .cost_models import (
    AuditEntry,
    CostAnalyticsData,
    CostReportResult,
    CostValidationResult,
    WorkflowState,
)
from .cost_validator import CostValidator
from .cost_exporter import CostExporter
from .cost_analytics import CostAnalyticsEngine
from .cost_review_engine import CostReviewEngine, ReviewInsight, ReviewSummary

from .legacy.processor_adapter import (
    get_accrual_formulas,
    load_mpc,
    load_payroll_frames,
    load_pivot,
    run_compute_accruals,
    run_process_period,
)


# ════════════════════════════════════════════════════════════════════
# PROCESSOR
# ════════════════════════════════════════════════════════════════════

class CostReportProcessor:
    """
    Enterprise orchestration engine for the Cost Report module.

    Executes the full processing pipeline and returns a CostReportResult.
    Does not render, does not mutate session state, does not contain
    any finance or allocation logic.

    Usage
    ─────
        processor = CostReportProcessor()
        result    = processor.execute(
            pay_files          = [...],
            pivot_file         = ...,
            mpc_file           = ...,
            pay_header_row     = 6,
            payroll_components = [...],
            net_pay_col        = "NETT WAGES",
            report_type        = "Full Month",
            overrides          = [],
            progress_callback  = None,
        )
    """

    def __init__(self) -> None:
        self._validator  = CostValidator()
        self._exporter   = CostExporter()
        self._analytics  = CostAnalyticsEngine()
        self._review     = CostReviewEngine()
        self._audit_log: list[AuditEntry] = []

    # ────────────────────────────────────────────────────────────────
    # PUBLIC — EXECUTE
    # ────────────────────────────────────────────────────────────────

    def execute(
        self,
        pay_files,
        pivot_file,
        mpc_file,
        pay_header_row: int = 6,
        payroll_components: list | None = None,
        net_pay_col: str = "NETT WAGES",
        report_type: str = "Full Month",
        overrides: list | None = None,
        progress_callback: Callable[[float, str], None] | None = None,
    ) -> CostReportResult:
        """
        Execute the full Cost Report processing pipeline.

        Returns
        ───────
        CostReportResult
            Fully hydrated result including analytics, insights,
            export file, workflow state, and audit entries.
        """
        self._audit_log  = []
        overrides        = overrides or []
        payroll_components = payroll_components or []

        def _progress(pct: float, msg: str) -> None:
            if progress_callback:
                try:
                    progress_callback(pct, msg)
                except Exception:
                    pass

        # ── STEP 1 — Validate uploads ─────────────────────────────
        _progress(0.02, "🔍 Validating uploads…")
        upload_validation = self._validator.validate_uploads(
            pay_files, pivot_file, mpc_file
        )
        self._record_audit(
            action = "uploads_validated",
            actor  = "system",
            detail = (
                f"{len(pay_files) if pay_files else 0} payroll file(s)"
                if upload_validation.is_valid
                else "; ".join(e.message for e in upload_validation.blocker_errors)
            ),
        )
        if not upload_validation.is_valid:
            return self._build_failure_result(
                state             = WorkflowState.VALIDATION_FAILED,
                errors            = [e.message for e in upload_validation.blocker_errors],
                upload_validation = upload_validation,
                context           = "Upload validation failed.",
            )

        # ── STEP 2 — Load payroll frames ──────────────────────────
        _progress(0.08, "📂 Loading payroll file(s)…")
        try:
            frames = load_payroll_frames(pay_files, pay_header_row)
            frame_validation = self._validator.validate_payroll(frames)
            self._record_audit(
                action = "payroll_loaded",
                actor  = "system",
                detail = (
                    f"{len(frames)} sheet(s) loaded — "
                    f"{sum(len(f) for f in frames):,} rows"
                    if frame_validation.is_valid
                    else "; ".join(e.message for e in frame_validation.blocker_errors)
                ),
            )
            if not frame_validation.is_valid:
                return self._build_failure_result(
                    state   = WorkflowState.VALIDATION_FAILED,
                    errors  = [e.message for e in frame_validation.blocker_errors],
                    context = "Payroll frame validation failed.",
                )
        except Exception as exc:
            return self._build_failure_result(
                state   = WorkflowState.VALIDATION_FAILED,
                errors  = [f"Payroll load error: {exc}"],
                context = traceback.format_exc(),
            )

        # ── STEP 3 — Load MPC ─────────────────────────────────────
        _progress(0.15, "📂 Loading MPC file…")
        try:
            mpc_raw      = load_mpc(mpc_file)
            mpc_validation = self._validator.validate_mpc(mpc_raw)
            self._record_audit(
                action = "mpc_loaded",
                actor  = "system",
                detail = (
                    f"{len(mpc_raw):,} allocation rows"
                    if mpc_validation.is_valid
                    else "; ".join(e.message for e in mpc_validation.blocker_errors)
                ),
            )
            if not mpc_validation.is_valid:
                return self._build_failure_result(
                    state   = WorkflowState.VALIDATION_FAILED,
                    errors  = [e.message for e in mpc_validation.blocker_errors],
                    context = "MPC validation failed.",
                )
        except Exception as exc:
            return self._build_failure_result(
                state   = WorkflowState.VALIDATION_FAILED,
                errors  = [f"MPC load error: {exc}"],
                context = traceback.format_exc(),
            )

        # ── STEP 4 — Load Pivot ───────────────────────────────────
        _progress(0.22, "📂 Loading Pivot file…")
        try:
            pivot_raw      = load_pivot(pivot_file)
            pivot_validation = self._validator.validate_pivot(pivot_raw)
            self._record_audit(
                action = "pivot_loaded",
                actor  = "system",
                detail = (
                    f"{len(pivot_raw):,} rows"
                    if pivot_validation.is_valid
                    else "; ".join(e.message for e in pivot_validation.blocker_errors)
                ),
            )
            if not pivot_validation.is_valid:
                return self._build_failure_result(
                    state   = WorkflowState.VALIDATION_FAILED,
                    errors  = [e.message for e in pivot_validation.blocker_errors],
                    context = "Pivot validation failed.",
                )
        except Exception as exc:
            return self._build_failure_result(
                state   = WorkflowState.VALIDATION_FAILED,
                errors  = [f"Pivot load error: {exc}"],
                context = traceback.format_exc(),
            )

        # ── STEP 5 — Structural validations ──────────────────────
        _progress(0.28, "🔍 Running structural validations…")
        all_pay = pd.concat(frames, ignore_index=True).drop_duplicates()
        periods = sorted(all_pay["PERIOD"].dropna().unique())

        if not periods:
            return self._build_failure_result(
                state   = WorkflowState.VALIDATION_FAILED,
                errors  = ["No PERIOD values found in payroll data."],
                context = "Structural validation failed: empty PERIOD column.",
            )

        self._record_audit(
            action = "structural_validation",
            actor  = "system",
            detail = f"{len(periods)} period(s) detected: {', '.join(str(p) for p in periods)}",
        )

        # ── STEP 6 — Process each payroll period ──────────────────
        _progress(0.32, f"⚙️ Processing {len(periods)} period(s)…")
        all_results: dict[Any, dict] = {}
        try:
            n = len(periods)
            for idx, period in enumerate(periods):
                pct = 0.32 + (0.40 * (idx / max(n, 1)))
                _progress(pct, f"⚙️ Processing period {period} ({idx+1}/{n})…")

                period_pay = all_pay[all_pay["PERIOD"] == period].copy()

                # ── Diagnostic: verify components reach the engine ─────────
                print("\n========== PROCESSOR COMPONENT DEBUG ==========")
                print("PAYROLL COMPONENTS RECEIVED:")
                print(payroll_components)
                print("COUNT:", len(payroll_components))
                print("PAYROLL COLUMNS (sample):")
                print(list(period_pay.columns)[:15])
                matched = [c for c in payroll_components if c in period_pay.columns]
                print("MATCHED COMPONENTS:", matched)
                print("===============================================\n")

                period_result = run_process_period(
                    pay_df             = period_pay,
                    pivot_df           = pivot_raw,
                    mpc_df             = mpc_raw,
                    payroll_components = payroll_components,
                    net_pay_col        = net_pay_col,
                    report_type        = report_type,
                )
                period_result["report_type"] = report_type
                all_results[period] = period_result

            self._record_audit(
                action = "processing_completed",
                actor  = "system",
                detail = f"{len(periods)} period(s) processed — "
                         f"{sum(len(r.get('company_data', {})) for r in all_results.values())} "
                         f"company datasets built",
            )
        except Exception as exc:
            self._record_audit(
                action = "processing_completed",
                actor  = "system",
                detail = str(exc),
            )
            return self._build_failure_result(
                state   = WorkflowState.VALIDATION_FAILED,
                errors  = [f"Period processing failed: {exc}"],
                context = traceback.format_exc(),
            )

        # ── STEP 7 — Compute accruals ─────────────────────────────
        _progress(0.74, "🧮 Computing accruals…")
        try:
            for period in periods:
                period_pay = all_pay[all_pay["PERIOD"] == period].copy()
                acc_df = run_compute_accruals(
                    pay_df      = period_pay,
                    mpc_df      = mpc_raw,
                    period      = str(period),
                    report_type = report_type,
                )
                all_results[period]["accruals"]         = acc_df
                all_results[period]["accrual_formulas"] = get_accrual_formulas()

            self._record_audit(
                action = "accruals_completed",
                actor  = "system",
                detail = f"Accruals computed for {len(periods)} period(s).",
            )
        except Exception as exc:
            # Accrual failure is non-blocking — log and continue
            self._record_audit(
                action = "accruals_completed",
                actor  = "system",
                detail = f"Accrual computation partial/failed: {exc}",
            )

        # ── STEP 8 — Generate smart review insights ───────────────
        _progress(0.80, "🧠 Generating smart review insights…")
        insights: list[ReviewInsight] = self._review.generate(
            results   = all_results,
            overrides = overrides,
        )
        review_summary: ReviewSummary = self._review.summarise(insights)

        self._record_audit(
            action = "review_insights_generated",
            actor  = "system",
            detail = (
                f"{review_summary.total} insight(s) — "
                f"{review_summary.high} high, "
                f"{review_summary.medium} medium, "
                f"{review_summary.low} low, "
                f"{review_summary.info} info. "
                f"Governance: {review_summary.governance_status}"
            ),
        )

        # ── STEP 9 — Generate analytics ───────────────────────────
        _progress(0.85, "📊 Generating analytics…")
        try:
            analytics = self._analytics.compute(
                period_results = all_results,
                net_pay_col    = net_pay_col,
            )
        except Exception as exc:
            analytics = CostAnalyticsData()
            self._record_audit(
                action = "analytics_failed",
                actor  = "system",
                detail = str(exc),
            )

        # ── STEP 10 — Generate export file ────────────────────────
        _progress(0.90, "📤 Generating export workbook…")
        export_file: bytes | None = None
        export_error: str | None  = None

        try:
            export_file = self._exporter.build_combined_export(
                results      = all_results,
                periods      = periods,
                overrides    = overrides,
                net_pay_col  = net_pay_col,
            )
            print("\n========== EXPORT BUILD DEBUG ==========")
            print("EXPORT EXISTS:", export_file is not None)
            if export_file:
                print("EXPORT SIZE:", len(export_file))
            print("========================================\n")
            self._record_audit(
                action = "export_generated",
                actor  = "system",
                detail = f"Combined workbook built — {len(periods)} period(s).",
            )
        except Exception as exc:
            import traceback as _tb
            export_error = str(exc)
            print("\n========== EXPORT EXCEPTION ==========")
            print(_tb.format_exc())
            print("======================================\n")
            self._record_audit(
                action   = "export_generated",
                actor    = "system",
                detail   = f"Export failed: {exc}",
                severity = "error",
            )

        # ── STEP 11 — Resolve workflow state ──────────────────────
        workflow_state = self._resolve_workflow_state(
            results      = all_results,
            review_summary = review_summary,
            export_ok    = export_file is not None,
        )

        self._record_audit(
            action = "workflow_transition",
            actor  = "system",
            detail = f"Workflow state resolved: {workflow_state}",
        )

        # ── STEP 12 — Build CostReportResult ─────────────────────
        _progress(1.0, "✅ Cost Report runtime complete.")

        # Extract preview surfaces from first available period
        first_result      = next(iter(all_results.values()), {})
        company_data      = first_result.get("company_data",    {})
        grand_summary_df  = first_result.get("grand_summary",  pd.DataFrame())
        reconciliation_df = first_result.get("reconciliation", pd.DataFrame())
        nett_recon_df     = first_result.get("nett_recon",     pd.DataFrame())
        payroll_report_df = first_result.get("payroll_report", pd.DataFrame())
        flag_report_df    = first_result.get("flag_df",        pd.DataFrame())
        accruals_df       = first_result.get("accruals",       pd.DataFrame())
        accrual_formulas  = first_result.get("accrual_formulas", {})

        print("\n========== RESULT DEBUG ==========")
        print("WORKFLOW:", workflow_state)
        print("EXPORT EXISTS:", export_file is not None)
        if export_file:
            print("EXPORT SIZE:", len(export_file))
        print("COMPLETED:", export_file is not None)
        print("==================================\n")

        return CostReportResult(
            workflow_state    = workflow_state,
            validation_result = upload_validation,

            period_results    = all_results,

            company_data      = company_data,

            grand_summary_df  = grand_summary_df,
            reconciliation_df = reconciliation_df,
            nett_recon_df     = nett_recon_df,
            payroll_report_df = payroll_report_df,
            flag_report_df    = flag_report_df,
            accruals_df       = accruals_df,

            accrual_formulas  = accrual_formulas,

            insights          = insights,
            review_summary    = review_summary,

            analytics         = analytics,

            export_file       = export_file,
            export_filename   = "Cost_Report.xlsx",

            audit_entries     = list(self._audit_log),

            errors            = [],

            periods           = [str(p) for p in periods],
            report_type       = report_type,
            net_pay_col       = net_pay_col,

            completed         = export_file is not None,
        )

    # ────────────────────────────────────────────────────────────────
    # WORKFLOW STATE RESOLUTION
    # ────────────────────────────────────────────────────────────────

    def _resolve_workflow_state(
        self,
        results: dict,
        review_summary: ReviewSummary,
        export_ok: bool,
    ) -> WorkflowState:
        """
        Determine the workflow state from processing outcomes.

        Resolution order (first match wins):
          REVIEW_PENDING   → reconciliation mismatch present
          UNDER_REVIEW     → flags or missing MPC employees detected
          COMPLETED        → export generated successfully
          APPROVAL_PENDING → all checks passed, no export yet
        """
        # Check for reconciliation mismatches across all periods
        has_recon_mismatch = False
        has_flags          = False
        has_missing_mpc    = False

        for period_result in results.values():
            nett_recon = period_result.get("nett_recon", pd.DataFrame())
            if not nett_recon.empty and "Difference" in nett_recon.columns:
                totals = nett_recon[nett_recon["Company"] == "** TOTAL **"]["Difference"]
                if any(abs(float(v)) > 0.01 for v in totals):
                    has_recon_mismatch = True

            flag_df = period_result.get("flag_df", pd.DataFrame())
            if not flag_df.empty:
                has_flags = True

            pay_report = period_result.get("payroll_report", pd.DataFrame())
            if not pay_report.empty:
                has_missing_mpc = True

        if has_recon_mismatch:
            return WorkflowState.REVIEW_PENDING

        if has_flags or has_missing_mpc:
            return WorkflowState.UNDER_REVIEW

        if export_ok:
            return WorkflowState.COMPLETED

        return WorkflowState.APPROVAL_PENDING

    # ────────────────────────────────────────────────────────────────
    # AUDIT RUNTIME
    # ────────────────────────────────────────────────────────────────

    def _record_audit(
        self,
        action: str,
        actor: str = "system",
        detail: str = "",
        severity: str = "info",
    ) -> None:
        """Append an immutable AuditEntry to the runtime audit log."""
        self._audit_log.append(
            AuditEntry(
                timestamp = datetime.now(tz=timezone.utc).isoformat(),
                actor     = actor,
                action    = action,
                detail    = detail,
                severity  = severity,
            )
        )

    # ────────────────────────────────────────────────────────────────
    # FAILURE HELPERS
    # ────────────────────────────────────────────────────────────────

    def _build_failure_result(
        self,
        state: WorkflowState,
        errors: list[str],
        upload_validation: CostValidationResult | None = None,
        context: str = "",
    ) -> CostReportResult:
        """Build a fully-hydrated CostReportResult for early-exit failure paths."""
        if context:
            self._record_audit(
                action   = "runtime_error",
                actor    = "system",
                detail   = context[:500],
                severity = "error",
            )

        if upload_validation is None:
            upload_validation = CostValidationResult(is_valid=False)
            for err in errors:
                upload_validation.add_blocker(category="Runtime", message=err)

        return CostReportResult(
            workflow_state    = state,

            validation_result = upload_validation,

            period_results    = {},

            company_data      = {},

            grand_summary_df  = pd.DataFrame(),
            reconciliation_df = pd.DataFrame(),
            nett_recon_df     = pd.DataFrame(),
            payroll_report_df = pd.DataFrame(),
            flag_report_df    = pd.DataFrame(),
            accruals_df       = pd.DataFrame(),

            accrual_formulas  = {},

            insights          = [],
            review_summary    = None,

            analytics         = CostAnalyticsData(),

            export_file       = None,
            export_filename   = "",

            audit_entries     = list(self._audit_log),

            errors            = errors,

            periods           = [],
            report_type       = "",
            net_pay_col       = "NETT WAGES",

            completed         = False,
        )