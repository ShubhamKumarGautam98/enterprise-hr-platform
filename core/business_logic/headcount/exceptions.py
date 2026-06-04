"""
Custom exceptions for the Payroll Headcount Intelligence Engine.
"""


class HeadcountError(Exception):
    """Base exception for all headcount processing errors."""


class HeadcountValidationError(HeadcountError):
    """Raised when an input file fails validation."""

    def __init__(self, file_label: str, errors: list[str]) -> None:
        self.file_label = file_label
        self.errors = errors
        joined = "; ".join(errors)
        super().__init__(f"[{file_label}] Validation failed: {joined}")


class HeadcountMappingError(HeadcountError):
    """Raised when the merge / mapping step fails fatally."""


class HeadcountExportError(HeadcountError):
    """Raised when Excel workbook generation fails."""
