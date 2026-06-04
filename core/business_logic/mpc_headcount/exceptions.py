"""
core/business_logic/mpc_headcount/exceptions.py
─────────────────────────────────────────────────
Custom exception hierarchy for the MPC Head Count Runtime.
"""

from __future__ import annotations


class MPCHeadCountError(Exception):
    """Base exception for all MPC Head Count Runtime errors."""


class MPCFileEmptyError(MPCHeadCountError):
    """Raised when the uploaded MPC file contains no data rows."""


class MPCColumnNotFoundError(MPCHeadCountError):
    """Raised when a required column cannot be detected in the MPC file."""

    def __init__(self, column_key: str, available_columns: list[str]) -> None:
        self.column_key = column_key
        self.available_columns = available_columns
        super().__init__(
            f"Could not detect a '{column_key}' column. "
            f"Available columns: {available_columns}"
        )


class MPCAllocationError(MPCHeadCountError):
    """Raised when allocation pivot generation fails."""


class MPCExportError(MPCHeadCountError):
    """Raised when Excel export generation fails."""
