"""
shared/mock/employee_mock.py
─────────────────────────────
Enterprise mock employee data generation engine.

Generates realistic EmployeeRecord datasets for Singapore and Indonesia.
Uses canonical EmployeeRecord model from shared/models.py.

NO business logic. NO calculations. Pure mock generation.
"""

from __future__ import annotations

import random
from datetime import date, datetime, timezone, timedelta
from typing import Optional

from shared.models import (
    EmployeeRecord,
    EmploymentStatus,
    EmploymentType,
)


# ════════════════════════════════════════════════════════════════════
# SEED — keeps datasets deterministic across runs
# ════════════════════════════════════════════════════════════════════

_RNG = random.Random(42)


# ════════════════════════════════════════════════════════════════════
# REFERENCE DATA
# ════════════════════════════════════════════════════════════════════

_SG_FIRST_NAMES = [
    "Wei Ling", "Jun Jie", "Hui Ying", "Kai Xiang", "Mei Fen",
    "Zhi Wei", "Xiu Ying", "Boon Kiat", "Shu Min", "Ravi",
    "Priya", "Arjun", "Nadia", "Farhan", "Siti",
    "Ahmad", "Nur Aisyah", "Benjamin", "Rachel", "Nicholas",
]
_SG_LAST_NAMES = [
    "Tan", "Lim", "Lee", "Wong", "Ng",
    "Chen", "Goh", "Chua", "Ong", "Teo",
    "Kumar", "Singh", "Patel", "Ibrahim", "Abdullah",
    "Malik", "Yeo", "Koh", "Chong", "Sim",
]

_ID_FIRST_NAMES = [
    "Budi", "Siti", "Andi", "Dewi", "Rizky",
    "Putri", "Dian", "Agus", "Rina", "Hendra",
    "Fitriani", "Muhammad", "Aditya", "Lestari", "Wahyu",
    "Nurul", "Farida", "Irfan", "Yuliana", "Bambang",
]
_ID_LAST_NAMES = [
    "Santoso", "Wijaya", "Kusuma", "Wibowo", "Pratama",
    "Sari", "Handoko", "Nugroho", "Utama", "Rahayu",
    "Susanto", "Hartono", "Gunawan", "Setiawan", "Purnomo",
    "Hidayat", "Saputra", "Permata", "Rahardjo", "Putra",
]

_DEPARTMENTS = [
    "Engineering",
    "Product",
    "Finance",
    "Human Resources",
    "Operations",
    "Sales",
    "Marketing",
    "Legal & Compliance",
    "Customer Success",
    "IT Infrastructure",
]

_JOB_TITLES_BY_DEPT: dict[str, list[str]] = {
    "Engineering": [
        "Junior Software Engineer", "Software Engineer",
        "Senior Software Engineer", "Lead Engineer", "Engineering Manager",
    ],
    "Product": [
        "Associate Product Manager", "Product Manager",
        "Senior Product Manager", "Group Product Manager", "VP of Product",
    ],
    "Finance": [
        "Finance Analyst", "Senior Finance Analyst",
        "Finance Manager", "Senior Finance Manager", "CFO",
    ],
    "Human Resources": [
        "HR Coordinator", "HR Business Partner",
        "Senior HR Business Partner", "HR Manager", "VP of People",
    ],
    "Operations": [
        "Operations Analyst", "Operations Specialist",
        "Operations Manager", "Senior Operations Manager", "COO",
    ],
    "Sales": [
        "Sales Development Representative", "Account Executive",
        "Senior Account Executive", "Sales Manager", "VP of Sales",
    ],
    "Marketing": [
        "Marketing Coordinator", "Marketing Specialist",
        "Senior Marketing Manager", "Head of Marketing", "CMO",
    ],
    "Legal & Compliance": [
        "Legal Counsel", "Senior Legal Counsel",
        "Compliance Officer", "Head of Legal", "General Counsel",
    ],
    "Customer Success": [
        "Customer Success Associate", "Customer Success Manager",
        "Senior CSM", "Head of Customer Success", "VP of Customer Success",
    ],
    "IT Infrastructure": [
        "IT Support Analyst", "Systems Administrator",
        "Senior Systems Engineer", "Infrastructure Manager", "CTO",
    ],
}

_SG_BANKS = ["DBS", "OCBC", "UOB", "Standard Chartered", "HSBC", "Maybank", "Citibank"]
_ID_BANKS = ["BCA", "BNI", "BRI", "Mandiri", "CIMB Niaga", "Danamon", "Permata Bank"]

