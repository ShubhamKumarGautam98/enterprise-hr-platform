"""
core/business_logic/cost_report/cost_review_engine.py
───────────────────────────────────────────────────────
CostReviewEngine — Enterprise Review & Governance Layer.

Responsibilities
────────────────
- Wrap legacy.smart_review.generate_insights()
- Standardize review insights into governance-ready structures
- Classify findings by severity (high / medium / low / info)
- Expose severity summaries for audit and workflow runtimes

Architecture compliance
───────────────────────
✅ NO rendering — pure data layer
✅ NO Streamlit
✅ NO finance processing logic
✅ Delegates entirely to legacy.smart_review
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .legacy.smart_review import generate_insights, summarise_insights, AllocationInsight


# ════════════════════════════════════════════════════════════════════
# GOVERNANCE STRUCTURES
# ════════════════════════════════════════════════════════════════════

@dataclass
class ReviewInsight:
    """
    Governance-normalized insight record.
    Wraps AllocationInsight with enterprise classification metadata.
    """
    id: str
    title: str
    category: str
    severity: str                    # high | medium | low | info
    body: str
    evidence: str = ""
    recommendation: str = ""
    employee_id: str = ""
    insight_type: str = ""
    resolved: bool = False
    resolution: str = ""             # accepted | rejected | followup

    # Governance classification
    governance_tier: str = ""        # critical | standard | advisory
    audit_required: bool = False


@dataclass
class ReviewSummary:
    """Severity summary for workflow and audit runtimes."""
    total: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    info: int = 0

    # Derived governance flags
    has_blockers: bool = False       # any high severity
    has_warnings: bool = False       # any medium severity
    governance_status: str = ""      # CLEAR | REVIEW_REQUIRED | BLOCKED

    def to_dict(self) -> dict:
        return {
            "total":             self.total,
            "high":              self.high,
            "medium":            self.medium,
            "low":               self.low,
            "info":              self.info,
            "has_blockers":      self.has_blockers,
            "has_warnings":      self.has_warnings,
            "governance_status": self.governance_status,
        }


# ════════════════════════════════════════════════════════════════════
# ENGINE
# ════════════════════════════════════════════════════════════════════

class CostReviewEngine:
    """
    Enterprise review engine for cost allocation governance.

    Wraps legacy.smart_review to produce standardized, governance-ready
    review structures. Supports audit runtime and workflow state resolution.

    Usage
    ─────
        engine = CostReviewEngine()
        insights = engine.generate(results, overrides)
        summary  = engine.summarise(insights)
    """

    # Severity → governance tier mapping
    _GOVERNANCE_TIERS: dict[str, str] = {
        "high":   "critical",
        "medium": "standard",
        "low":    "advisory",
        "info":   "advisory",
    }

    # Insight types that always require audit trail
    _AUDIT_REQUIRED_TYPES: frozenset[str] = frozenset({
        "missing_mpc",
        "nett_mismatch",
        "negative_allocation",
        "override_audit",
    })

    # ────────────────────────────────────────────────────────────────
    # PUBLIC API
    # ────────────────────────────────────────────────────────────────

    def generate(
        self,
        results: dict,
        overrides: list,
        threshold_pct: float = 0.0,
        abnormal_pct_ceiling: float = 120.0,
    ) -> list[ReviewInsight]:
        """
        Generate governance-ready review insights from processed results.

        Delegates insight extraction to legacy.smart_review.generate_insights()
        and enriches each finding with governance classification.

        Parameters
        ──────────
        results : dict
            Period-keyed results dict from CostReportProcessor / legacy engine.
        overrides : list
            Active manual CC overrides list.
        threshold_pct : float
            Minimum allocation percentage threshold (passed to legacy engine).
        abnormal_pct_ceiling : float
            Ceiling for abnormal % detection (passed to legacy engine).

        Returns
        ───────
        list[ReviewInsight]
            Governance-enriched, severity-sorted insights.
        """
        raw_insights: list[AllocationInsight] = generate_insights(
            results=results,
            overrides=overrides,
            threshold_pct=threshold_pct,
            abnormal_pct_ceiling=abnormal_pct_ceiling,
        )

        return [self._normalize(insight) for insight in raw_insights]

    def summarise(self, insights: list[ReviewInsight]) -> ReviewSummary:
        """
        Build a governance-ready severity summary from a list of ReviewInsights.

        Parameters
        ──────────
        insights : list[ReviewInsight]

        Returns
        ───────
        ReviewSummary
            Counts by severity plus derived governance status flags.
        """
        counts = {
            "high":   sum(1 for i in insights if i.severity == "high"),
            "medium": sum(1 for i in insights if i.severity == "medium"),
            "low":    sum(1 for i in insights if i.severity == "low"),
            "info":   sum(1 for i in insights if i.severity == "info"),
        }
        total        = len(insights)
        has_blockers = counts["high"] > 0
        has_warnings = counts["medium"] > 0

        if has_blockers:
            governance_status = "BLOCKED"
        elif has_warnings:
            governance_status = "REVIEW_REQUIRED"
        else:
            governance_status = "CLEAR"

        return ReviewSummary(
            total=total,
            high=counts["high"],
            medium=counts["medium"],
            low=counts["low"],
            info=counts["info"],
            has_blockers=has_blockers,
            has_warnings=has_warnings,
            governance_status=governance_status,
        )

    # ────────────────────────────────────────────────────────────────
    # FILTERING HELPERS  (governance / audit runtimes)
    # ────────────────────────────────────────────────────────────────

    def by_severity(
        self,
        insights: list[ReviewInsight],
        severity: str,
    ) -> list[ReviewInsight]:
        """Return insights filtered to a single severity level."""
        return [i for i in insights if i.severity == severity]

    def high_severity(self, insights: list[ReviewInsight]) -> list[ReviewInsight]:
        return self.by_severity(insights, "high")

    def medium_severity(self, insights: list[ReviewInsight]) -> list[ReviewInsight]:
        return self.by_severity(insights, "medium")

    def governance_warnings(self, insights: list[ReviewInsight]) -> list[ReviewInsight]:
        """Return all critical-tier (high + medium) insights."""
        return [i for i in insights if i.severity in ("high", "medium")]

    def reconciliation_exceptions(self, insights: list[ReviewInsight]) -> list[ReviewInsight]:
        """Return NETT reconciliation mismatch insights."""
        return [i for i in insights if i.insight_type == "nett_mismatch"]

    def audit_required(self, insights: list[ReviewInsight]) -> list[ReviewInsight]:
        """Return insights that require a formal audit trail entry."""
        return [i for i in insights if i.audit_required]

    # ────────────────────────────────────────────────────────────────
    # INTERNAL
    # ────────────────────────────────────────────────────────────────

    def _normalize(self, raw: AllocationInsight) -> ReviewInsight:
        """
        Convert a legacy AllocationInsight into a governance-ready ReviewInsight.
        Adds tier classification and audit flag — does not modify source data.
        """
        tier          = self._GOVERNANCE_TIERS.get(raw.severity, "advisory")
        audit_needed  = raw.insight_type in self._AUDIT_REQUIRED_TYPES

        return ReviewInsight(
            id=raw.id,
            title=raw.title,
            category=raw.category,
            severity=raw.severity,
            body=raw.body,
            evidence=raw.evidence,
            recommendation=raw.recommendation,
            employee_id=raw.employee_id,
            insight_type=raw.insight_type,
            resolved=raw.resolved,
            resolution=raw.resolution,
            governance_tier=tier,
            audit_required=audit_needed,
        )

        # ════════════════════════════════════════════════════════════════════
# BACKWARD COMPATIBILITY ALIASES
# Temporary stabilization aliases for older runtime imports.
# Remove after full platform-wide import migration.
# ════════════════════════════════════════════════════════════════════

InsightSummary = ReviewSummary
AllocationInsight = ReviewInsight