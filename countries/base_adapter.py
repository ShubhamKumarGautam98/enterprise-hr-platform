"""
countries/base_adapter.py
──────────────────────────
Abstract base class for all country payroll adapters.

Every country adapter inherits from BasePayrollAdapter and implements
the transformation interface. Adapters normalize raw external data
into canonical internal models.

Architecture rules:
  - No business calculations.
  - No country-specific business rules.
  - Only column mapping and data transformation.
  - Each country adapter is fully isolated.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from shared.models import EmployeeRecord, PayrollRecord, LeaveRecord


class BasePayrollAdapter(ABC):
    """
    Abstract interface for all country payroll adapters.

    Subclass this for each country / payroll provider combination.
    """

    # ── Metadata (override in subclass) ──────────────────────────

    country_code:     str = ""      # ISO 3166-1 alpha-3, e.g. "SGP"
    country_name:     str = ""      # e.g. "Singapore"
    provider_name:    str = ""      # e.g. "Talenox"
    schema_version:   str = "1.0"

    # ── Column mapping (override in subclass) ─────────────────────
    # Maps external column names → internal field names.
    # Example: {"Emp ID": "employee_id", "Full Name": "full_name"}

    employee_column_map:  dict[str, str] = {}
    payroll_column_map:   dict[str, str] = {}
    leave_column_map:     dict[str, str] = {}

    # ════════════════════════════════════════════════════════════════
    # REQUIRED INTERFACE
    # ════════════════════════════════════════════════════════════════

    @abstractmethod
    def normalize_employee_row(self, raw_row: dict[str, Any]) -> EmployeeRecord:
        """
        Transform a raw employee row dict into a canonical EmployeeRecord.

        raw_row keys are the external column names as-is from the source file.
        """
        ...

    @abstractmethod
    def normalize_payroll_row(self, raw_row: dict[str, Any]) -> PayrollRecord:
        """
        Transform a raw payroll row dict into a canonical PayrollRecord.
        """
        ...

    @abstractmethod
    def normalize_leave_row(self, raw_row: dict[str, Any]) -> LeaveRecord:
        """
        Transform a raw leave row dict into a canonical LeaveRecord.
        """
        ...

    # ════════════════════════════════════════════════════════════════
    # BATCH NORMALIZERS  — default implementation (override if needed)
    # ════════════════════════════════════════════════════════════════

    def normalize_employee_batch(
        self, raw_rows: list[dict[str, Any]]
    ) -> list[EmployeeRecord]:
        """Normalize a list of raw employee rows."""
        results: list[EmployeeRecord] = []
        for row in raw_rows:
            try:
                results.append(self.normalize_employee_row(row))
            except Exception as exc:
                # Adapter failures are isolated — log and skip the row
                self._on_row_error("employee", row, exc)
        return results

    def normalize_payroll_batch(
        self, raw_rows: list[dict[str, Any]]
    ) -> list[PayrollRecord]:
        """Normalize a list of raw payroll rows."""
        results: list[PayrollRecord] = []
        for row in raw_rows:
            try:
                results.append(self.normalize_payroll_row(row))
            except Exception as exc:
                self._on_row_error("payroll", row, exc)
        return results

    def normalize_leave_batch(
        self, raw_rows: list[dict[str, Any]]
    ) -> list[LeaveRecord]:
        """Normalize a list of raw leave rows."""
        results: list[LeaveRecord] = []
        for row in raw_rows:
            try:
                results.append(self.normalize_leave_row(row))
            except Exception as exc:
                self._on_row_error("leave", row, exc)
        return results

    # ════════════════════════════════════════════════════════════════
    # COLUMN MAPPING HELPERS
    # ════════════════════════════════════════════════════════════════

    def map_row(self, raw_row: dict[str, Any], column_map: dict[str, str]) -> dict[str, Any]:
        """
        Apply a column map to a raw row dict.

        Returns a new dict with internal field names as keys.
        Unmapped columns are discarded.
        """
        return {
            internal_key: raw_row[external_key]
            for external_key, internal_key in column_map.items()
            if external_key in raw_row
        }

    def get_value(
        self,
        mapped: dict[str, Any],
        field: str,
        default: Any = None,
    ) -> Any:
        """Safe accessor for a mapped field with a default."""
        return mapped.get(field, default)

    def coerce_float(self, value: Any, default: float = 0.0) -> float:
        """Convert a raw value to float, returning default on failure."""
        if value is None or value == "":
            return default
        try:
            return float(str(value).replace(",", "").strip())
        except (ValueError, TypeError):
            return default

    def coerce_int(self, value: Any, default: int = 0) -> int:
        try:
            return int(float(str(value).replace(",", "").strip()))
        except (ValueError, TypeError):
            return default

    def coerce_str(self, value: Any, default: str = "") -> str:
        if value is None:
            return default
        return str(value).strip()

    # ════════════════════════════════════════════════════════════════
    # ERROR HOOK  — override to add structured logging
    # ════════════════════════════════════════════════════════════════

    def _on_row_error(
        self,
        record_type: str,
        raw_row: dict[str, Any],
        exc: Exception,
    ) -> None:
        """
        Called when a row normalization fails.

        Default implementation prints to stderr.
        Override to integrate with platform logging or error tracking.
        """
        import sys
        print(
            f"[{self.__class__.__name__}] {record_type} row error: {exc}  |  row keys: {list(raw_row.keys())}",
            file=sys.stderr,
        )

    # ════════════════════════════════════════════════════════════════
    # ADAPTER METADATA
    # ════════════════════════════════════════════════════════════════

    def describe(self) -> dict:
        return {
            "adapter_class":   self.__class__.__name__,
            "country_code":    self.country_code,
            "country_name":    self.country_name,
            "provider_name":   self.provider_name,
            "schema_version":  self.schema_version,
            "employee_columns": list(self.employee_column_map.keys()),
            "payroll_columns":  list(self.payroll_column_map.keys()),
            "leave_columns":    list(self.leave_column_map.keys()),
        }