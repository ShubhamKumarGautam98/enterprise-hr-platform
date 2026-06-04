"""
core/business_logic/cost_report/__init__.py
────────────────────────────────────────────
Public API surface for the Cost Report enterprise module.

Import from here — never from sub-modules directly.
"""

from .cost_processor import CostReportProcessor
from .cost_models import (
    CostReportResult,
    CostValidationResult,
    CostAnalyticsData,
    AuditEntry,
    WorkflowState,
)
from .cost_review_engine import CostReviewEngine, AllocationInsight, InsightSummary
from .cost_analytics import CostAnalyticsEngine
from .cost_exporter import CostExporter
from .cost_validator import CostValidator
from .cost_governance import CostGovernanceEngine
from .cost_audit import CostAuditEngine
from .cost_runtime_mapper import CostRuntimeMapper
from .cost_runtime_state import CostRuntimeState
from .cost_ui_contracts import (
    KPIItem,
    ReviewCard,
    GovernanceAlert,
    GovernanceSummary,
    ExportArtifact,
    AuditTimelineItem,
    PreviewPayload,
    UploadPayload,
)
from .cost_constants import (
    WORKFLOW_ID,
    MODULE_TITLE,
    MODULE_SUBTITLE,
    SUPPORTED_REPORT_TYPES,
    DEFAULT_NET_PAY_COL,
    DEFAULT_PAYROLL_COMPONENTS,
    GOVERNANCE_LABELS,
    SEVERITY_COLORS,
    KPI_LABELS,
)

# Aliases matching prompt naming convention
ReviewInsight = AllocationInsight
ReviewSummary = InsightSummary

__all__ = [
    # Processor
    "CostReportProcessor",
    # Models
    "CostReportResult",
    "CostValidationResult",
    "CostAnalyticsData",
    "AuditEntry",
    "WorkflowState",
    # Engines
    "CostReviewEngine",
    "CostAnalyticsEngine",
    "CostExporter",
    "CostValidator",
    "CostGovernanceEngine",
    "CostAuditEngine",
    "CostRuntimeMapper",
    "CostRuntimeState",
    # Insight aliases
    "AllocationInsight",
    "InsightSummary",
    "ReviewInsight",
    "ReviewSummary",
    # UI contracts
    "KPIItem",
    "ReviewCard",
    "GovernanceAlert",
    "GovernanceSummary",
    "ExportArtifact",
    "AuditTimelineItem",
    "PreviewPayload",
    "UploadPayload",
    # Constants
    "WORKFLOW_ID",
    "MODULE_TITLE",
    "MODULE_SUBTITLE",
    "SUPPORTED_REPORT_TYPES",
    "DEFAULT_NET_PAY_COL",
    "DEFAULT_PAYROLL_COMPONENTS",
    "GOVERNANCE_LABELS",
    "SEVERITY_COLORS",
    "KPI_LABELS",
]