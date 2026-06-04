"""
core/validation/validation_registry.py
────────────────────────────────────────
Centralized config-driven validation rule registry.

All built-in validation rules are registered here as pure data structures.
No business logic. No execution code.

Adding a new rule
─────────────────
1. Define a ValidationRuleDefinition entry in VALIDATION_RULE_REGISTRY.
2. Implement the rule logic in a ValidationStep subclass in validation_pipeline.py.
3. The pipeline will discover the rule by its rule_id.

Rule schema
───────────
{
    "rule_id":          str  — unique rule identifier (matches RuleId constants)
    "name":             str  — human-readable rule name
    "description":      str  — what this rule checks
    "validation_type":  str  — ValidationType value
    "severity":         str  — Severity value (default if not overridden at runtime)
    "pipeline_stage":   str  — PipelineStage where this rule runs
    "is_blocking":      bool — whether failure halts the rest of the pipeline
    "enabled":          bool — can be toggled off for specific contracts
}
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from core.validation.validation_constants import (
    Severity,
    ValidationType,
    PipelineStage,
    RuleId,
)


# ════════════════════════════════════════════════════════════════════
# RULE DEFINITION  — data contract for a registered validation rule
# ════════════════════════════════════════════════════════════════════

@dataclass
class ValidationRuleDefinition:
    """Structural definition of a single validation rule entry."""
    rule_id:          str
    name:             str
    description:      str
    validation_type:  str
    severity:         str
    pipeline_stage:   str
    is_blocking:      bool                      = True
    enabled:          bool                      = True
    metadata:         dict                      = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "rule_id":         self.rule_id,
            "name":            self.name,
            "description":     self.description,
            "validation_type": self.validation_type,
            "severity":        self.severity,
            "pipeline_stage":  self.pipeline_stage,
            "is_blocking":     self.is_blocking,
            "enabled":         self.enabled,
            "metadata":        self.metadata,
        }


# ════════════════════════════════════════════════════════════════════
# BUILT-IN RULE REGISTRY
# ════════════════════════════════════════════════════════════════════

VALIDATION_RULE_REGISTRY: dict[str, ValidationRuleDefinition] = {

    # ── Upload stage ──────────────────────────────────────────────

    RuleId.UNSUPPORTED_FILE: ValidationRuleDefinition(
        rule_id         = RuleId.UNSUPPORTED_FILE,
        name            = "Unsupported File Type",
        description     = "Rejects files whose extension is not in the contract's allowed_file_types list.",
        validation_type = ValidationType.UPLOAD,
        severity        = Severity.ERROR,
        pipeline_stage  = PipelineStage.UPLOAD,
        is_blocking     = True,
    ),

    RuleId.FILE_TOO_LARGE: ValidationRuleDefinition(
        rule_id         = RuleId.FILE_TOO_LARGE,
        name            = "File Size Exceeded",
        description     = "Rejects files whose size exceeds the contract's max_file_size_mb limit.",
        validation_type = ValidationType.UPLOAD,
        severity        = Severity.ERROR,
        pipeline_stage  = PipelineStage.UPLOAD,
        is_blocking     = True,
    ),

    # ── File structure stage ──────────────────────────────────────

    RuleId.EMPTY_FILE: ValidationRuleDefinition(
        rule_id         = RuleId.EMPTY_FILE,
        name            = "Empty File",
        description     = "Rejects files that contain zero data rows (header-only or completely empty).",
        validation_type = ValidationType.STRUCTURE,
        severity        = Severity.ERROR,
        pipeline_stage  = PipelineStage.FILE_STRUCTURE,
        is_blocking     = True,
    ),

    RuleId.DUPLICATE_COLUMN: ValidationRuleDefinition(
        rule_id         = RuleId.DUPLICATE_COLUMN,
        name            = "Duplicate Column Names",
        description     = "Flags files that contain two or more columns with the same header name.",
        validation_type = ValidationType.STRUCTURE,
        severity        = Severity.ERROR,
        pipeline_stage  = PipelineStage.FILE_STRUCTURE,
        is_blocking     = True,
    ),

    RuleId.COLUMN_COUNT_MISMATCH: ValidationRuleDefinition(
        rule_id         = RuleId.COLUMN_COUNT_MISMATCH,
        name            = "Column Count Mismatch",
        description     = "Warns when the file has significantly more columns than the contract defines.",
        validation_type = ValidationType.STRUCTURE,
        severity        = Severity.WARNING,
        pipeline_stage  = PipelineStage.FILE_STRUCTURE,
        is_blocking     = False,
    ),

    # ── Required columns stage ────────────────────────────────────

    RuleId.REQUIRED_COLUMNS: ValidationRuleDefinition(
        rule_id         = RuleId.REQUIRED_COLUMNS,
        name            = "Required Columns Missing",
        description     = "Fails when one or more required columns defined in the contract are absent.",
        validation_type = ValidationType.SCHEMA,
        severity        = Severity.ERROR,
        pipeline_stage  = PipelineStage.REQUIRED_COLUMNS,
        is_blocking     = True,
    ),

    RuleId.UNKNOWN_COLUMNS: ValidationRuleDefinition(
        rule_id         = RuleId.UNKNOWN_COLUMNS,
        name            = "Unknown Columns Present",
        description     = "Warns when the file contains columns not in the contract's required or optional list.",
        validation_type = ValidationType.SCHEMA,
        severity        = Severity.WARNING,
        pipeline_stage  = PipelineStage.REQUIRED_COLUMNS,
        is_blocking     = False,
    ),

    # ── Datatype stage ────────────────────────────────────────────

    RuleId.INVALID_DATATYPE: ValidationRuleDefinition(
        rule_id         = RuleId.INVALID_DATATYPE,
        name            = "Invalid Datatype",
        description     = (
            "Fails when a cell value cannot be coerced to the type declared "
            "in the contract's column_types map."
        ),
        validation_type = ValidationType.DATATYPE,
        severity        = Severity.ERROR,
        pipeline_stage  = PipelineStage.DATATYPE,
        is_blocking     = True,
    ),

    # ── Schema stage ──────────────────────────────────────────────

    RuleId.SCHEMA_MISMATCH: ValidationRuleDefinition(
        rule_id         = RuleId.SCHEMA_MISMATCH,
        name            = "Schema Mismatch",
        description     = (
            "Fails when the file's column set does not match the expected schema "
            "defined in the upload contract or schema registry."
        ),
        validation_type = ValidationType.SCHEMA,
        severity        = Severity.ERROR,
        pipeline_stage  = PipelineStage.SCHEMA,
        is_blocking     = True,
    ),

    # ── Preview readiness stage ───────────────────────────────────

    RuleId.MISSING_REQUIRED_ROWS: ValidationRuleDefinition(
        rule_id         = RuleId.MISSING_REQUIRED_ROWS,
        name            = "Insufficient Rows",
        description     = "Fails when the file has fewer rows than the contract's min_rows threshold.",
        validation_type = ValidationType.STRUCTURE,
        severity        = Severity.ERROR,
        pipeline_stage  = PipelineStage.PREVIEW_READINESS,
        is_blocking     = True,
    ),
}


# ════════════════════════════════════════════════════════════════════
# REGISTRY QUERY API
# ════════════════════════════════════════════════════════════════════

def get_rule(rule_id: str) -> Optional[ValidationRuleDefinition]:
    """Return the rule definition, or None if not registered."""
    return VALIDATION_RULE_REGISTRY.get(rule_id)


def get_rules_for_stage(stage_id: str) -> list[ValidationRuleDefinition]:
    """Return all enabled rules assigned to a given pipeline stage."""
    return [
        r for r in VALIDATION_RULE_REGISTRY.values()
        if r.pipeline_stage == stage_id and r.enabled
    ]


def get_blocking_rules(stage_id: str | None = None) -> list[ValidationRuleDefinition]:
    """Return all blocking rules, optionally filtered by stage."""
    rules = VALIDATION_RULE_REGISTRY.values()
    return [
        r for r in rules
        if r.is_blocking and r.enabled
        and (stage_id is None or r.pipeline_stage == stage_id)
    ]


def list_all_rules() -> list[ValidationRuleDefinition]:
    """Return all registered rule definitions."""
    return list(VALIDATION_RULE_REGISTRY.values())


def list_rule_ids() -> list[str]:
    return list(VALIDATION_RULE_REGISTRY.keys())


def is_rule_blocking(rule_id: str) -> bool:
    rule = get_rule(rule_id)
    return rule.is_blocking if rule else False