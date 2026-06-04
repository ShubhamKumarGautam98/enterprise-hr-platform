"""
core/validation/validation_constants.py
────────────────────────────────────────
Centralized validation status, severity, and type constants.

All validation string literals are defined here.
Never use bare string literals for validation statuses in other modules —
import from this file instead.
"""

from __future__ import annotations


# ════════════════════════════════════════════════════════════════════
# VALIDATION STATUS  — outcome of a single validation stage or rule
# ════════════════════════════════════════════════════════════════════

class ValidationStatus:
    PASSED  = "passed"
    FAILED  = "failed"
    WARNING = "warning"
    SKIPPED = "skipped"

    @classmethod
    def all(cls) -> list[str]:
        return [cls.PASSED, cls.FAILED, cls.WARNING, cls.SKIPPED]

    @classmethod
    def is_terminal_failure(cls, status: str) -> bool:
        """Return True if this status should halt the pipeline."""
        return status == cls.FAILED

    @classmethod
    def is_passing(cls, status: str) -> bool:
        return status in (cls.PASSED, cls.WARNING)


# ════════════════════════════════════════════════════════════════════
# SEVERITY  — how serious is a validation finding
# ════════════════════════════════════════════════════════════════════

class Severity:
    ERROR   = "error"    # Blocks workflow progression
    WARNING = "warning"  # Surfaced but does not block
    INFO    = "info"     # Informational only

    @classmethod
    def all(cls) -> list[str]:
        return [cls.ERROR, cls.WARNING, cls.INFO]

    @classmethod
    def is_blocking(cls, severity: str) -> bool:
        return severity == cls.ERROR


# ════════════════════════════════════════════════════════════════════
# VALIDATION TYPE  — what category of check was performed
# ════════════════════════════════════════════════════════════════════

class ValidationType:
    SCHEMA    = "schema"      # Field presence and definition checks
    STRUCTURE = "structure"   # File-level structural integrity
    DATATYPE  = "datatype"    # Individual cell / column type checks
    MAPPING   = "mapping"     # Column-name-to-internal-field mapping
    UPLOAD    = "upload"      # File format, size, and extension checks

    @classmethod
    def all(cls) -> list[str]:
        return [
            cls.SCHEMA,
            cls.STRUCTURE,
            cls.DATATYPE,
            cls.MAPPING,
            cls.UPLOAD,
        ]


# ════════════════════════════════════════════════════════════════════
# PIPELINE STAGE NAMES  — ordered identifiers for pipeline steps
# ════════════════════════════════════════════════════════════════════

class PipelineStage:
    UPLOAD           = "upload"
    FILE_STRUCTURE   = "file_structure"
    REQUIRED_COLUMNS = "required_columns"
    DATATYPE         = "datatype"
    SCHEMA           = "schema"
    PREVIEW_READINESS = "preview_readiness"

    @classmethod
    def ordered(cls) -> list[str]:
        """Return stages in canonical pipeline execution order."""
        return [
            cls.UPLOAD,
            cls.FILE_STRUCTURE,
            cls.REQUIRED_COLUMNS,
            cls.DATATYPE,
            cls.SCHEMA,
            cls.PREVIEW_READINESS,
        ]


# ════════════════════════════════════════════════════════════════════
# BUILT-IN RULE IDs  — match entries in ValidationRegistry
# ════════════════════════════════════════════════════════════════════

class RuleId:
    EMPTY_FILE            = "EMPTY_FILE_RULE"
    UNSUPPORTED_FILE      = "UNSUPPORTED_FILE_RULE"
    FILE_TOO_LARGE        = "FILE_TOO_LARGE_RULE"
    DUPLICATE_COLUMN      = "DUPLICATE_COLUMN_RULE"
    REQUIRED_COLUMNS      = "REQUIRED_COLUMNS_RULE"
    INVALID_DATATYPE      = "INVALID_DATATYPE_RULE"
    SCHEMA_MISMATCH       = "SCHEMA_MISMATCH_RULE"
    MISSING_REQUIRED_ROWS = "MISSING_REQUIRED_ROWS_RULE"
    UNKNOWN_COLUMNS       = "UNKNOWN_COLUMNS_RULE"
    COLUMN_COUNT_MISMATCH = "COLUMN_COUNT_MISMATCH_RULE"


# ════════════════════════════════════════════════════════════════════
# UI BADGE MAPPING  — maps ValidationStatus → badge CSS class
# ════════════════════════════════════════════════════════════════════

VALIDATION_STATUS_BADGE_MAP: dict[str, str] = {
    ValidationStatus.PASSED:  "success",
    ValidationStatus.FAILED:  "danger",
    ValidationStatus.WARNING: "warning",
    ValidationStatus.SKIPPED: "neutral",
}

SEVERITY_BADGE_MAP: dict[str, str] = {
    Severity.ERROR:   "danger",
    Severity.WARNING: "warning",
    Severity.INFO:    "info",
}

SEVERITY_ICON_MAP: dict[str, str] = {
    Severity.ERROR:   "✕",
    Severity.WARNING: "⚠",
    Severity.INFO:    "ℹ",
}