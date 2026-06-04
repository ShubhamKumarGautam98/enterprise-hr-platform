"""
core/business_logic/e_banking/ebanking_processor.py
─────────────────────────────────────────────────────
E-Banking Processing Orchestrator.

Runtime flow
────────────
PAYHISTORY Upload
    ↓
EBankingValidator.validate_upload()      ← pre-parse guard
    ↓
EBankingParser.parse_payhistory()        ← header / column / period detection
    ↓
EBankingValidator.validate()             ← post-parse structural validation
    ↓
EBankingCalculator.calculate()           ← Net Wages + CurrencyClassifier
    ↓
TreasuryReconciliation.reconcile()       ← match / mismatch analysis
    ↓
TreasurySummary.aggregate()              ← company / currency aggregation
    ↓
EBankingExporter.export()                ← workbook generation
    ↓
EBankingProcessingResult                 ← returned to page renderer

Processor contract
──────────────────
- Stateless — no instance state persisted between calls.
- Deterministic — identical inputs produce identical outputs.
- Runtime-safe — all exceptions are caught and surfaced via
  EBankingProcessingResult.error; no unhandled exceptions bubble to the UI.
"""

from __future__ import annotations

import io
import traceback
from datetime import datetime

import pandas as pd
from openpyxl import load_workbook

from .constants import EXPORT_FILENAME_TEMPLATE
from .ebanking_calculator import EBankingCalculator
from .ebanking_exporter import EBankingExporter
from .ebanking_parser import normalize, parse_payhistory
from .ebanking_summary import TreasuryReconciliation, TreasurySummary
from .ebanking_validator import EBankingValidator
from .exceptions import EBankingError
from .models import (
    EBankingParseMetadata,
    EBankingProcessingResult,
    EBankingValidationResult,
)


