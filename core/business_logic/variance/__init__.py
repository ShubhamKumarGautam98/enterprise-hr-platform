"""
core/business_logic/variance/__init__.py
─────────────────────────────────────────
Variance business logic package.

Public API — import from here for clean consumer code:

    from core.business_logic.variance import VarianceProcessor, VarianceProcessingResult
"""

from .models import VarianceRow, VarianceSummary, VarianceProcessingResult
from .variance_processor import VarianceProcessor

__all__ = [
    "VarianceRow",
    "VarianceSummary",
    "VarianceProcessingResult",
    "VarianceProcessor",
]
