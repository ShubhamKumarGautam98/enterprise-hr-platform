"""
shared/mock/workflow_mock.py
─────────────────────────────
Enterprise mock workflow data generation engine.

Generates realistic WorkflowRecord datasets covering the full
lifecycle of payroll and reconciliation workflows.

Uses canonical WorkflowRecord model from shared/models.py.
References workflow registry structure from workflow_registry.py.

NO business logic. Pure mock generation.
"""

from __future__ import annotations

import random
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional

from shared.models import WorkflowRecord


# ════════════════════════════════════════════════════════════════════
# SEED
# ════════════════════════════════════════════════════════════════════

_RNG = random.Random(77)


# ════════════════════════════════════════════════════════════════════
# REFERENCE DATA
# ════════════════════════════════════════════════════════════════════

# Mirrors workflow_registry.py structure — IDs must match registry
_WORKFLOW_DEFINITIONS: dict[str, dict] = {
    "payroll_input_creation": {
        "title":    "Payroll Input Creation",
        "category": "payroll",
        "steps":    ["upload", "validate", "review", "complete"],
    },
    "payroll_report_reconciliation": {
        "title":    "Payroll Report Reconciliation",
        "category": "payroll",
        "steps":    ["load_reports", "map_data", "reconcile", "review_exceptions", "sign_off"],
    },
    "e_banking_file_creation": {
        "title":    "E-Banking File Creation",
        "category": "payroll",
        "steps":    ["select_payroll", "configure", "generate", "confirm"],
    },
    "employee_data_reconciliation": {
        "title":    "Employee Data Reconciliation",
        "category": "reconciliation",
        "steps":    ["extract", "compare", "review", "resolve", "close"],
    },
    "leave_management": {
        "title":    "Leave Management",
        "category": "leave",
        "steps":    ["submit", "validate_balance", "approve", "update"],
    },
    "head_count_report": {
        "title":    "Head Count Report",
        "category": "reporting",
        "steps":    ["select_period", "pull_data", "generate_report", "export"],
    },
}

_WORKFLOW_STATUS_OPTIONS = [
    "completed",
    "in_progress",
    "in_progress",
    "blocked",
    "failed",
    "not_started",
]

_USERS = [
    "sarah.tan@acme.com",
    "james.lim@acme.com",
    "priya.kumar@acme.com",
    "michael.wong@acme.com",
    "nurul.huda@acme.com",
    "budi.santoso@acme.com",
    "rachel.ng@acme.com",
    "arjun.patel@acme.com",
]

_COMPANIES_SG = ["SG-TECH-001", "SG-FIN-002", "SG-RETAIL-003"]
_COMPANIES_ID = ["ID-TECH-001", "ID-MANUF-002", "ID-CONSULT-003"]

_PAYROLL_CYCLES = [
    "2024-01", "2024-02", "2024-03", "2024-04",
    "2024-05", "2024-06", "2024-07",
]


# ════════════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ════════════════════════════════════════════════════════════════════

def _random_past_datetime(days_back_max: int = 90) -> datetime:
    delta_seconds = _RNG.randint(0, days_back_max * 86400)
    return datetime.now(timezone.utc) - timedelta(seconds=delta_seconds)


def _step_progress(
    all_steps: list[str],
    current_step: str,
    status: str,
) -> tuple[int, float]:
    """Return (completed_steps, progress_percent) given the current state."""
    if status == "completed":
        completed = len(all_steps)
        progress  = 100.0
    elif status == "not_started":
        completed = 0
        progress  = 0.0
    else:
        idx       = all_steps.index(current_step) if current_step in all_steps else 0
        completed = idx
        progress  = round((idx / len(all_steps)) * 100, 1)
    return completed, progress


def _pick_current_step(steps: list[str], status: str) -> str:
    if status == "completed":
        return steps[-1]
    if status == "not_started":
        return steps[0]
    # In-progress, blocked, failed: pick a mid-point step
    mid_range = steps[1:] if len(steps) > 1 else steps
    return _RNG.choice(mid_range)


