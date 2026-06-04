"""
Typed data models for the Payroll Headcount Intelligence Engine.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import pandas as pd


@dataclass
class HeadcountValidationResult:
    """Result of validating a single input file."""

    is_valid: bool
    file_label: str                          # "Payroll" | "MPC"
    row_count: int = 0
    column_names: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    cleaned_df: Optional[pd.DataFrame] = None

    @property
    def has_warnings(self) -> bool:
        return len(self.warnings) > 0


@dataclass
class HeadcountMetrics:
    """KPI metrics produced after reconciliation."""

    total_employees: int = 0
    employees_mapped: int = 0
    missing_org_group: int = 0
    mapping_percentage: float = 0.0
    total_headcount: int = 0
    operating_group_distribution: Dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, object]:
        return {
            "total": self.total_employees,
            "mapped": self.employees_mapped,
            "missing": self.missing_org_group,
            "mapping_pct": round(self.mapping_percentage, 2),
            "total_headcount": self.total_headcount,
            "og_distribution": self.operating_group_distribution,
        }


@dataclass
class HeadcountExportResult:
    """Result of the Excel export step."""

    success: bool
    excel_bytes: Optional[bytes] = None
    sheet_names: List[str] = field(default_factory=list)
    error: Optional[str] = None


@dataclass
class HeadcountRuntimeResult:
    """Final result object returned by the processor."""

    success: bool
    detail_df: Optional[pd.DataFrame] = None
    missing_df: Optional[pd.DataFrame] = None
    metrics: Optional[HeadcountMetrics] = None
    export: Optional[HeadcountExportResult] = None
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    # Convenience accessors expected by the Streamlit UI layer
    @property
    def excel_bytes(self) -> Optional[bytes]:
        return self.export.excel_bytes if self.export else None

    @property
    def metrics_dict(self) -> Dict[str, object]:
        return self.metrics.as_dict() if self.metrics else {}