class EBankingProcessor:
    """
    Stateless orchestration layer for the E-Banking domain.

    Usage
    -----
    processor = EBankingProcessor()
    result = processor.execute(uploaded_file)
    """

    def __init__(self) -> None:
        self._validator     = EBankingValidator()
        self._calculator    = EBankingCalculator()
        self._reconciler    = TreasuryReconciliation()
        self._summary_agg   = TreasurySummary()
        self._exporter      = EBankingExporter()

    def execute(self, uploaded_file) -> EBankingProcessingResult:
        """
        Main entry point for the E-Banking processing runtime.

        Parameters
        ----------
        uploaded_file : UploadedFile
            Streamlit UploadedFile or any file-like with .getvalue() → bytes.

        Returns
        -------
        EBankingProcessingResult
            Complete result — always returned even on failure.
            Errors are surfaced via result.error and result.workflow_state.
        """
        audit: list[dict[str, str]] = []

        def _audit(event: str, detail: str = "") -> None:
            audit.append({
                "timestamp": datetime.now().strftime("%H:%M:%S"),
                "event":     event,
                "detail":    detail,
            })

        # ── 1. Upload guard ───────────────────────────────────────
        upload_validation = self._validator.validate_upload(uploaded_file)
        _audit("UPLOAD", "File received" if upload_validation.is_valid else "No file")

        if not upload_validation.is_valid:
            return self._failed_result(
                upload_validation,
                error="No PAYHISTORY file uploaded.",
                audit=audit,
                period="YYYYMM",
            )

        # ── 2. Read source bytes ──────────────────────────────────
        try:
            source_bytes: bytes = uploaded_file.getvalue()
        except Exception:
            source_bytes = uploaded_file.read()

        # ── 3. Open workbook and parse metadata ───────────────────
        parse_metadata: EBankingParseMetadata | None = None
        parse_error: EBankingError | None = None
        available_headers: set[str] = set()

        try:
            workbook   = load_workbook(io.BytesIO(source_bytes))
            sheet_name = workbook.sheetnames[0]
            source_ws  = workbook[sheet_name]

            parse_metadata   = parse_payhistory(source_ws, sheet_name)
            available_headers = {
                normalize(source_ws.cell(parse_metadata.header_row, col).value)
                for col in range(1, source_ws.max_column + 1)
                if source_ws.cell(parse_metadata.header_row, col).value is not None
            }
            _audit("PARSE", f"Sheet: {sheet_name} · Header row: {parse_metadata.header_row} · Period: {parse_metadata.period}")

        except EBankingError as exc:
            parse_error = exc
            _audit("PARSE_ERROR", str(exc))

        except Exception as exc:
            parse_error = EBankingError(f"Workbook could not be opened: {exc}")
            _audit("PARSE_ERROR", traceback.format_exc())

        # ── 4. Structural validation ──────────────────────────────
        validation_result = self._validator.validate(
            parse_metadata,
            parse_error=parse_error,
            available_headers=available_headers,
        )
        _audit(
            "VALIDATE",
            f"Valid: {validation_result.is_valid} · "
            f"Blockers: {len(validation_result.blocker_errors)} · "
            f"Criticals: {len(validation_result.critical_errors)} · "
            f"Warnings: {len(validation_result.warnings)}",
        )

        if not validation_result.is_valid:
            period = parse_metadata.period if parse_metadata else "YYYYMM"
            return self._failed_result(
                validation_result,
                error=validation_result.blocker_errors[0].message
                if validation_result.blocker_errors else "Validation failed.",
                audit=audit,
                period=period,
            )

        # ── 5. Calculate Net Wages + Currency Classification ──────
        try:
            transaction_rows = self._calculator.calculate(source_ws, parse_metadata)
            _audit("CALCULATE", f"{len(transaction_rows)} transaction rows produced")
        except Exception as exc:
            _audit("CALCULATE_ERROR", str(exc))
            return self._error_result(
                validation_result, parse_metadata, str(exc), audit
            )

        # ── 6. Reconciliation ──────────────────────────────────────
        recon_result = self._reconciler.reconcile(transaction_rows)
        _audit(
            "RECONCILE",
            f"Success: {recon_result.success_count} · "
            f"Failures: {recon_result.failure_count} · "
            f"Rate: {recon_result.success_rate_pct:.1f}%",
        )

        # ── 7. Summary Aggregation ────────────────────────────────
        summary_rows = self._summary_agg.aggregate(transaction_rows)
        _audit("SUMMARY", f"{len(summary_rows)} company/currency groups")

        # ── 8. Workbook Export ────────────────────────────────────
        workbook_bytes: bytes | None = None
        output_filename = EXPORT_FILENAME_TEMPLATE.format(period=parse_metadata.period)

        try:
            workbook_bytes, output_filename = self._exporter.export(
                source_bytes, parse_metadata, transaction_rows, summary_rows
            )
            _audit("EXPORT", f"Workbook generated · {len(workbook_bytes):,} bytes · {output_filename}")
        except Exception as exc:
            _audit("EXPORT_ERROR", str(exc))
            # Export failure is non-blocking — return partial result
            validation_result.warnings.append(
                __import__(
                    "core.business_logic.e_banking.models",
                    fromlist=["EBankingValidationFinding"],
                ).EBankingValidationFinding(
                    category="EXPORT",
                    severity="WARNING",
                    message=f"Workbook export failed: {exc}",
                    suggested_action="Contact support if this persists.",
                )
            )

        # ── 9. Derive workflow state ──────────────────────────────
        workflow_state = self._validator.derive_workflow_state(validation_result)
        _audit("WORKFLOW", workflow_state)

        return EBankingProcessingResult(
            parse_metadata=parse_metadata,
            validation_result=validation_result,
            transaction_rows=transaction_rows,
            reconciliation_result=recon_result,
            summary_rows=summary_rows,
            workbook_bytes=workbook_bytes,
            output_filename=output_filename,
            period=parse_metadata.period,
            audit_entries=audit,
            workflow_state=workflow_state,
        )

    # ── Convenience DataFrames for the UI ─────────────────────────

    def get_preview_dataframe(
        self,
        result: EBankingProcessingResult,
    ) -> pd.DataFrame:
        """Convert transaction_rows to the UI preview DataFrame."""
        if not result.transaction_rows:
            return pd.DataFrame()
        return pd.DataFrame([
            {
                "COMPANYDESC":    r.company,
                "Employee Name":  r.employee_name,
                "Nett Wages":     r.nett_wages,
                "Net Wages":      r.net_wages,
                "Check":          r.check,
                "Currency":       r.currency,
                "Mode":           r.mode,
            }
            for r in result.transaction_rows
        ])

    def get_summary_dataframe(
        self,
        result: EBankingProcessingResult,
    ) -> pd.DataFrame:
        """Convert summary_rows to the UI summary DataFrame."""
        if not result.summary_rows:
            return pd.DataFrame()
        return pd.DataFrame([
            {
                "COMPANYDESC":        r.company,
                "Currency":           r.currency,
                "Net Amount Payable": r.net_amount_payable,
                "No Of Transactions": r.transaction_count,
            }
            for r in result.summary_rows
        ])

    # ── Private helpers ────────────────────────────────────────────

    def _failed_result(
        self,
        validation_result: EBankingValidationResult,
        *,
        error: str,
        audit: list[dict[str, str]],
        period: str,
    ) -> EBankingProcessingResult:
        from .models import EBankingReconciliationResult
        return EBankingProcessingResult(
            parse_metadata=None,  # type: ignore[arg-type]
            validation_result=validation_result,
            transaction_rows=[],
            reconciliation_result=EBankingReconciliationResult(0, 0, 0, 0.0),
            summary_rows=[],
            workbook_bytes=None,
            output_filename=EXPORT_FILENAME_TEMPLATE.format(period=period),
            period=period,
            audit_entries=audit,
            workflow_state="VALIDATION_FAILED",
            error=error,
        )

    def _error_result(
        self,
        validation_result: EBankingValidationResult,
        meta: EBankingParseMetadata,
        error: str,
        audit: list[dict[str, str]],
    ) -> EBankingProcessingResult:
        from .models import EBankingReconciliationResult
        return EBankingProcessingResult(
            parse_metadata=meta,
            validation_result=validation_result,
            transaction_rows=[],
            reconciliation_result=EBankingReconciliationResult(0, 0, 0, 0.0),
            summary_rows=[],
            workbook_bytes=None,
            output_filename=EXPORT_FILENAME_TEMPLATE.format(period=meta.period),
            period=meta.period,
            audit_entries=audit,
            workflow_state="VALIDATION_FAILED",
            error=error,
        )
