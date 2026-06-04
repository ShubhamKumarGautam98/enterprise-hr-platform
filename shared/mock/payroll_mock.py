"""
shared/mock/payroll_mock.py
────────────────────────────
Enterprise mock payroll data generation engine.

Generates realistic PayrollRecord datasets for Singapore and Indonesia.
Uses canonical PayrollRecord model from shared/models.py.

NO business logic. NO payroll calculations. Pure mock generation.
Salary figures are pre-set realistic ranges per seniority tier.
"""

from __future__ import annotations

import random
from datetime import date, datetime, timezone, timedelta
from typing import Optional

from shared.models import PayrollRecord, PayrollStatus
from shared.mock.employee_mock import MOCK_SG_EMPLOYEES, MOCK_ID_EMPLOYEES, EmployeeRecord


# ════════════════════════════════════════════════════════════════════
# SEED
# ════════════════════════════════════════════════════════════════════

_RNG = random.Random(99)


# ════════════════════════════════════════════════════════════════════
# REFERENCE DATA
# ════════════════════════════════════════════════════════════════════

# Salary bands (basic_salary) by seniority keyword — SGD
_SG_SALARY_BANDS: list[tuple[list[str], tuple[float, float]]] = [
    (["Junior", "Associate", "Intern", "Coordinator"],         (2_800,  4_500)),
    (["Analyst", "Specialist", "Executive", "Counsel"],        (4_500,  7_000)),
    (["Senior", "Contract"],                                   (6_500, 10_000)),
    (["Lead", "Manager", "Partner"],                           (9_000, 14_000)),
    (["Head", "Director", "VP", "CFO", "CTO", "COO", "CMO"],  (14_000, 25_000)),
]

# IDR — roughly 1 SGD ≈ 11,500 IDR (no live FX; this is mock)
_ID_SALARY_BANDS: list[tuple[list[str], tuple[float, float]]] = [
    (["Junior", "Associate", "Intern", "Coordinator"],         (5_000_000,  9_000_000)),
    (["Analyst", "Specialist", "Executive"],                   (9_000_000, 15_000_000)),
    (["Senior", "Contract"],                                   (14_000_000, 20_000_000)),
    (["Lead", "Manager"],                                      (18_000_000, 28_000_000)),
    (["Head", "Director", "VP", "CFO", "CTO", "COO", "CMO"],  (28_000_000, 55_000_000)),
]

_SG_PROVIDERS  = ["Talenox", "Payboy", "HReasily", "SimplePay SG"]
_ID_PROVIDERS  = ["Gadjian", "Talenta", "Sleekr HR", "PayrollBozz"]
_PAYMENT_METHODS = ["bank_transfer", "bank_transfer", "bank_transfer", "cheque"]


# ════════════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ════════════════════════════════════════════════════════════════════

def _salary_for_title(job_title: str, bands: list) -> float:
    for keywords, (low, high) in bands:
        if any(kw.lower() in job_title.lower() for kw in keywords):
            return round(_RNG.uniform(low, high), 2)
    return round(_RNG.uniform(bands[1][1][0], bands[1][1][1]), 2)


def _allowances(basic: float) -> float:
    """Allowances as a modest fraction of basic, rounded to 2dp."""
    return round(basic * _RNG.uniform(0.05, 0.20), 2)


def _overtime(basic: float) -> float:
    """Overtime for ~30% of records."""
    if _RNG.random() < 0.30:
        return round(basic * _RNG.uniform(0.02, 0.10), 2)
    return 0.0


def _sg_cpf(basic: float) -> tuple[float, float]:
    """
    Pre-set employee/employer CPF amounts as realistic percentages of basic.
    These are MOCK values — not real CPF calculation.
    Employee: ~20%, Employer: ~17%.
    """
    emp_cpf = round(basic * 0.20, 2)
    er_cpf  = round(basic * 0.17, 2)
    return emp_cpf, er_cpf


def _id_bpjs(basic: float) -> tuple[float, float]:
    """
    Pre-set employee/employer BPJS (Indonesian social insurance) mock amounts.
    Employee: ~2%, Employer: ~4%.
    """
    emp = round(basic * 0.02, 2)
    er  = round(basic * 0.04, 2)
    return emp, er


def _payment_date_for_cycle(payroll_cycle: str) -> date:
    """Return the 25th of the payroll month as payment date."""
    year, month = map(int, payroll_cycle.split("-"))
    return date(year, month, 25)


def _processed_at(payment_date: date) -> datetime:
    """Processing happens 2 days before payment."""
    dt = datetime(payment_date.year, payment_date.month, payment_date.day - 2,
                  10, 30, 0, tzinfo=timezone.utc)
    return dt


