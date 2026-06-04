"""
shared/validation/warnings.py
───────────────────────────────
Reusable validation warning structures and factory helpers.

Provides domain-specific warning constructors for the most common
non-blocking validation findings across all upload types.

All helpers return ValidationWarning instances (from validation_result.py).
No business logic. No country-specific rules. Pure structural helpers.
"""

from __future__ import annotations

from typing import Optional

from core.validation.validation_constants import (
    RuleId,
    ValidationType,
    Severity,
)
from core.validation.validation_result import ValidationWarning


# ════════════════════════════════════════════════════════════════════
# COLUMN WARNINGS
# ════════════════════════════════════════════════════════════════════

def unknown_columns_warning(
    unknown_columns: list[str],
    context:         str = "",
) -> ValidationWarning:
    """Warn when file contains columns not defined in the contract."""
    ctx = f" ({context})" if context else ""
    return ValidationWarning(
        rule_id         = RuleId.UNKNOWN_COLUMNS,
        message         = (
            f"The following column(s) are not defined in the contract{ctx} and will be "
            f"ignored during processing: {', '.join(unknown_columns)}."
        ),
        validation_type = ValidationType.SCHEMA,
        severity        = Severity.WARNING,
        metadata        = {"unknown_columns": unknown_columns},
    )


def column_count_mismatch_warning(
    actual_count:   int,
    expected_count: int,
) -> ValidationWarning:
    """Warn when file has significantly more columns than the contract defines."""
    return ValidationWarning(
        rule_id         = RuleId.COLUMN_COUNT_MISMATCH,
        message         = (
            f"File contains {actual_count} columns, but the contract defines "
            f"{expected_count}. Extra columns will be ignored."
        ),
        validation_type = ValidationType.STRUCTURE,
        severity        = Severity.WARNING,
        metadata        = {
            "actual_count":   actual_count,
            "expected_count": expected_count,
        },
    )


def optional_column_absent_warning(missing_optional: list[str]) -> ValidationWarning:
    """Inform when optional columns defined in the contract are absent."""
    return ValidationWarning(
        rule_id         = RuleId.UNKNOWN_COLUMNS,
        message         = (
            f"Optional column(s) are absent and will default to null: "
            f"{', '.join(missing_optional)}."
        ),
        validation_type = ValidationType.SCHEMA,
        severity        = Severity.INFO,
        metadata        = {"absent_optional_columns": missing_optional},
    )


# ════════════════════════════════════════════════════════════════════
# DATA QUALITY WARNINGS
# ════════════════════════════════════════════════════════════════════

def null_values_warning(
    column_name:  str,
    null_count:   int,
    total_rows:   int,
) -> ValidationWarning:
    """Warn when a non-required column has a high proportion of null values."""
    pct = round((null_count / total_rows) * 100, 1) if total_rows else 0.0
    return ValidationWarning(
        rule_id         = RuleId.SCHEMA_MISMATCH,
        message         = (
            f"Column '{column_name}' has {null_count} null value(s) "
            f"({pct}% of {total_rows} rows)."
        ),
        validation_type = ValidationType.SCHEMA,
        severity        = Severity.WARNING,
        column_name     = column_name,
        metadata        = {
            "null_count": null_count,
            "total_rows": total_rows,
            "null_pct":   pct,
        },
    )


def whitespace_values_warning(
    column_name:  str,
    affected_rows: list[int],
) -> ValidationWarning:
    """Warn when a column has values that are whitespace-only."""
    sample  = affected_rows[:5]
    row_str = ", ".join(str(r) for r in sample)
    suffix  = f" (and {len(affected_rows)-5} more)" if len(affected_rows) > 5 else ""
    return ValidationWarning(
        rule_id         = RuleId.INVALID_DATATYPE,
        message         = (
            f"Column '{column_name}' has whitespace-only value(s) at rows: "
            f"{row_str}{suffix}. These will be treated as null."
        ),
        validation_type = ValidationType.DATATYPE,
        severity        = Severity.WARNING,
        column_name     = column_name,
        metadata        = {"affected_rows": affected_rows},
    )


def truncated_value_warning(
    column_name: str,
    max_length:  int,
    row_index:   Optional[int] = None,
) -> ValidationWarning:
    """Warn when a string value exceeds the schema-defined max_length."""
    row_ctx = f" (row {row_index + 1})" if row_index is not None else ""
    return ValidationWarning(
        rule_id         = RuleId.SCHEMA_MISMATCH,
        message         = (
            f"Column '{column_name}' contains a value exceeding the maximum "
            f"length of {max_length} characters{row_ctx}. It may be truncated."
        ),
        validation_type = ValidationType.SCHEMA,
        severity        = Severity.WARNING,
        column_name     = column_name,
        row_index       = row_index,
        metadata        = {"max_length": max_length},
    )


# ════════════════════════════════════════════════════════════════════
# UPLOAD WARNINGS
# ════════════════════════════════════════════════════════════════════

def no_contract_warning(context: str = "") -> ValidationWarning:
    """Warn when no UploadContract is available for validation."""
    ctx = f" for '{context}'" if context else ""
    return ValidationWarning(
        rule_id         = RuleId.UNSUPPORTED_FILE,
        message         = (
            f"No upload contract found{ctx}. Structural validation was skipped. "
            "Manual review is recommended."
        ),
        validation_type = ValidationType.UPLOAD,
        severity        = Severity.WARNING,
    )


def large_file_warning(
    file_size_mb:   float,
    threshold_mb:   float = 20.0,
) -> ValidationWarning:
    """Informational warning for files over a size threshold (not rejected)."""
    return ValidationWarning(
        rule_id         = RuleId.FILE_TOO_LARGE,
        message         = (
            f"File size is {file_size_mb:.1f} MB, which exceeds the "
            f"recommended {threshold_mb:.0f} MB. Processing may take longer."
        ),
        validation_type = ValidationType.UPLOAD,
        severity        = Severity.INFO,
        metadata        = {
            "file_size_mb":  file_size_mb,
            "threshold_mb":  threshold_mb,
        },
    )


# ════════════════════════════════════════════════════════════════════
# MAPPING WARNINGS
# ════════════════════════════════════════════════════════════════════

def partial_column_mapping_warning(
    unmapped_columns: list[str],
    provider:         str = "",
) -> ValidationWarning:
    """Warn when some file columns could not be mapped to internal fields."""
    ctx = f" for '{provider}'" if provider else ""
    return ValidationWarning(
        rule_id         = RuleId.SCHEMA_MISMATCH,
        message         = (
            f"The following column(s) could not be mapped to internal fields{ctx} "
            f"and will be excluded: {', '.join(unmapped_columns)}."
        ),
        validation_type = ValidationType.MAPPING,
        severity        = Severity.WARNING,
        metadata        = {
            "unmapped_columns": unmapped_columns,
            "provider":         provider,
        },
    )


# ════════════════════════════════════════════════════════════════════
# AGGREGATION HELPER
# ════════════════════════════════════════════════════════════════════

def summarize_warnings(warnings: list[ValidationWarning]) -> dict:
    """
    Return a count breakdown of warnings by validation_type and severity.
    """
    by_type: dict[str, int]     = {}
    by_severity: dict[str, int] = {}

    for w in warnings:
        by_type[w.validation_type]   = by_type.get(w.validation_type, 0) + 1
        by_severity[w.severity]      = by_severity.get(w.severity, 0) + 1

    return {
        "total":       len(warnings),
        "by_type":     by_type,
        "by_severity": by_severity,
        "messages":    [w.message for w in warnings],
    }