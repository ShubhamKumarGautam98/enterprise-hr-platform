"""
core/business_logic/variance/models.py
────────────────────────────────────────
Enterprise runtime data models for Payroll Variance processing.

All dataclasses are plain Python — no Streamlit, no Pandas, no UI dependencies.
They serve as the typed contract between runtime layers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional
import io


# ════════════════════════════════════════════════════════════════════
# ROW-LEVEL MODEL
# ════════════════════════════════════════════════════════════════════

@dataclass
class VarianceRow:
    """
    Single pay-component row after full processing pipeline.

    Produced by VarianceEngine → enriched by VarianceClassifier.
    """
    company:          str
    pay_component:    str
    april_value:      float
    may_value:        float
    variance:         float
    variance_percent: Optional[float]   # None when April is zero
    classification:   str               = "Unclassified"
    severity:         str               = "neutral"       # neutral | low | medium | high | critical
    remarks:          str               = ""


# ════════════════════════════════════════════════════════════════════
# SUMMARY MODEL
# ════════════════════════════════════════════════════════════════════

@dataclass
class VarianceSummary:
    """
    Aggregated payroll-level summary metrics.

    Produced by VarianceProcessor after full pipeline execution.
    """
    total_companies:        int
    total_variance:         float
    total_headcount:        int
    critical_variances:     int
    payroll_growth_percent: Optional[float]

    # Absolute payroll figures
    total_april_wages:      float = 0.0
    total_may_wages:        float = 0.0

    # Headcount movement
    april_headcount:        int   = 0
    may_headcount:          int   = 0


# ════════════════════════════════════════════════════════════════════
# PROCESSING RESULT
# ════════════════════════════════════════════════════════════════════

@dataclass
class VarianceProcessingResult:
    """
    Complete output of VarianceProcessor.execute().

    Consumers (UI pages) should read from this object only.
    All fields are optional — check before rendering.
    """

    # Normalised per-company data: {company_name: [raw_row_dicts]}
    normalized_data:    dict[str, list[dict]]                = field(default_factory=dict)

    # Flat list of all classified VarianceRows
    variance_rows:      list[VarianceRow]                    = field(default_factory=list)

    # Aggregated summary metrics
    summary:            Optional[VarianceSummary]            = None

    # Pandas DataFrames for UI rendering
    summary_dataframe:  Optional[Any]                        = None   # company-level summary df
    company_dataframe:  Optional[Any]                        = None   # full detail df

    # Chart-ready analytics datasets (plain dicts / lists)
    analytics_data:     dict[str, Any]                       = field(default_factory=dict)

    # BytesIO export workbook
    export_file:        Optional[bytes]                      = None

    # Runtime telemetry
    runtime_metrics:    dict[str, Any]                       = field(default_factory=dict)

    # Audit log entries: list of {timestamp, event, detail}
    audit_entries:      list[dict[str, str]]                 = field(default_factory=list)

    # Workflow state string for UI display
    workflow_state:     str                                  = "IDLE"

    # Error message if processing failed
    error:              Optional[str]                        = None
