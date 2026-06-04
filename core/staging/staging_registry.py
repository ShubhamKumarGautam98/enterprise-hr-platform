"""
core/staging/staging_registry.py
──────────────────────────────────
Centralized staging dataset type registry.

Defines what kinds of datasets can be staged, how they are categorized,
and which workflows they belong to. Pure config — no execution logic.

Adding a new staging dataset type
──────────────────────────────────
1. Define a StagingDatasetType entry in STAGING_DATASET_REGISTRY.
2. Optionally map it to workflows in WORKFLOW_STAGING_MAP.
3. StagingEngine will discover it by dataset_type_id.

Dataset type schema
────────────────────
{
    "dataset_type_id":   str  — unique identifier
    "label":             str  — human-readable name
    "model_class":       str  — canonical model class name (informational)
    "category":          str  — payroll | employee | leave | reconciliation
    "workflow_ids":      list — which workflows produce this dataset type
    "preview_enabled":   bool — whether this type supports preview rendering
}
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# ════════════════════════════════════════════════════════════════════
# STAGING DATASET TYPE  — definition contract
# ════════════════════════════════════════════════════════════════════

@dataclass
class StagingDatasetType:
    """Structural definition of a registered staging dataset type."""
    dataset_type_id: str
    label:           str
    model_class:     str                    # e.g. "PayrollRecord" — informational
    category:        str                    # payroll | employee | leave | reconciliation
    workflow_ids:    list[str]              = field(default_factory=list)
    preview_enabled: bool                   = True
    description:     str                    = ""
    metadata:        dict                   = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "dataset_type_id": self.dataset_type_id,
            "label":           self.label,
            "model_class":     self.model_class,
            "category":        self.category,
            "workflow_ids":    self.workflow_ids,
            "preview_enabled": self.preview_enabled,
            "description":     self.description,
        }


# ════════════════════════════════════════════════════════════════════
# STAGING STATUS CONSTANTS
# ════════════════════════════════════════════════════════════════════

class StagingStatus:
    PENDING           = "pending"
    STAGING           = "staging"
    STAGED            = "staged"
    READY_FOR_PREVIEW = "ready_for_preview"
    FAILED            = "failed"
    EXPIRED           = "expired"

    @classmethod
    def all(cls) -> list[str]:
        return [
            cls.PENDING,
            cls.STAGING,
            cls.STAGED,
            cls.READY_FOR_PREVIEW,
            cls.FAILED,
            cls.EXPIRED,
        ]

    @classmethod
    def is_terminal(cls, status: str) -> bool:
        return status in (cls.FAILED, cls.EXPIRED)

    @classmethod
    def is_preview_ready(cls, status: str) -> bool:
        return status == cls.READY_FOR_PREVIEW

    @classmethod
    def is_active(cls, status: str) -> bool:
        return status in (cls.STAGING, cls.STAGED, cls.READY_FOR_PREVIEW)


# ════════════════════════════════════════════════════════════════════
# STAGING DATASET CATEGORY CONSTANTS
# ════════════════════════════════════════════════════════════════════

class StagingCategory:
    PAYROLL        = "payroll"
    EMPLOYEE       = "employee"
    LEAVE          = "leave"
    RECONCILIATION = "reconciliation"
    WORKFLOW       = "workflow"

    @classmethod
    def all(cls) -> list[str]:
        return [
            cls.PAYROLL,
            cls.EMPLOYEE,
            cls.LEAVE,
            cls.RECONCILIATION,
            cls.WORKFLOW,
        ]


# ════════════════════════════════════════════════════════════════════
# BUILT-IN STAGING DATASET REGISTRY
# ════════════════════════════════════════════════════════════════════

STAGING_DATASET_REGISTRY: dict[str, StagingDatasetType] = {

    # ── Payroll datasets ──────────────────────────────────────────

    "PAYROLL_INPUT_RECORDS": StagingDatasetType(
        dataset_type_id = "PAYROLL_INPUT_RECORDS",
        label           = "Payroll Input Records",
        model_class     = "PayrollRecord",
        category        = StagingCategory.PAYROLL,
        workflow_ids    = ["payroll_input_creation"],
        preview_enabled = True,
        description     = (
            "Normalized payroll input records staged after adapter normalization "
            "and validation. Ready for preview and approval workflows."
        ),
    ),

    "PAYROLL_RECONCILIATION_RECORDS": StagingDatasetType(
        dataset_type_id = "PAYROLL_RECONCILIATION_RECORDS",
        label           = "Payroll Reconciliation Records",
        model_class     = "PayrollRecord",
        category        = StagingCategory.PAYROLL,
        workflow_ids    = ["payroll_report_reconciliation"],
        preview_enabled = True,
        description     = (
            "Payroll records staged for reconciliation. Contains both source A "
            "and source B datasets pending comparison."
        ),
    ),

    # ── Employee datasets ─────────────────────────────────────────

    "EMPLOYEE_MASTER_RECORDS": StagingDatasetType(
        dataset_type_id = "EMPLOYEE_MASTER_RECORDS",
        label           = "Employee Master Records",
        model_class     = "EmployeeRecord",
        category        = StagingCategory.EMPLOYEE,
        workflow_ids    = ["employee_data_reconciliation"],
        preview_enabled = True,
        description     = (
            "Normalized employee master records staged after upload and validation. "
            "Used for reconciliation and headcount reporting."
        ),
    ),

    # ── Leave datasets ────────────────────────────────────────────

    "LEAVE_RECORDS": StagingDatasetType(
        dataset_type_id = "LEAVE_RECORDS",
        label           = "Leave Records",
        model_class     = "LeaveRecord",
        category        = StagingCategory.LEAVE,
        workflow_ids    = ["leave_management"],
        preview_enabled = True,
        description     = (
            "Normalized leave records staged for balance validation and "
            "payroll deduction linkage."
        ),
    ),

    # ── Workflow audit datasets ───────────────────────────────────

    "WORKFLOW_AUDIT_RECORDS": StagingDatasetType(
        dataset_type_id = "WORKFLOW_AUDIT_RECORDS",
        label           = "Workflow Audit Records",
        model_class     = "WorkflowRecord",
        category        = StagingCategory.WORKFLOW,
        workflow_ids    = [],           # platform-wide; not workflow-specific
        preview_enabled = False,
        description     = (
            "Runtime workflow snapshot records used by dashboard and "
            "operations reporting. Not tied to a single workflow."
        ),
    ),
}


# ════════════════════════════════════════════════════════════════════
# WORKFLOW → DATASET TYPE MAPPING
# ════════════════════════════════════════════════════════════════════

#: Maps workflow_id → list of dataset_type_ids expected from that workflow.
#: Derived from STAGING_DATASET_REGISTRY; kept explicit for fast lookup.
WORKFLOW_STAGING_MAP: dict[str, list[str]] = {
    "payroll_input_creation":       ["PAYROLL_INPUT_RECORDS"],
    "payroll_report_reconciliation": ["PAYROLL_RECONCILIATION_RECORDS"],
    "employee_data_reconciliation":  ["EMPLOYEE_MASTER_RECORDS"],
    "leave_management":              ["LEAVE_RECORDS"],
    "head_count_report":             ["EMPLOYEE_MASTER_RECORDS"],
    "e_banking_file_creation":       ["PAYROLL_INPUT_RECORDS"],
}


# ════════════════════════════════════════════════════════════════════
# REGISTRY QUERY API
# ════════════════════════════════════════════════════════════════════

def get_dataset_type(dataset_type_id: str) -> Optional[StagingDatasetType]:
    """Return the dataset type definition, or None if not registered."""
    return STAGING_DATASET_REGISTRY.get(dataset_type_id)


def get_dataset_types_for_workflow(workflow_id: str) -> list[StagingDatasetType]:
    """Return all dataset type definitions expected for a workflow."""
    type_ids = WORKFLOW_STAGING_MAP.get(workflow_id, [])
    return [STAGING_DATASET_REGISTRY[tid] for tid in type_ids if tid in STAGING_DATASET_REGISTRY]


def get_dataset_types_for_category(category: str) -> list[StagingDatasetType]:
    """Return all registered dataset types in a given category."""
    return [
        dt for dt in STAGING_DATASET_REGISTRY.values()
        if dt.category == category
    ]


def list_all_dataset_types() -> list[StagingDatasetType]:
    """Return all registered staging dataset type definitions."""
    return list(STAGING_DATASET_REGISTRY.values())


def list_dataset_type_ids() -> list[str]:
    return list(STAGING_DATASET_REGISTRY.keys())


def is_preview_enabled(dataset_type_id: str) -> bool:
    dt = get_dataset_type(dataset_type_id)
    return dt.preview_enabled if dt else False