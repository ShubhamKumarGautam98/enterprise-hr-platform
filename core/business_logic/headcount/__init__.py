"""
core.business_logic.headcount
──────────────────────────────
Payroll Headcount Intelligence Engine for Singapore payroll operations.

Public API surface:
    generate_headcount_report  – Streamlit UI adapter
    run_headcount_pipeline     – full typed pipeline result
"""

from .headcount_processor import generate_headcount_report, run_headcount_pipeline
from .models import (
    HeadcountExportResult,
    HeadcountMetrics,
    HeadcountRuntimeResult,
    HeadcountValidationResult,
)

__all__ = [
    "generate_headcount_report",
    "run_headcount_pipeline",
    "HeadcountMetrics",
    "HeadcountValidationResult",
    "HeadcountRuntimeResult",
    "HeadcountExportResult",
]
