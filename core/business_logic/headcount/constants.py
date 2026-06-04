"""
Shared constants for the Payroll Headcount Intelligence Engine.
"""

# ── Required column sets ──────────────────────────────────────────────────────

PAYROLL_REQUIRED_COLUMNS: list[str] = ["employee_id", "employee_name"]

MPC_REQUIRED_COLUMNS: list[str] = ["employee_id", "operating_group"]

# ── Canonical column name aliases (lowercase → canonical) ─────────────────────
# Allows the validator to tolerate common variations in source files.

PAYROLL_COLUMN_ALIASES: dict[str, str] = {
    # employee id
    "employee id": "employee_id",
    "emp id": "employee_id",
    "emp_id": "employee_id",
    "emp no": "employee_id",
    "employee no": "employee_id",
    "employee number": "employee_id",
    "personnel no": "employee_id",
    "personnel number": "employee_id",
    "staff id": "employee_id",
    "staff_id": "employee_id",
    "employeeid": "employee_id",
    "id": "employee_id",
    # employee name
    "employee name": "employee_name",
    "emp name": "employee_name",
    "emp_name": "employee_name",
    "name": "employee_name",
    "full name": "employee_name",
    "full_name": "employee_name",
    "staff name": "employee_name",
    "staff_name": "employee_name",
    "employeename": "employee_name",
}

MPC_COLUMN_ALIASES: dict[str, str] = {
    # employee id
    "employee id": "employee_id",
    "emp id": "employee_id",
    "emp_id": "employee_id",
    "staff id": "employee_id",
    "staff_id": "employee_id",
    "employeeid": "employee_id",
    "id": "employee_id",
    # operating group
    "operating group": "operating_group",
    "operatinggroup": "operating_group",
    "org group": "operating_group",
    "org_group": "operating_group",
    "business group": "operating_group",
    "business_group": "operating_group",
    "division": "operating_group",
    "department": "operating_group",
    "dept": "operating_group",
    "cost centre": "operating_group",
    "cost_centre": "operating_group",
    "cost center": "operating_group",
    "cost_center": "operating_group",
    "group": "operating_group",
}

# ── Sentinel values ───────────────────────────────────────────────────────────

MISSING_ORG_LABEL: str = "Unassigned"

# ── Excel export sheet names ──────────────────────────────────────────────────

SHEET_SUMMARY: str = "Summary"
SHEET_EMPLOYEE_DETAIL: str = "Employee Detail"
SHEET_MISSING_MAPPING: str = "Missing Mapping"
SHEET_ANALYTICS: str = "Analytics"