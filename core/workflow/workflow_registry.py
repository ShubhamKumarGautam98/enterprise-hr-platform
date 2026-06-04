"""
core/workflow/workflow_registry.py
───────────────────────────────────
Centralized config-driven workflow registry.

All workflow definitions live here as pure data structures.
No business logic. No validation rules.

Adding a new workflow
─────────────────────
1. Define a new entry in WORKFLOW_REGISTRY following the schema below.
2. The workflow engine and UI will pick it up automatically.

Workflow schema
───────────────
{
    "id":          str   — unique workflow identifier (matches registry key)
    "title":       str   — human-readable workflow title
    "description": str   — short description shown in UI
    "category":    str   — grouping (payroll | reconciliation | leave | reporting)
    "steps": [
        {
            "id":          str  — unique step identifier within this workflow
            "label":       str  — short step label (shown in stepper)
            "description": str  — longer description (shown below label)
            "icon":        str  — optional emoji/icon override
        },
        ...
    ]
}
"""

from __future__ import annotations


# ════════════════════════════════════════════════════════════════════
# WORKFLOW DEFINITIONS
# ════════════════════════════════════════════════════════════════════

WORKFLOW_REGISTRY: dict[str, dict] = {

    # ── Payroll workflows ──────────────────────────────────────────

    "payroll_input_creation": {
        "id":          "payroll_input_creation",
        "title":       "Payroll Input Creation",
        "description": "Upload, validate, and confirm payroll input data for the current cycle.",
        "category":    "payroll",
        "steps": [
            {
                "id":          "upload",
                "label":       "Upload Input Data",
                "description": "Upload payroll input files",
                "icon":        "📂",
            },
            {
                "id":          "validate",
                "label":       "Validate Data",
                "description": "Validate uploaded files",
                "icon":        "🔍",
            },
            {
                "id":          "review",
                "label":       "Review & Confirm",
                "description": "Review workflow summary",
                "icon":        "📋",
            },
            {
                "id":          "complete",
                "label":       "Complete",
                "description": "Workflow completed",
                "icon":        "✅",
            },
        ],
    },

    "payroll_report_reconciliation": {
        "id":          "payroll_report_reconciliation",
        "title":       "Payroll Report Reconciliation",
        "description": "Reconcile payroll reports against source data.",
        "category":    "payroll",
        "steps": [
            {
                "id":          "load_reports",
                "label":       "Load Reports",
                "description": "Import payroll reports",
                "icon":        "📥",
            },
            {
                "id":          "map_data",
                "label":       "Map Data",
                "description": "Map fields to reconciliation schema",
                "icon":        "🗂",
            },
            {
                "id":          "reconcile",
                "label":       "Reconcile",
                "description": "Run reconciliation checks",
                "icon":        "⚙",
            },
            {
                "id":          "review_exceptions",
                "label":       "Review Exceptions",
                "description": "Inspect flagged discrepancies",
                "icon":        "⚠️",
            },
            {
                "id":          "sign_off",
                "label":       "Sign Off",
                "description": "Approve reconciliation",
                "icon":        "✅",
            },
        ],
    },

    "e_banking_file_creation": {
        "id":          "e_banking_file_creation",
        "title":       "E-Banking File Creation",
        "description": "Generate e-banking disbursement files from approved payroll data.",
        "category":    "payroll",
        "steps": [
            {
                "id":          "select_payroll",
                "label":       "Select Payroll Run",
                "description": "Choose the approved payroll run",
                "icon":        "📌",
            },
            {
                "id":          "configure",
                "label":       "Configure Output",
                "description": "Set bank format and parameters",
                "icon":        "⚙",
            },
            {
                "id":          "generate",
                "label":       "Generate File",
                "description": "Create e-banking disbursement file",
                "icon":        "📤",
            },
            {
                "id":          "confirm",
                "label":       "Confirm & Download",
                "description": "Confirm and retrieve output file",
                "icon":        "✅",
            },
        ],
    },

    # ── Reconciliation workflows ───────────────────────────────────

    "employee_data_reconciliation": {
        "id":          "employee_data_reconciliation",
        "title":       "Employee Data Reconciliation",
        "description": "Reconcile employee master data against HR source systems.",
        "category":    "reconciliation",
        "steps": [
            {
                "id":          "extract",
                "label":       "Extract Data",
                "description": "Pull data from source systems",
                "icon":        "📥",
            },
            {
                "id":          "compare",
                "label":       "Compare Records",
                "description": "Identify discrepancies",
                "icon":        "🔄",
            },
            {
                "id":          "review",
                "label":       "Review Differences",
                "description": "Inspect and categorise exceptions",
                "icon":        "🔍",
            },
            {
                "id":          "resolve",
                "label":       "Resolve",
                "description": "Apply corrections or escalate",
                "icon":        "🛠",
            },
            {
                "id":          "close",
                "label":       "Close",
                "description": "Mark reconciliation complete",
                "icon":        "✅",
            },
        ],
    },

    # ── Leave workflows ────────────────────────────────────────────

    "leave_management": {
        "id":          "leave_management",
        "title":       "Leave Management",
        "description": "Process leave applications and update employee balances.",
        "category":    "leave",
        "steps": [
            {
                "id":          "submit",
                "label":       "Submit Leave",
                "description": "Enter leave request details",
                "icon":        "📝",
            },
            {
                "id":          "validate_balance",
                "label":       "Validate Balance",
                "description": "Check entitlement and balance",
                "icon":        "🔍",
            },
            {
                "id":          "approve",
                "label":       "Approve",
                "description": "Manager approval stage",
                "icon":        "✅",
            },
            {
                "id":          "update",
                "label":       "Update Records",
                "description": "Post to leave ledger",
                "icon":        "📋",
            },
        ],
    },

    # ── Reporting workflows ────────────────────────────────────────

    "head_count_report": {
        "id":          "head_count_report",
        "title":       "Head Count Report",
        "description": "Generate headcount reports from HR and payroll data.",
        "category":    "reporting",
        "steps": [
            {
                "id":          "select_period",
                "label":       "Select Period",
                "description": "Choose reporting period",
                "icon":        "📅",
            },
            {
                "id":          "pull_data",
                "label":       "Pull Data",
                "description": "Fetch headcount snapshot",
                "icon":        "📥",
            },
            {
                "id":          "generate_report",
                "label":       "Generate Report",
                "description": "Compile and format the report",
                "icon":        "📊",
            },
            {
                "id":          "export",
                "label":       "Export",
                "description": "Download or distribute report",
                "icon":        "📤",
            },
        ],
    },
}


