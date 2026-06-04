"""
core/business_logic/variance/variance_processor.py
────────────────────────────────────────────────────
Variance orchestration runtime.

Class:   VarianceProcessor
Method:  execute(raw_dataframe_or_bytes)

Execution Flow
──────────────
1. parse workbook          → VarianceParser
2. normalize data          → structured {company: [rows]}
3. calculate variances     → VarianceEngine
4. classify movements      → VarianceClassifier
5. generate analytics      → VarianceAnalytics
6. build summary data      → build_summary_dataframe()
7. generate export file    → VarianceExporter
8. generate runtime metrics
9. build audit log

Returns
───────
VarianceProcessingResult

NO Streamlit. NO UI calls. Pure orchestration.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from .models import VarianceProcessingResult, VarianceSummary, VarianceRow
from .variance_parser import VarianceParser
from .variance_engine import VarianceEngine
from .variance_classifier import VarianceClassifier
from .variance_analytics import (
    VarianceAnalytics,
    build_summary_dataframe,
    build_company_detail_dataframe,
)
from .variance_exporter import VarianceExporter


# ════════════════════════════════════════════════════════════════════
# PROCESSOR
# ════════════════════════════════════════════════════════════════════

class VarianceProcessor:
    """
    Variance operational orchestration runtime.

    Instantiated once per page load; execute() is called once per upload.
    All runtime layers are stateless — processor is safe to reuse.

    Usage
    -----
    processor = VarianceProcessor()
    result = processor.execute(file_bytes)
    """

    def __init__(self) -> None:
        self._parser     = VarianceParser()
        self._engine     = VarianceEngine()
        self._classifier = VarianceClassifier()
        self._analytics  = VarianceAnalytics()
        self._exporter   = VarianceExporter()

    # ════════════════════════════════════════════════════════════════
    # PRIMARY ENTRY POINT
    # ════════════════════════════════════════════════════════════════

    def execute(
        self,
        source: bytes,
        remarks_store: dict[str, dict[str, str]] | None = None,
    ) -> VarianceProcessingResult:
        """
        Execute the full variance processing pipeline.

        Parameters
        ----------
        source        : Raw Excel file bytes from st.file_uploader.
        remarks_store : Optional {company: {pay_component: remark}}.
                        Passed through to export; does not affect calculations.

        Returns
        -------
        VarianceProcessingResult — always returned; check .error field.
        """
        audit: list[dict[str, str]] = []
        start = time.perf_counter()

        try:
            # ── Step 1: Parse workbook ────────────────────────────
            t0 = time.perf_counter()
            normalized_data = self._parser.parse(source)
            audit.append(_entry("PARSE", f"Parsed {len(normalized_data)} company blocks", t0))

            if not normalized_data:
                return VarianceProcessingResult(
                    workflow_state = "VALIDATION_FAILED",
                    error          = "No company data detected. Verify workbook structure.",
                    audit_entries  = audit,
                )

            # ── Step 2: (Normalization is part of parse) ──────────
            audit.append(_entry("NORMALIZE", f"Normalized {sum(len(v) for v in normalized_data.values())} rows"))

            # ── Step 3: Calculate variances ───────────────────────
            t0 = time.perf_counter()
            variance_rows = self._engine.calculate(normalized_data)
            audit.append(_entry("CALCULATE", f"Calculated {len(variance_rows)} variance rows", t0))

            # ── Step 4: Classify movements ────────────────────────
            t0 = time.perf_counter()
            variance_rows = self._classifier.classify(variance_rows)
            critical_count = self._classifier.count_critical(variance_rows)
            audit.append(_entry("CLASSIFY", f"Classified rows · {critical_count} high/critical", t0))

            # ── Step 5: Generate analytics datasets ───────────────
            t0 = time.perf_counter()
            analytics_data = self._analytics.prepare(normalized_data, variance_rows)
            audit.append(_entry("ANALYTICS", "Analytics datasets prepared", t0))

            # ── Step 6: Build summary data ────────────────────────
            t0 = time.perf_counter()
            summary_df  = build_summary_dataframe(normalized_data, variance_rows)
            summary_obj = self._build_summary(normalized_data, variance_rows, critical_count)
            audit.append(_entry("SUMMARY", f"Summary built · {len(normalized_data)} companies", t0))

            # ── Step 7: Generate export file ──────────────────────
            t0 = time.perf_counter()
            export_bytes = self._exporter.export(normalized_data, variance_rows, remarks_store)
            audit.append(_entry("EXPORT", f"Export workbook generated · {len(export_bytes):,} bytes", t0))

            # ── Step 8: Runtime metrics ───────────────────────────
            total_ms = round((time.perf_counter() - start) * 1000, 1)
            metrics = {
                "total_duration_ms":   total_ms,
                "companies":           len(normalized_data),
                "variance_rows":       len(variance_rows),
                "critical_variances":  critical_count,
                "export_size_bytes":   len(export_bytes),
            }
            audit.append(_entry("COMPLETE", f"Runtime completed in {total_ms} ms"))

            return VarianceProcessingResult(
                normalized_data   = normalized_data,
                variance_rows     = variance_rows,
                summary           = summary_obj,
                summary_dataframe = summary_df,
                analytics_data    = analytics_data,
                export_file       = export_bytes,
                runtime_metrics   = metrics,
                audit_entries     = audit,
                workflow_state    = "EXPORT_READY",
            )

        except Exception as exc:
            audit.append(_entry("ERROR", str(exc)))
            return VarianceProcessingResult(
                workflow_state = "PROCESSING_FAILED",
                error          = str(exc),
                audit_entries  = audit,
            )

    # ════════════════════════════════════════════════════════════════
    # SUMMARY BUILDER
    # ════════════════════════════════════════════════════════════════

    def _build_summary(
        self,
        normalized_data: dict[str, list[dict]],
        variance_rows:   list[VarianceRow],
        critical_count:  int,
    ) -> VarianceSummary:
        """Aggregate top-level payroll summary metrics."""

        total_april = 0.0
        total_may   = 0.0
        total_hc_april = 0
        total_hc_may   = 0

        for company, rows in normalized_data.items():
            nw = next((r for r in rows if r.get("Item") == "NETT WAGES"), None)
            hc = next((r for r in rows if r.get("Item") == "Employee Count"), None)
            if nw:
                total_april += float(nw.get("April", 0.0) or 0.0)
                total_may   += float(nw.get("May",   0.0) or 0.0)
            if hc:
                total_hc_april += int(hc.get("April", 0) or 0)
                total_hc_may   += int(hc.get("May",   0) or 0)

        total_var  = round(total_may - total_april, 2)
        growth_pct = (
            round((total_var / total_april) * 100, 2)
            if total_april != 0.0
            else None
        )

        return VarianceSummary(
            total_companies        = len(normalized_data),
            total_variance         = total_var,
            total_headcount        = total_hc_may,
            critical_variances     = critical_count,
            payroll_growth_percent = growth_pct,
            total_april_wages      = round(total_april, 2),
            total_may_wages        = round(total_may, 2),
            april_headcount        = total_hc_april,
            may_headcount          = total_hc_may,
        )

    # ════════════════════════════════════════════════════════════════
    # REMARKS RE-EXPORT HELPER
    # ════════════════════════════════════════════════════════════════

    def rebuild_export(
        self,
        result:        VarianceProcessingResult,
        remarks_store: dict[str, dict[str, str]],
    ) -> bytes:
        """
        Re-generate export workbook with updated remarks.

        Called when the user modifies remarks after initial processing,
        without re-running the full pipeline.
        """
        return self._exporter.export(
            result.normalized_data,
            result.variance_rows,
            remarks_store,
        )

    def get_company_detail_df(
        self,
        result:        VarianceProcessingResult,
        company:       str,
        remarks_store: dict[str, dict[str, str]] | None = None,
    ):
        """Return the detail DataFrame for a single company."""
        return build_company_detail_dataframe(
            company, result.variance_rows, remarks_store
        )


# ════════════════════════════════════════════════════════════════════
# AUDIT ENTRY HELPER
# ════════════════════════════════════════════════════════════════════

def _entry(event: str, detail: str, t0: float | None = None) -> dict[str, str]:
    duration = ""
    if t0 is not None:
        duration = f" ({round((time.perf_counter() - t0) * 1000, 1)} ms)"
    return {
        "timestamp": datetime.now(timezone.utc).strftime("%H:%M:%S.%f")[:-3],
        "event":     event,
        "detail":    f"{detail}{duration}",
    }