# ════════════════════════════════════════════════════════════════════
# CORE GENERATOR
# ════════════════════════════════════════════════════════════════════

def generate_mock_workflow(
    workflow_id: Optional[str] = None,
    country: str = "SGP",
    company_id: Optional[str] = None,
    payroll_cycle: Optional[str] = None,
    status: Optional[str] = None,
    initiated_by: Optional[str] = None,
) -> WorkflowRecord:
    """
    Generate a single realistic WorkflowRecord.

    Parameters
    ----------
    workflow_id    : Override workflow type (random if None).
    country        : ISO 3166-1 alpha-3.
    company_id     : Override company (country-appropriate random if None).
    payroll_cycle  : Override payroll cycle (random recent if None).
    status         : Override status (weighted random if None).
    initiated_by   : Override user (random if None).
    """
    wf_id    = workflow_id or _RNG.choice(list(_WORKFLOW_DEFINITIONS.keys()))
    wf_defn  = _WORKFLOW_DEFINITIONS[wf_id]
    steps    = wf_defn["steps"]

    if company_id is None:
        company_id = _RNG.choice(_COMPANIES_SG if country == "SGP" else _COMPANIES_ID)

    if payroll_cycle is None:
        payroll_cycle = _RNG.choice(_PAYROLL_CYCLES)

    if status is None:
        status = _RNG.choice(_WORKFLOW_STATUS_OPTIONS)

    if initiated_by is None:
        initiated_by = _RNG.choice(_USERS)

    current_step                = _pick_current_step(steps, status)
    completed_count, progress   = _step_progress(steps, current_step, status)

    started_at   = _random_past_datetime(60) if status != "not_started" else None
    completed_at = None
    if status == "completed" and started_at:
        # Complete 1–7 days after start
        offset = timedelta(days=_RNG.randint(1, 7))
        completed_at = started_at + offset

    return WorkflowRecord(
        workflow_record_id = str(uuid.uuid4()),
        workflow_id        = wf_id,
        workflow_title     = wf_defn["title"],
        company_id         = company_id,
        country            = country,
        payroll_cycle      = payroll_cycle,
        status             = status,
        current_step_id    = current_step,
        total_steps        = len(steps),
        completed_steps    = completed_count,
        progress_percent   = progress,
        started_at         = started_at,
        completed_at       = completed_at,
        initiated_by       = initiated_by,
        metadata           = {
            "category":        wf_defn["category"],
            "mock_generated":  True,
        },
    )


# ════════════════════════════════════════════════════════════════════
# DATASET GENERATORS
# ════════════════════════════════════════════════════════════════════

def generate_workflow_dataset(
    count: int = 30,
    country: str = "SGP",
    company_id: Optional[str] = None,
    workflow_id: Optional[str] = None,
) -> list[WorkflowRecord]:
    """Generate a list of varied WorkflowRecords."""
    return [
        generate_mock_workflow(
            workflow_id   = workflow_id,
            country       = country,
            company_id    = company_id,
        )
        for _ in range(count)
    ]


def generate_workflow_history(
    workflow_id: str,
    cycles: list[str],
    country: str = "SGP",
    company_id: Optional[str] = None,
) -> list[WorkflowRecord]:
    """
    Generate one WorkflowRecord per payroll cycle for a given workflow.

    Earlier cycles are completed; the latest may be in-progress.
    """
    records: list[WorkflowRecord] = []
    for i, cycle in enumerate(sorted(cycles)):
        is_latest = (i == len(cycles) - 1)
        status = _RNG.choice(["in_progress", "blocked"]) if is_latest else "completed"
        records.append(
            generate_mock_workflow(
                workflow_id   = workflow_id,
                country       = country,
                company_id    = company_id,
                payroll_cycle = cycle,
                status        = status,
            )
        )
    return records


