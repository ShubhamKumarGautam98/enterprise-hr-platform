"""
core/business_logic/variance/variance_classifier.py
─────────────────────────────────────────────────────
Variance classification runtime.

Classification bands (based on absolute variance_percent):
    0–5%      → Stable
    5–15%     → Moderate Movement
    15–30%    → Significant Movement
    > 30%     → High Variance

Severity tagging:
    Stable              → neutral
    Moderate Movement   → low
    Significant Movement→ medium
    High Variance       → high
    Headcount items     → handled separately (no % threshold)
    New / ceased items  → critical (April or May is zero while other is non-zero)

NO Streamlit. NO UI. Pure classification logic.
"""

from __future__ import annotations

from .models import VarianceRow


# ════════════════════════════════════════════════════════════════════
# CLASSIFICATION THRESHOLDS
# ════════════════════════════════════════════════════════════════════

_BANDS: list[tuple[float, str, str]] = [
    # (upper_bound_exclusive, classification, severity)
    (5.0,   "Stable",               "neutral"),
    (15.0,  "Moderate Movement",    "low"),
    (30.0,  "Significant Movement", "medium"),
    (float("inf"), "High Variance", "high"),
]

# Items that are counts, not monetary — skip % classification
_COUNT_ITEMS: set[str] = {"Employee Count"}

# Items where variance always warrants attention regardless of %
_SUMMARY_ITEMS: set[str] = {"NETT WAGES"}


# ════════════════════════════════════════════════════════════════════
# CLASSIFIER
# ════════════════════════════════════════════════════════════════════

class VarianceClassifier:
    """
    Stateless variance classification runtime.

    Mutates VarianceRow.classification and VarianceRow.severity in-place
    and returns the same list for chaining.

    Usage
    -----
    classifier = VarianceClassifier()
    classified_rows = classifier.classify(variance_rows)
    """

    def classify(self, rows: list[VarianceRow]) -> list[VarianceRow]:
        """
        Apply classification and severity tags to all rows.

        Parameters
        ----------
        rows : list[VarianceRow]
            Output of VarianceEngine.calculate() — unclassified.

        Returns
        -------
        list[VarianceRow]
            Same list with .classification and .severity populated.
        """
        for row in rows:
            row.classification, row.severity = self._classify_row(row)
        return rows

    # ────────────────────────────────────────────────────────────────
    # INTERNAL CLASSIFICATION LOGIC
    # ────────────────────────────────────────────────────────────────

    def _classify_row(self, row: VarianceRow) -> tuple[str, str]:
        """Return (classification, severity) for a single VarianceRow."""

        # Count items (headcount) — classify by absolute delta
        if row.pay_component in _COUNT_ITEMS:
            return self._classify_headcount(row)

        # New item (April zero, May non-zero)
        if row.april_value == 0.0 and row.may_value != 0.0:
            return "New Component", "critical"

        # Ceased item (April non-zero, May zero)
        if row.april_value != 0.0 and row.may_value == 0.0:
            return "Component Ceased", "critical"

        # Both zero — no payroll movement
        if row.april_value == 0.0 and row.may_value == 0.0:
            return "No Movement", "neutral"

        # Standard % band classification
        if row.variance_percent is None:
            return "Unclassified", "neutral"

        abs_pct = abs(row.variance_percent)
        for upper, classification, severity in _BANDS:
            if abs_pct < upper:
                # Elevate severity for summary items
                if row.pay_component in _SUMMARY_ITEMS and severity in ("low", "medium"):
                    severity = "high" if severity == "medium" else "medium"
                return classification, severity

        return "High Variance", "high"

    @staticmethod
    def _classify_headcount(row: VarianceRow) -> tuple[str, str]:
        """Special classification for Employee Count rows."""
        delta = row.may_value - row.april_value
        if delta == 0:
            return "Headcount Stable", "neutral"
        elif delta > 0:
            return "Headcount Increase", "low"
        else:
            return "Headcount Decrease", "medium"

    # ────────────────────────────────────────────────────────────────
    # COUNT HELPERS (for downstream analytics)
    # ────────────────────────────────────────────────────────────────

    def count_critical(self, rows: list[VarianceRow]) -> int:
        """Return count of rows with severity == 'high' or 'critical'."""
        return sum(1 for r in rows if r.severity in ("high", "critical"))

    def count_by_classification(self, rows: list[VarianceRow]) -> dict[str, int]:
        """Return {classification: count} mapping."""
        counts: dict[str, int] = {}
        for row in rows:
            counts[row.classification] = counts.get(row.classification, 0) + 1
        return counts