# ════════════════════════════════════════════════════════════════════
# CORE GENERATOR
# ════════════════════════════════════════════════════════════════════

def generate_mock_payroll_record(
    employee: EmployeeRecord,
    payroll_cycle: str,
    payroll_status: Optional[PayrollStatus] = None,
    payroll_provider: Optional[str] = None,
    upload_id: Optional[str] = None,
) -> PayrollRecord:
    """
    Generate a single realistic PayrollRecord for an employee.

    Parameters
    ----------
    employee        : Source EmployeeRecord (provides IDs, country, title).
    payroll_cycle   : YYYY-MM string for the cycle.
    payroll_status  : Override status; weighted random if None.
    payroll_provider: Override provider; country-appropriate default if None.
    upload_id       : Optional link to an UploadRecord.
    """
    is_sg = (employee.work_country == "SGP")
    bands = _SG_SALARY_BANDS if is_sg else _ID_SALARY_BANDS

    # Provider
    if payroll_provider is None:
        payroll_provider = _RNG.choice(_SG_PROVIDERS if is_sg else _ID_PROVIDERS)

    # Status
    if payroll_status is None:
        weights = [
            (PayrollStatus.PAID,       50),
            (PayrollStatus.APPROVED,   20),
            (PayrollStatus.PROCESSED,  15),
            (PayrollStatus.DRAFT,       10),
            (PayrollStatus.CANCELLED,   5),
        ]
        population, wts = zip(*weights)
        payroll_status = _RNG.choices(population, weights=wts, k=1)[0]

    # Salary components (mock values; no real calculation)
    basic = _salary_for_title(employee.job_title, bands)
    allowances = _allowances(basic)
    overtime   = _overtime(basic)
    bonus      = round(basic * _RNG.uniform(0, 0.15), 2) if _RNG.random() < 0.15 else 0.0
    gross      = round(basic + allowances + overtime + bonus, 2)

    if is_sg:
        emp_cpf, er_cpf = _sg_cpf(basic)
        income_tax = round(gross * _RNG.uniform(0.02, 0.08), 2)
        deductions = round(emp_cpf + income_tax, 2)
    else:
        emp_cpf, er_cpf = _id_bpjs(basic)
        income_tax = round(gross * _RNG.uniform(0.05, 0.15), 2)
        deductions = round(emp_cpf + income_tax, 2)

    net = round(gross - deductions, 2)

    # Unpaid leave (10% chance)
    unpaid_days = 0.0
    unpaid_amt  = 0.0
    if _RNG.random() < 0.10:
        unpaid_days = _RNG.choice([0.5, 1.0, 2.0])
        unpaid_amt  = round((basic / 22) * unpaid_days, 2)

    # Dates
    payment_date  = _payment_date_for_cycle(payroll_cycle)
    processed_at  = _processed_at(payment_date) if payroll_status in (
        PayrollStatus.PROCESSED, PayrollStatus.PAID
    ) else None

    # Record ID
    year, month = payroll_cycle.split("-")
    record_id = f"PR-{employee.work_country[:2]}-{year}{month}-{employee.employee_id.split('-')[-1]}"

    return PayrollRecord(
        payroll_record_id   = record_id,
        employee_id         = employee.employee_id,
        company_id          = employee.company_id,
        payroll_cycle       = payroll_cycle,
        country             = employee.work_country,
        currency            = employee.currency,
        payroll_provider    = payroll_provider,
        basic_salary        = basic,
        gross_salary        = gross,
        allowances_total    = allowances,
        overtime_pay        = overtime,
        bonus               = bonus,
        commission          = 0.0,
        deductions_total    = deductions,
        employee_cpf        = emp_cpf,
        employer_cpf        = er_cpf,
        income_tax          = income_tax,
        net_salary          = net,
        unpaid_leave_days   = unpaid_days if unpaid_days > 0 else None,
        unpaid_leave_amount = unpaid_amt  if unpaid_days > 0 else None,
        payment_date        = payment_date,
        payment_method      = _RNG.choice(_PAYMENT_METHODS),
        payroll_status      = payroll_status,
        processed_at        = processed_at,
        source_system       = "mock_engine_v1",
        upload_id           = upload_id,
    )


# ════════════════════════════════════════════════════════════════════
# DATASET GENERATORS
# ════════════════════════════════════════════════════════════════════

