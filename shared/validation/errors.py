"""
shared/validation/errors.py
─────────────────────────────
Reusable validation error structures and factory helpers.

Provides domain-specific error constructors for the most common
validation scenarios across payroll, leave, and reconciliation uploads.

All helpers return ValidationError instances (from validation_result.py).
No business logic. No country-specific rules. Pure structural helpers.
"""

from __future__ import annotations

from typing import Any, Optional

from core.validation.validation_constants import (
    RuleId,
    ValidationType,
    Severity,
)
from core.validation.validation_result import ValidationError


# ════════════════════════════════════════════════════════════════════
# UPLOAD ERRORS
# ════════════════════════════════════════════════════════════════════

def unsupported_file_type_error(
    actual_extension:  str,
    allowed_types:     list[str],
) -> ValidationError:
    return ValidationError(
        rule_id         = RuleId.UNSUPPORTED_FILE,
        message         = (
            f"File type '.{actual_extension}' is not supported. "
            f"Accepted file types: {', '.join(allowed_types)}."
        ),
        validation_type = ValidationType.UPLOAD,
        severity        = Severity.ERROR,
        metadata        = {
            "actual_extension": actual_extension,
            "allowed_types":    allowed_types,
        },
    )


def file_too_large_error(
    actual_size_mb: float,
    max_size_mb:    float,
) -> ValidationError:
    return ValidationError(
        rule_id         = RuleId.FILE_TOO_LARGE,
        message         = (
            f"File size {actual_size_mb:.2f} MB exceeds the maximum allowed "
            f"{max_size_mb:.0f} MB."
        ),
        validation_type = ValidationType.UPLOAD,
        severity        = Severity.ERROR,
        metadata        = {
            "actual_size_mb": actual_size_mb,
            "max_size_mb":    max_size_mb,
        },
    )


# ════════════════════════════════════════════════════════════════════
# STRUCTURE ERRORS
# ════════════════════════════════════════════════════════════════════

def empty_file_error() -> ValidationError:
    return ValidationError(
        rule_id         = RuleId.EMPTY_FILE,
        message         = (
            "The uploaded file contains no data rows. "
            "Please upload a file with at least one data row."
        ),
        validation_type = ValidationType.STRUCTURE,
        severity        = Severity.ERROR,
    )


def duplicate_column_error(duplicate_names: list[str]) -> ValidationError:
    return ValidationError(
        rule_id         = RuleId.DUPLICATE_COLUMN,
        message         = (
            f"Duplicate column header(s) detected: {', '.join(duplicate_names)}. "
            "Each column must have a unique name."
        ),
        validation_type = ValidationType.STRUCTURE,
        severity        = Severity.ERROR,
        metadata        = {"duplicate_columns": duplicate_names},
    )


def insufficient_rows_error(
    actual_rows: int,
    min_rows:    int,
) -> ValidationError:
    return ValidationError(
        rule_id         = RuleId.MISSING_REQUIRED_ROWS,
        message         = (
            f"File contains {actual_rows} data row(s), but at least "
            f"{min_rows} row(s) are required."
        ),
        validation_type = ValidationType.STRUCTURE,
        severity        = Severity.ERROR,
        metadata        = {"actual_rows": actual_rows, "min_rows": min_rows},
    )


# ════════════════════════════════════════════════════════════════════
# SCHEMA / COLUMN ERRORS
# ════════════════════════════════════════════════════════════════════

def missing_required_columns_error(missing_columns: list[str]) -> ValidationError:
    return ValidationError(
        rule_id         = RuleId.REQUIRED_COLUMNS,
        message         = (
            f"{len(missing_columns)} required column(s) are missing from the file: "
            f"{', '.join(missing_columns)}."
        ),
        validation_type = ValidationType.SCHEMA,
        severity        = Severity.ERROR,
        metadata        = {"missing_columns": missing_columns},
    )


def schema_mismatch_error(
    missing_fields: list[str],
    context:        str = "",
) -> ValidationError:
    suffix = f" ({context})" if context else ""
    return ValidationError(
        rule_id         = RuleId.SCHEMA_MISMATCH,
        message         = (
            f"Schema mismatch detected{suffix}. Missing field(s): "
            f"{', '.join(missing_fields[:10])}"
            + (f" … (+{len(missing_fields)-10} more)" if len(missing_fields) > 10 else ".")
        ),
        validation_type = ValidationType.SCHEMA,
        severity        = Severity.ERROR,
        metadata        = {"missing_fields": missing_fields},
    )


# ════════════════════════════════════════════════════════════════════
# DATATYPE ERRORS
# ════════════════════════════════════════════════════════════════════

def invalid_datatype_error(
    column_name:   str,
    expected_type: str,
    bad_rows:      list[int],
    sample_value:  Optional[Any] = None,
) -> ValidationError:
    sample = bad_rows[:5]
    row_str = ", ".join(str(r) for r in sample)
    suffix  = f" (and {len(bad_rows)-5} more)" if len(bad_rows) > 5 else ""
    return ValidationError(
        rule_id         = RuleId.INVALID_DATATYPE,
        message         = (
            f"Column '{column_name}' contains values that cannot be interpreted "
            f"as '{expected_type}'. Problem rows: {row_str}{suffix}."
        ),
        validation_type = ValidationType.DATATYPE,
        severity        = Severity.ERROR,
        column_name     = column_name,
        actual_value    = sample_value,
        expected_value  = expected_type,
        metadata        = {
            "bad_rows":      bad_rows,
            "expected_type": expected_type,
        },
    )


# ════════════════════════════════════════════════════════════════════
# MAPPING ERRORS
# ════════════════════════════════════════════════════════════════════

def unmapped_column_error(
    column_name: str,
    provider:    str = "",
) -> ValidationError:
    ctx = f" for provider '{provider}'" if provider else ""
    return ValidationError(
        rule_id         = RuleId.SCHEMA_MISMATCH,
        message         = (
            f"Column '{column_name}' could not be mapped to an internal field{ctx}. "
            "Verify the column mapping configuration."
        ),
        validation_type = ValidationType.MAPPING,
        severity        = Severity.ERROR,
        column_name     = column_name,
        metadata        = {"provider": provider},
    )


# ════════════════════════════════════════════════════════════════════
# AGGREGATION HELPER
# ════════════════════════════════════════════════════════════════════

def summarize_errors(errors: list[ValidationError]) -> dict:
    """
    Return a count breakdown of errors by validation_type and severity.

    Useful for building status panels without iterating over raw errors.
    """
    by_type: dict[str, int]     = {}
    by_severity: dict[str, int] = {}

    for e in errors:
        by_type[e.validation_type]   = by_type.get(e.validation_type, 0) + 1
        by_severity[e.severity]      = by_severity.get(e.severity, 0) + 1

    return {
        "total":       len(errors),
        "by_type":     by_type,
        "by_severity": by_severity,
        "messages":    [e.message for e in errors],
    }