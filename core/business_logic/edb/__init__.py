"""
core/business_logic/edb/__init__.py
─────────────────────────────────────
EDB Business Logic Package.

Exposes the primary public API surface for the EDB processing runtime.
Consumers (workspace page, future runtime integrations) import from
this package rather than from individual modules directly.

Usage
─────
from core.business_logic.edb import EDBProcessor, EDBProcessingResult
"""

from core.business_logic.edb.edb_processor import EDBProcessor
from core.business_logic.edb.models import (
    EDBProcessingResult,
    EDBValidationResult,
    ValidationIssue,
    IssueSeverity,
)

__all__ = [
    "EDBProcessor",
    "EDBProcessingResult",
    "EDBValidationResult",
    "ValidationIssue",
    "IssueSeverity",
]
