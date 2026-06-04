"""
core/business_logic/e_banking/exceptions.py
─────────────────────────────────────────────
Typed exception hierarchy for the E-Banking domain.

All exceptions are subclasses of EBankingError so callers can catch
the entire domain with a single except clause when needed.
"""


class EBankingError(Exception):
    """Base class for all E-Banking domain errors."""


class EBankingHeaderNotFoundError(EBankingError):
    """
    Raised when the PAYHISTORY workbook does not contain the required
    header row (EMP NAME + TERMINATION DATE + NETT WAGES).
    """


class EBankingColumnMissingError(EBankingError):
    """
    Raised when one or more required columns (EMP NAME, COMPANYDESC,
    NETT WAGES) cannot be resolved from the detected headers.
    """


class EBankingComponentMissingError(EBankingError):
    """
    Raised when none of the configured NET_WAGES_COMPONENTS are found
    in the uploaded workbook — Net Wages cannot be calculated.
    """


class EBankingFileParseError(EBankingError):
    """
    Raised when the uploaded file cannot be opened or read as a valid
    Excel workbook.
    """


class EBankingValidationError(EBankingError):
    """
    Raised when the EBankingValidator encounters a blocking structural
    error that must stop processing entirely.
    """
