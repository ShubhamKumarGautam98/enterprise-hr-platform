"""
countries/indonesia/payroll/adapters/gadjian_adapter.py
────────────────────────────────────────────────────────
Indonesia Gadjian payroll adapter.

Normalizes Gadjian CSV/XLSX export rows into canonical internal models.

NO business logic. NO BPJS calculation rules. NO PPh21 rules.
Pure transformation adapter.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from countries.base_adapter import BasePayrollAdapter
from countries.indonesia.payroll.mappings.gadjian_mappings import (
    GADJIAN_EMPLOYEE_COLUMN_MAP,
    GADJIAN_PAYROLL_COLUMN_MAP,
    GADJIAN_LEAVE_COLUMN_MAP,
    GADJIAN_EMPLOYMENT_STATUS_MAP,
    GADJIAN_EMPLOYMENT_TYPE_MAP,
    GADJIAN_LEAVE_TYPE_MAP,
    GADJIAN_PAYROLL_STATUS_MAP,
    GADJIAN_GENDER_MAP,
)
from shared.models import (
    EmployeeRecord,
    PayrollRecord,
    LeaveRecord,
    EmploymentStatus,
    EmploymentType,
    PayrollStatus,
    LeaveType,
    LeaveStatus,
)


class GadjianAdapter(BasePayrollAdapter):
    """
    Adapter for Gadjian Indonesia payroll exports.

    Handles Indonesian column names (Bahasa Indonesia labels)
    and maps them to canonical internal fields.
    """

    country_code   = "IDN"
    country_name   = "Indonesia"
    provider_name  = "Gadjian"
    schema_version = "1.0"

    employee_column_map = GADJIAN_EMPLOYEE_COLUMN_MAP
    payroll_column_map  = GADJIAN_PAYROLL_COLUMN_MAP
    leave_column_map    = GADJIAN_LEAVE_COLUMN_MAP

    # ════════════════════════════════════════════════════════════════
    # DATE PARSING — Indonesian exports typically use DD-MM-YYYY
    # ════════════════════════════════════════════════════════════════

    _DATE_FORMATS = ["%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d"]

    def _parse_date(self, raw: Any) -> date | None:
        if raw is None or raw == "":
            return None
        if isinstance(raw, date):
            return raw
        s = str(raw).strip()
        for fmt in self._DATE_FORMATS:
            try:
                return datetime.strptime(s, fmt).date()
            except ValueError:
                continue
        return None

    def _parse_datetime(self, raw: Any) -> datetime | None:
        if raw is None or raw == "":
            return None
        if isinstance(raw, datetime):
            return raw.replace(tzinfo=timezone.utc) if raw.tzinfo is None else raw
        s = str(raw).strip()
        try:
            return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)
        except ValueError:
            return None

    def _parse_bool(self, raw: Any) -> bool:
        if isinstance(raw, bool):
            return raw
        return str(raw).strip().lower() in ("ya", "yes", "true", "1", "y")

    def _normalize_gender(self, raw: Any) -> str | None:
        s = self.coerce_str(raw)
        return GADJIAN_GENDER_MAP.get(s, s[:1].upper() if s else None)

    # ════════════════════════════════════════════════════════════════
    # EMPLOYEE NORMALIZATION
    # ════════════════════════════════════════════════════════════════

    def normalize_employee_row(self, raw_row: dict[str, Any]) -> EmployeeRecord:
        mapped = self.map_row(raw_row, GADJIAN_EMPLOYEE_COLUMN_MAP)
        g = self.get_value

        raw_status = g(mapped, "employment_status", "Aktif")
        raw_type   = g(mapped, "employment_type", "Tetap")

        full_name  = self.coerce_str(g(mapped, "full_name"))
        first_name = self.coerce_str(g(mapped, "first_name"))
        last_name  = self.coerce_str(g(mapped, "last_name"))

        # Derive first/last from full_name if individual parts absent
        if not first_name and not last_name and full_name:
            parts      = full_name.split(" ", 1)
            first_name = parts[0]
            last_name  = parts[1] if len(parts) > 1 else ""

        return EmployeeRecord(
            employee_id         = self.coerce_str(g(mapped, "employee_id")),
            full_name           = full_name,
            first_name          = first_name,
            last_name           = last_name,
            national_id         = self.coerce_str(g(mapped, "national_id")),
            date_of_birth       = self._parse_date(g(mapped, "date_of_birth")) or date(1990, 1, 1),
            nationality         = self.coerce_str(g(mapped, "nationality"), "IDN"),
            gender              = self._normalize_gender(g(mapped, "gender")),
            employment_status   = EmploymentStatus(
                GADJIAN_EMPLOYMENT_STATUS_MAP.get(raw_status, "active")
            ),
            employment_type     = EmploymentType(
                GADJIAN_EMPLOYMENT_TYPE_MAP.get(raw_type, "full_time")
            ),
            hire_date           = self._parse_date(g(mapped, "hire_date")),
            termination_date    = self._parse_date(g(mapped, "termination_date")),
            company_id          = self.coerce_str(g(mapped, "company_id")),
            department          = self.coerce_str(g(mapped, "department")),
            job_title           = self.coerce_str(g(mapped, "job_title")),
            cost_center         = self.coerce_str(g(mapped, "cost_center")) or None,
            manager_id          = self.coerce_str(g(mapped, "manager_id")) or None,
            work_country        = "IDN",
            work_location       = self.coerce_str(g(mapped, "work_location")) or None,
            bank_code           = self.coerce_str(g(mapped, "bank_code")) or None,
            bank_account_number = self.coerce_str(g(mapped, "bank_account_number")) or None,
            currency            = self.coerce_str(g(mapped, "currency"), "IDR"),
            source_system       = "gadjian",
        )

    # ════════════════════════════════════════════════════════════════
    # PAYROLL NORMALIZATION
    # ════════════════════════════════════════════════════════════════

    def normalize_payroll_row(self, raw_row: dict[str, Any]) -> PayrollRecord:
        mapped = self.map_row(raw_row, GADJIAN_PAYROLL_COLUMN_MAP)
        g = self.get_value

        raw_status = g(mapped, "payroll_status", "Draft")

        return PayrollRecord(
            payroll_record_id   = self.coerce_str(g(mapped, "payroll_record_id")),
            employee_id         = self.coerce_str(g(mapped, "employee_id")),
            company_id          = self.coerce_str(g(mapped, "company_id")),
            payroll_cycle       = self.coerce_str(g(mapped, "payroll_cycle")),
            country             = "IDN",
            currency            = self.coerce_str(g(mapped, "currency"), "IDR"),
            payroll_provider    = "Gadjian",
            basic_salary        = self.coerce_float(g(mapped, "basic_salary")),
            gross_salary        = self.coerce_float(g(mapped, "gross_salary")),
            allowances_total    = self.coerce_float(g(mapped, "allowances_total")) or None,
            overtime_pay        = self.coerce_float(g(mapped, "overtime_pay")) or None,
            bonus               = self.coerce_float(g(mapped, "bonus")) or None,
            commission          = self.coerce_float(g(mapped, "commission")) or None,
            deductions_total    = self.coerce_float(g(mapped, "deductions_total")),
            employee_cpf        = self.coerce_float(g(mapped, "employee_cpf")) or None,   # BPJS employee
            employer_cpf        = self.coerce_float(g(mapped, "employer_cpf")) or None,   # BPJS employer
            income_tax          = self.coerce_float(g(mapped, "income_tax")) or None,      # PPh 21
            net_salary          = self.coerce_float(g(mapped, "net_salary")),
            unpaid_leave_days   = self.coerce_float(g(mapped, "unpaid_leave_days")) or None,
            unpaid_leave_amount = self.coerce_float(g(mapped, "unpaid_leave_amount")) or None,
            payment_date        = self._parse_date(g(mapped, "payment_date")),
            payment_method      = self.coerce_str(g(mapped, "payment_method"), "bank_transfer"),
            payroll_status      = PayrollStatus(
                GADJIAN_PAYROLL_STATUS_MAP.get(raw_status, "draft")
            ),
            source_system       = "gadjian",
        )

    # ════════════════════════════════════════════════════════════════
    # LEAVE NORMALIZATION
    # ════════════════════════════════════════════════════════════════

    def normalize_leave_row(self, raw_row: dict[str, Any]) -> LeaveRecord:
        mapped = self.map_row(raw_row, GADJIAN_LEAVE_COLUMN_MAP)
        g = self.get_value

        raw_leave_type   = g(mapped, "leave_type", "Lainnya")
        raw_leave_status = g(mapped, "leave_status", "Pending")

        return LeaveRecord(
            leave_record_id = self.coerce_str(g(mapped, "leave_record_id")),
            employee_id     = self.coerce_str(g(mapped, "employee_id")),
            company_id      = self.coerce_str(g(mapped, "company_id")),
            country         = "IDN",
            leave_type      = LeaveType(
                GADJIAN_LEAVE_TYPE_MAP.get(raw_leave_type, "other")
            ),
            leave_status    = LeaveStatus("pending"),   # normalized below
            start_date      = self._parse_date(g(mapped, "start_date")) or date.today(),
            end_date        = self._parse_date(g(mapped, "end_date"))   or date.today(),
            days_taken      = self.coerce_float(g(mapped, "days_taken"), 1.0),
            is_unpaid       = self._parse_bool(g(mapped, "is_unpaid")),
            balance_before  = self.coerce_float(g(mapped, "balance_before")) or None,
            balance_after   = self.coerce_float(g(mapped, "balance_after"))  or None,
            payroll_cycle   = self.coerce_str(g(mapped, "payroll_cycle")) or None,
            applied_by      = self.coerce_str(g(mapped, "applied_by")),
            approved_by     = self.coerce_str(g(mapped, "approved_by")) or None,
            applied_at      = self._parse_datetime(g(mapped, "applied_at")),
            approved_at     = self._parse_datetime(g(mapped, "approved_at")),
            remarks         = self.coerce_str(g(mapped, "remarks")) or None,
            source_system   = "gadjian",
        )