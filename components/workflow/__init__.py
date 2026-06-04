"""
core/workflow/__init__.py
─────────────────────────
Workflow engine package.

Primary public API:
    from core.workflow.workflow_engine import WorkflowEngine

Everything else in this package is an implementation detail.
"""

from core.workflow.workflow_engine import WorkflowEngine, get_workflow_status_for_display
from core.workflow.workflow_constants import WorkflowStatus, StepStatus
from core.workflow.workflow_registry import (
    WORKFLOW_REGISTRY,
    get_workflow_definition,
    list_workflows,
    list_workflows_by_category,
)
from core.workflow.workflow_context import (
    init_workflow_session,
    get_active_workflow_id,
    get_active_stage,
    get_workflow_progress,
)

__all__ = [
    "WorkflowEngine",
    "WorkflowStatus",
    "StepStatus",
    "WORKFLOW_REGISTRY",
    "get_workflow_definition",
    "list_workflows",
    "list_workflows_by_category",
    "get_workflow_status_for_display",
    "init_workflow_session",
    "get_active_workflow_id",
    "get_active_stage",
    "get_workflow_progress",
]