# ════════════════════════════════════════════════════════════════════
# REGISTRY QUERY API
# ════════════════════════════════════════════════════════════════════

def get_workflow_definition(workflow_id: str) -> dict | None:
    """Return the workflow definition dict, or None if not registered."""
    return WORKFLOW_REGISTRY.get(workflow_id)


def get_workflow_steps(workflow_id: str) -> list[dict]:
    """Return ordered step list for a workflow, or empty list."""
    defn = get_workflow_definition(workflow_id)
    return defn["steps"] if defn else []


def get_step_ids(workflow_id: str) -> list[str]:
    return [s["id"] for s in get_workflow_steps(workflow_id)]


def list_workflows() -> list[str]:
    return list(WORKFLOW_REGISTRY.keys())


def list_workflows_by_category(category: str) -> list[dict]:
    return [
        defn for defn in WORKFLOW_REGISTRY.values()
        if defn.get("category") == category
    ]


def get_step_by_id(workflow_id: str, step_id: str) -> dict | None:
    for step in get_workflow_steps(workflow_id):
        if step["id"] == step_id:
            return step
    return None


def get_step_index(workflow_id: str, step_id: str) -> int:
    """Return 0-based index of a step, or -1 if not found."""
    ids = get_step_ids(workflow_id)
    return ids.index(step_id) if step_id in ids else -1