_COST_CENTERS: dict[str, list[str]] = {
    "Engineering":         ["CC-ENG-001", "CC-ENG-002"],
    "Product":             ["CC-PDT-001"],
    "Finance":             ["CC-FIN-001"],
    "Human Resources":     ["CC-HR-001"],
    "Operations":          ["CC-OPS-001", "CC-OPS-002"],
    "Sales":               ["CC-SLS-001", "CC-SLS-002"],
    "Marketing":           ["CC-MKT-001"],
    "Legal & Compliance":  ["CC-LGL-001"],
    "Customer Success":    ["CC-CS-001"],
    "IT Infrastructure":   ["CC-IT-001"],
}

_SG_WORK_LOCATIONS = [
    "Marina Bay Financial Centre", "One-North Campus",
    "Mapletree Business City", "Suntec City Office", "Changi Business Park",
]
_ID_WORK_LOCATIONS = [
    "SCBD Jakarta Office", "Sudirman Tower", "Kuningan City Office",
    "BSD Technopark", "Bandung Innovation Hub",
]


# ════════════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ════════════════════════════════════════════════════════════════════

def _random_date(start_year: int, end_year: int) -> date:
    start = date(start_year, 1, 1)
    end   = date(end_year, 12, 31)
    delta = (end - start).days
    return start + timedelta(days=_RNG.randint(0, delta))


def _sg_national_id() -> str:
    """Generate realistic Singapore NRIC-style ID."""
    prefix = _RNG.choice(["S", "T", "F", "G"])
    digits = "".join(str(_RNG.randint(0, 9)) for _ in range(7))
    suffix = _RNG.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    return f"{prefix}{digits}{suffix}"


def _id_national_id() -> str:
    """Generate realistic Indonesian KTP-style ID (16 digits)."""
    return "".join(str(_RNG.randint(0, 9)) for _ in range(16))


def _bank_account_number() -> str:
    return "".join(str(_RNG.randint(0, 9)) for _ in range(10))


def _pick_job_title(department: str, employment_type: EmploymentType) -> str:
    titles = _JOB_TITLES_BY_DEPT.get(department, ["Associate", "Specialist", "Manager"])
    if employment_type == EmploymentType.INTERN:
        return f"{department} Intern"
    if employment_type == EmploymentType.CONTRACT:
        return f"Contract {titles[0]}"
    return _RNG.choice(titles)


# ════════════════════════════════════════════════════════════════════
# CORE GENERATOR
# ════════════════════════════════════════════════════════════════════

def generate_mock_employee(
    employee_index: int,
    country: str = "SGP",
    company_id: str = "SG-TECH-001",
    department: Optional[str] = None,
    employment_status: Optional[EmploymentStatus] = None,
    employment_type: Optional[EmploymentType] = None,
    manager_id: Optional[str] = None,
) -> EmployeeRecord:
    """
    Generate a single realistic EmployeeRecord.

    Parameters
    ----------
    employee_index   : Used to build a deterministic employee_id.
    country          : ISO 3166-1 alpha-3 (SGP | IDN).
    company_id       : Legal entity identifier.
    department       : Override department (random if None).
    employment_status: Override status (weighted random if None).
    employment_type  : Override type (weighted random if None).
    manager_id       : Manager's employee_id or None.
    """
    is_sg = (country == "SGP")

    # Names
    first_pool = _SG_FIRST_NAMES if is_sg else _ID_FIRST_NAMES
    last_pool  = _SG_LAST_NAMES  if is_sg else _ID_LAST_NAMES
    first_name = _RNG.choice(first_pool)
    last_name  = _RNG.choice(last_pool)
    full_name  = f"{first_name} {last_name}"

    # IDs
    country_prefix = "SG" if is_sg else "ID"
    employee_id    = f"EMP-{country_prefix}-{employee_index:05d}"
    national_id    = _sg_national_id() if is_sg else _id_national_id()

    # Employment
    dept = department or _RNG.choice(_DEPARTMENTS)

    status_weights = [
        (EmploymentStatus.ACTIVE,     70),
        (EmploymentStatus.INACTIVE,    5),
        (EmploymentStatus.TERMINATED, 15),
        (EmploymentStatus.ON_LEAVE,   10),
    ]
    if employment_status is None:
        population, weights = zip(*status_weights)
        employment_status = _RNG.choices(population, weights=weights, k=1)[0]

    type_weights = [
        (EmploymentType.FULL_TIME, 70),
        (EmploymentType.PART_TIME,  5),
        (EmploymentType.CONTRACT,  15),
        (EmploymentType.INTERN,    10),
    ]
    if employment_type is None:
        population, weights = zip(*type_weights)
        employment_type = _RNG.choices(population, weights=weights, k=1)[0]

    job_title   = _pick_job_title(dept, employment_type)
    cost_center = _RNG.choice(_COST_CENTERS.get(dept, ["CC-GEN-001"]))

    # Dates
    hire_date = _random_date(2015, 2024)
    termination_date = None
    if employment_status == EmploymentStatus.TERMINATED:
        td_start = hire_date + timedelta(days=180)
        td_end   = date.today()
        if td_start < td_end:
            termination_date = _random_date(td_start.year, td_end.year)

    dob = _random_date(1975, 2002)

    # Location & banking
    gender      = _RNG.choice(["M", "F"])
    nationality = "SGP" if is_sg else "IDN"
    work_loc    = _RNG.choice(_SG_WORK_LOCATIONS if is_sg else _ID_WORK_LOCATIONS)
    bank_list   = _SG_BANKS if is_sg else _ID_BANKS
    currency    = "SGD" if is_sg else "IDR"

    return EmployeeRecord(
        employee_id         = employee_id,
        full_name           = full_name,
        first_name          = first_name,
        last_name           = last_name,
        national_id         = national_id,
        date_of_birth       = dob,
        nationality         = nationality,
        gender              = gender,
        employment_status   = employment_status,
        employment_type     = employment_type,
        hire_date           = hire_date,
        termination_date    = termination_date,
        company_id          = company_id,
        department          = dept,
        job_title           = job_title,
        cost_center         = cost_center,
        manager_id          = manager_id,
        work_country        = country,
        work_location       = work_loc,
        bank_code           = _RNG.choice(bank_list),
        bank_account_number = _bank_account_number(),
        currency            = currency,
        source_system       = "mock_engine_v1",
    )