def generate_operations_dashboard_data(
    country: str = "SGP",
    company_id: Optional[str] = None,
    payroll_cycle: str = "2024-07",
) -> dict[str, list[WorkflowRecord]]:
    """
    Generate a full set of workflow records for an operations dashboard.

    Returns a dict keyed by workflow_id.
    """
    result: dict[str, list[WorkflowRecord]] = {}
    for wf_id in _WORKFLOW_DEFINITIONS:
        count  = _RNG.randint(3, 8)
        status_pool = ["completed"] * 4 + ["in_progress"] * 2 + ["blocked"] * 1 + ["failed"] * 1
        records = [
            generate_mock_workflow(
                workflow_id   = wf_id,
                country       = country,
                company_id    = company_id,
                payroll_cycle = payroll_cycle,
                status        = _RNG.choice(status_pool),
            )
            for _ in range(count)
        ]
        result[wf_id] = records
    return result


# ════════════════════════════════════════════════════════════════════
# ANALYTICS HELPERS
# ════════════════════════════════════════════════════════════════════

def generate_workflow_summary(records: list[WorkflowRecord]) -> dict:
    """
    Return aggregate operational summary for a list of WorkflowRecords.
    """
    if not records:
        return {}

    status_dist: dict[str, int] = {}
    workflow_type_dist: dict[str, int] = {}

    for r in records:
        status_dist[r.status]         = status_dist.get(r.status, 0) + 1
        workflow_type_dist[r.workflow_id] = workflow_type_dist.get(r.workflow_id, 0) + 1

    completed = [r for r in records if r.status == "completed"]
    in_progress = [r for r in records if r.status == "in_progress"]
    blocked = [r for r in records if r.status == "blocked"]

    avg_progress = (
        round(sum(r.progress_percent for r in records) / len(records), 1)
        if records else 0.0
    )

    return {
        "total_workflows":       len(records),
        "completed":             len(completed),
        "in_progress":           len(in_progress),
        "blocked":               len(blocked),
        "completion_rate_pct":   round((len(completed) / len(records)) * 100, 1) if records else 0.0,
        "avg_progress_pct":      avg_progress,
        "status_distribution":   status_dist,
        "workflow_type_distribution": workflow_type_dist,
    }


def generate_kpi_metrics(
    sg_payroll: list,
    id_payroll: list,
    workflow_records: list[WorkflowRecord],
) -> dict:
    """
    Return top-level KPI metrics for a dashboard header panel.

    Accepts payroll record lists and workflow records.
    All values are derived from mock data — no calculations.
    """
    completed_wf = sum(1 for w in workflow_records if w.status == "completed")
    total_wf     = len(workflow_records)

    return {
        "sg_headcount":         len(sg_payroll),
        "id_headcount":         len(id_payroll),
        "total_headcount":      len(sg_payroll) + len(id_payroll),
        "workflows_completed":  completed_wf,
        "workflows_total":      total_wf,
        "completion_rate":      round((completed_wf / total_wf) * 100, 1) if total_wf else 0.0,
        "current_cycle":        "2024-07",
        "countries_active":     2,
    }


# ════════════════════════════════════════════════════════════════════
# PREBUILT DATASETS
# ════════════════════════════════════════════════════════════════════

MOCK_SG_WORKFLOWS: list[WorkflowRecord] = generate_workflow_dataset(
    count   = 30,
    country = "SGP",
)

MOCK_ID_WORKFLOWS: list[WorkflowRecord] = generate_workflow_dataset(
    count   = 20,
    country = "IDN",
)

MOCK_PAYROLL_INPUT_HISTORY: list[WorkflowRecord] = generate_workflow_history(
    workflow_id = "payroll_input_creation",
    cycles      = ["2024-01", "2024-02", "2024-03", "2024-04", "2024-05", "2024-06", "2024-07"],
    country     = "SGP",
)

MOCK_RECONCILIATION_HISTORY: list[WorkflowRecord] = generate_workflow_history(
    workflow_id = "payroll_report_reconciliation",
    cycles      = ["2024-01", "2024-02", "2024-03", "2024-04", "2024-05", "2024-06", "2024-07"],
    country     = "SGP",
)

MOCK_OPS_DASHBOARD: dict[str, list[WorkflowRecord]] = generate_operations_dashboard_data(
    country       = "SGP",
    payroll_cycle = "2024-07",
)