def generate_payroll_dataset(
    employees: list[EmployeeRecord],
    payroll_cycle: str,
    payroll_provider: Optional[str] = None,
    payroll_status: Optional[PayrollStatus] = None,
    upload_id: Optional[str] = None,
) -> list[PayrollRecord]:
    """
    Generate a full cycle payroll dataset for a list of employees.

    Terminated employees are excluded automatically.
    """
    from shared.models import EmploymentStatus
    active_employees = [
        e for e in employees
        if e.employment_status != EmploymentStatus.TERMINATED
    ]
    return [
        generate_mock_payroll_record(
            employee         = emp,
            payroll_cycle    = payroll_cycle,
            payroll_status   = payroll_status,
            payroll_provider = payroll_provider,
            upload_id        = upload_id,
        )
        for emp in active_employees
    ]


def generate_singapore_payroll(
    payroll_cycle: str = "2024-07",
    payroll_status: Optional[PayrollStatus] = None,
) -> list[PayrollRecord]:
    return generate_payroll_dataset(
        employees      = MOCK_SG_EMPLOYEES,
        payroll_cycle  = payroll_cycle,
        payroll_status = payroll_status,
    )


def generate_indonesia_payroll(
    payroll_cycle: str = "2024-07",
    payroll_status: Optional[PayrollStatus] = None,
) -> list[PayrollRecord]:
    return generate_payroll_dataset(
        employees      = MOCK_ID_EMPLOYEES,
        payroll_cycle  = payroll_cycle,
        payroll_status = payroll_status,
    )


def generate_multi_cycle_payroll(
    employees: list[EmployeeRecord],
    cycles: list[str],
    payroll_provider: Optional[str] = None,
) -> dict[str, list[PayrollRecord]]:
    """
    Generate payroll records across multiple cycles.

    Returns a dict keyed by payroll_cycle.
    """
    return {
        cycle: generate_payroll_dataset(
            employees        = employees,
            payroll_cycle    = cycle,
            payroll_provider = payroll_provider,
            payroll_status   = PayrollStatus.PAID,
        )
        for cycle in cycles
    }


# ════════════════════════════════════════════════════════════════════
# ANALYTICS HELPERS
# ════════════════════════════════════════════════════════════════════

def generate_payroll_summary(records: list[PayrollRecord]) -> dict:
    """
    Return aggregate summary statistics for a payroll dataset.

    Returns pre-computed mock totals — no business logic.
    """
    if not records:
        return {}

    total_gross   = sum(r.gross_salary for r in records)
    total_net     = sum(r.net_salary   for r in records)
    total_emp_cpf = sum(r.employee_cpf or 0.0 for r in records)
    total_er_cpf  = sum(r.employer_cpf or 0.0 for r in records)
    total_tax     = sum(r.income_tax   or 0.0 for r in records)

    status_dist: dict[str, int] = {}
    for r in records:
        k = r.payroll_status.value
        status_dist[k] = status_dist.get(k, 0) + 1

    provider_dist: dict[str, int] = {}
    for r in records:
        provider_dist[r.payroll_provider] = provider_dist.get(r.payroll_provider, 0) + 1

    return {
        "total_records":    len(records),
        "payroll_cycle":    records[0].payroll_cycle,
        "country":          records[0].country,
        "currency":         records[0].currency,
        "total_gross":      round(total_gross, 2),
        "total_net":        round(total_net, 2),
        "total_employee_cpf": round(total_emp_cpf, 2),
        "total_employer_cpf": round(total_er_cpf, 2),
        "total_income_tax": round(total_tax, 2),
        "avg_gross":        round(total_gross / len(records), 2),
        "avg_net":          round(total_net   / len(records), 2),
        "status_distribution":   status_dist,
        "provider_distribution": provider_dist,
    }


def generate_cycle_comparison(
    multi_cycle_data: dict[str, list[PayrollRecord]],
) -> list[dict]:
    """
    Return a list of summary dicts across cycles — ready for chart rendering.
    """
    return [
        {"cycle": cycle, **generate_payroll_summary(records)}
        for cycle, records in sorted(multi_cycle_data.items())
    ]


# ════════════════════════════════════════════════════════════════════
# PREBUILT DATASETS
# ════════════════════════════════════════════════════════════════════

MOCK_SG_PAYROLL_CURRENT: list[PayrollRecord] = generate_singapore_payroll("2024-07")
MOCK_ID_PAYROLL_CURRENT: list[PayrollRecord] = generate_indonesia_payroll("2024-07")

MOCK_SG_PAYROLL_HISTORY: dict[str, list[PayrollRecord]] = generate_multi_cycle_payroll(
    employees = MOCK_SG_EMPLOYEES,
    cycles    = ["2024-01", "2024-02", "2024-03", "2024-04", "2024-05", "2024-06"],
)