# ════════════════════════════════════════════════════════════════════
# DATASET GENERATORS
# ════════════════════════════════════════════════════════════════════

def generate_employee_dataset(
    count: int = 50,
    country: str = "SGP",
    company_id: str = "SG-TECH-001",
    index_offset: int = 1,
) -> list[EmployeeRecord]:
    """
    Generate a list of realistic EmployeeRecords.

    The first 10% of employees are generated as managers and their IDs
    are cycled through for the remaining employees' manager_id field.
    """
    records: list[EmployeeRecord] = []
    manager_count = max(1, count // 10)

    # Build managers first
    manager_ids: list[str] = []
    for i in range(manager_count):
        emp = generate_mock_employee(
            employee_index    = index_offset + i,
            country           = country,
            company_id        = company_id,
            employment_status = EmploymentStatus.ACTIVE,
            employment_type   = EmploymentType.FULL_TIME,
        )
        records.append(emp)
        manager_ids.append(emp.employee_id)

    # Build remaining employees
    for i in range(manager_count, count):
        mgr_id = _RNG.choice(manager_ids)
        emp = generate_mock_employee(
            employee_index = index_offset + i,
            country        = country,
            company_id     = company_id,
            manager_id     = mgr_id,
        )
        records.append(emp)

    return records


def generate_singapore_employees(count: int = 50) -> list[EmployeeRecord]:
    return generate_employee_dataset(
        count      = count,
        country    = "SGP",
        company_id = "SG-TECH-001",
    )


def generate_indonesia_employees(count: int = 50) -> list[EmployeeRecord]:
    return generate_employee_dataset(
        count        = count,
        country      = "IDN",
        company_id   = "ID-TECH-001",
        index_offset = 1001,
    )


# ════════════════════════════════════════════════════════════════════
# ANALYTICS HELPERS
# ════════════════════════════════════════════════════════════════════

def generate_department_distribution(
    employees: list[EmployeeRecord],
) -> dict[str, int]:
    """Return headcount per department."""
    dist: dict[str, int] = {}
    for emp in employees:
        dist[emp.department] = dist.get(emp.department, 0) + 1
    return dict(sorted(dist.items(), key=lambda x: x[1], reverse=True))


def generate_status_distribution(
    employees: list[EmployeeRecord],
) -> dict[str, int]:
    """Return headcount per employment status."""
    dist: dict[str, int] = {}
    for emp in employees:
        key = emp.employment_status.value
        dist[key] = dist.get(key, 0) + 1
    return dist


def generate_employment_type_distribution(
    employees: list[EmployeeRecord],
) -> dict[str, int]:
    """Return headcount per employment type."""
    dist: dict[str, int] = {}
    for emp in employees:
        key = emp.employment_type.value
        dist[key] = dist.get(key, 0) + 1
    return dist


# ════════════════════════════════════════════════════════════════════
# PREBUILT DATASETS  — import-ready constants
# ════════════════════════════════════════════════════════════════════

MOCK_SG_EMPLOYEES: list[EmployeeRecord] = generate_singapore_employees(60)
MOCK_ID_EMPLOYEES: list[EmployeeRecord] = generate_indonesia_employees(40)
MOCK_ALL_EMPLOYEES: list[EmployeeRecord] = MOCK_SG_EMPLOYEES + MOCK_ID_EMPLOYEES