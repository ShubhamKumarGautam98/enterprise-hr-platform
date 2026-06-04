"""
core/business_logic/e_banking/ebanking_validator.py
─────────────────────────────────────────────────────
PAYHISTORY upload validation.

Responsibilities
────────────────
- Validate that a file was uploaded.
- Validate structural integrity of the parsed metadata.
- Produce typed governance findings (blockers, criticals, warnings).
- Determine the downstream workflow state.

This module does NOT raise UI-facing exceptions.
All errors are captured as EBankingValidationFindings.
"""

from __future__ import annotations

from .constants import NET_WAGES_COMPONENTS
from .exceptions import EBankingError
from .models import (
    EBankingParseMetadata,
    EBankingValidationFinding,
    EBankingValidationResult,
)


class EBankingValidator:
    """
    Validates the structural integrity of a parsed PAYHISTORY workbook.

    Usage
    -----
    validator = EBankingValidator()
    result = validator.validate(parse_metadata)
    """

    def validate_upload(self, uploaded_file: object | None) -> EBankingValidationResult:
        """
        Pre-parse validation: confirm a file was provided.

        Returns a blocking ValidationResult if no file is present,
        so the processor can short-circuit before attempting to open the file.
        """
        if uploaded_file is None:
            return EBankingValidationResult(
                is_valid=False,
                blocker_errors=[
                    EBankingValidationFinding(
                        category="UPLOAD",
                        severity="BLOCKER",
                        message="No PAYHISTORY file has been uploaded.",
                        suggested_action="Upload a valid PAYHISTORY .xlsx file to proceed.",
                    )
                ],
            )
        return EBankingValidationResult(is_valid=True)

    def validate(
        self,
        parse_metadata: EBankingParseMetadata | None,
        parse_error: EBankingError | None = None,
        available_headers: set[str] | None = None,
    ) -> EBankingValidationResult:
        """
        Post-parse structural validation.

        Parameters
        ----------
        parse_metadata : EBankingParseMetadata | None
            Metadata returned by EBankingParser.parse_payhistory().
            None if parsing raised an exception.
        parse_error : EBankingError | None
            Exception raised during parsing, if any.
        available_headers : set[str] | None
            Normalised set of all column header strings found in the sheet.
            Used to generate warnings for missing (but non-blocking) components.

        Returns
        -------
        EBankingValidationResult
        """
        blockers:  list[EBankingValidationFinding] = []
        criticals: list[EBankingValidationFinding] = []
        warnings:  list[EBankingValidationFinding] = []

        # ── Parsing failed ────────────────────────────────────────
        if parse_error is not None:
            blockers.append(
                EBankingValidationFinding(
                    category="STRUCTURE",
                    severity="BLOCKER",
                    message=str(parse_error),
                    suggested_action=(
                        "Ensure the uploaded file is a valid PAYHISTORY .xlsx workbook "
                        "with EMP NAME, TERMINATION DATE, and NETT WAGES columns."
                    ),
                )
            )
            return EBankingValidationResult(
                is_valid=False,
                blocker_errors=blockers,
            )

        if parse_metadata is None:
            blockers.append(
                EBankingValidationFinding(
                    category="STRUCTURE",
                    severity="BLOCKER",
                    message="Parse metadata is unavailable — workbook could not be processed.",
                    suggested_action="Re-upload the PAYHISTORY file and try again.",
                )
            )
            return EBankingValidationResult(is_valid=False, blocker_errors=blockers)

        # ── Column presence ────────────────────────────────────────
        if parse_metadata.nett_col <= 0:
            blockers.append(
                EBankingValidationFinding(
                    category="COLUMN",
                    severity="BLOCKER",
                    message="NETT WAGES column could not be resolved.",
                    suggested_action="Verify the NETT WAGES column exists and is correctly labelled.",
                    column_name="NETT WAGES",
                )
            )

        if parse_metadata.name_col <= 0:
            blockers.append(
                EBankingValidationFinding(
                    category="COLUMN",
                    severity="BLOCKER",
                    message="EMP NAME column could not be resolved.",
                    suggested_action="Verify the EMP NAME column exists.",
                    column_name="EMP NAME",
                )
            )

        if parse_metadata.company_col <= 0:
            blockers.append(
                EBankingValidationFinding(
                    category="COLUMN",
                    severity="BLOCKER",
                    message="COMPANYDESC column could not be resolved.",
                    suggested_action="Verify the COMPANYDESC column exists.",
                    column_name="COMPANYDESC",
                )
            )

        # ── Component columns ──────────────────────────────────────
        if not parse_metadata.component_cols:
            blockers.append(
                EBankingValidationFinding(
                    category="COMPONENT",
                    severity="BLOCKER",
                    message="No salary component columns found. Net Wages cannot be calculated.",
                    suggested_action=(
                        "Ensure the PAYHISTORY file contains at least one of the "
                        "configured salary components (BASIC SALARY, COMMISSION, etc.)."
                    ),
                )
            )
        elif available_headers is not None:
            # Warn about components configured but absent from this workbook
            absent = [
                c for c in NET_WAGES_COMPONENTS
                if c not in available_headers
            ]
            if absent:
                warnings.append(
                    EBankingValidationFinding(
                        category="COMPONENT",
                        severity="WARNING",
                        message=(
                            f"{len(absent)} configured component(s) not found in workbook "
                            f"and will be excluded from Net Wages: "
                            f"{', '.join(absent[:5])}{'…' if len(absent) > 5 else ''}."
                        ),
                        suggested_action=(
                            "This is expected if those pay types are not applicable this period. "
                            "Verify if any should be present."
                        ),
                    )
                )

        # ── Period ────────────────────────────────────────────────
        if parse_metadata.period == "YYYYMM":
            warnings.append(
                EBankingValidationFinding(
                    category="PERIOD",
                    severity="WARNING",
                    message="Payroll period could not be detected from the sheet name or cell values.",
                    suggested_action=(
                        "Rename the sheet to a 6-digit period (e.g. '202504') or ensure "
                        "a YYYYMM value appears in the first 10 rows."
                    ),
                )
            )

        has_blockers = bool(blockers)
        return EBankingValidationResult(
            is_valid=not has_blockers,
            blocker_errors=blockers,
            critical_errors=criticals,
            warnings=warnings,
        )

    def derive_workflow_state(self, validation_result: EBankingValidationResult) -> str:
        """
        Map validation output to a workflow state string.

        Returns
        -------
        "VALIDATION_FAILED" | "REVIEW_PENDING" | "APPROVAL_PENDING"
        """
        if not validation_result.is_valid:
            return "VALIDATION_FAILED"
        if validation_result.critical_errors or validation_result.warnings:
            return "REVIEW_PENDING"
        return "APPROVAL_PENDING"
