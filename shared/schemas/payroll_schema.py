"""
shared/schemas/payroll_schema.py
─────────────────────────────────
Structural schema definition for payroll records.

Defines required fields, data types, and column definitions
for payroll upload files and internal payroll models.

NO business validation. NO calculation rules. Pure schema structure.
"""

from __future__ import annotations

from typing import Optional

from shared.schemas.employee_schema import FieldDefinition, FieldType


# ════════════════════════════════════════════════════════════════════
# PAYROLL SCHEMA — canonical internal field definitions
# ════════════════════════════════════════════════════════════════════

PAYROLL_SCHEMA: list[FieldDefinition] = [

    # ── Record identity ───────────────────────────────────────────
    FieldDefinition(
        name="payroll_record_id",
        field_type=FieldType.STRING,
        required=True,
        max_length=80,
        description="Unique payroll record identifier",
        example="PR-SG-2024-07-00123",
    ),
    FieldDefinition(
        name="employee_id",
        field_type=FieldType.STRING,
        required=True,
        max_length=50,
        description="Reference to internal employee identifier",
        example="EMP-00123",
    ),
    FieldDefinition(
        name="company_id",
        field_type=FieldType.STRING,
        required=True,
        max_length=50,
        description="Legal entity / company identifier",
        example="SG-TECH-001",
    ),
    FieldDefinition(
        name="payroll_cycle",
        field_type=FieldType.STRING,
        required=True,
        max_length=7,
        description="Payroll cycle in YYYY-MM format",
        example="2024-07",
    ),
    FieldDefinition(
        name="country",
        field_type=FieldType.STRING,
        required=True,
        max_length=3,
        description="ISO 3166-1 alpha-3 country code",
        example="SGP",
    ),
    FieldDefinition(
        name="currency",
        field_type=FieldType.STRING,
        required=True,
        max_length=3,
        description="ISO 4217 currency code",
        example="SGD",
    ),
    FieldDefinition(
        name="payroll_provider",
        field_type=FieldType.STRING,
        required=True,
        max_length=100,
        description="Payroll provider or system name",
        example="Talenox",
    ),

    # ── Earnings ──────────────────────────────────────────────────
    FieldDefinition(
        name="basic_salary",
        field_type=FieldType.FLOAT,
        required=True,
        description="Base monthly salary amount",
        example=5000.00,
    ),
    FieldDefinition(
        name="gross_salary",
        field_type=FieldType.FLOAT,
        required=True,
        description="Total gross earnings before deductions",
        example=6200.00,
    ),
    FieldDefinition(
        name="allowances_total",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="Sum of all allowances",
        example=800.00,
    ),
    FieldDefinition(
        name="overtime_pay",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="Overtime earnings for the period",
        example=400.00,
    ),
    FieldDefinition(
        name="bonus",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="Bonus payment for the period",
        example=0.00,
    ),
    FieldDefinition(
        name="commission",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="Commission earnings",
        example=0.00,
    ),

    # ── Deductions ────────────────────────────────────────────────
    FieldDefinition(
        name="deductions_total",
        field_type=FieldType.FLOAT,
        required=True,
        description="Sum of all deductions",
        example=1100.00,
    ),
    FieldDefinition(
        name="employee_cpf",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="Employee CPF / pension contribution amount",
        example=900.00,
    ),
    FieldDefinition(
        name="employer_cpf",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="Employer CPF / pension contribution amount",
        example=850.00,
    ),
    FieldDefinition(
        name="income_tax",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="Income tax withheld",
        example=200.00,
    ),

    # ── Net pay ───────────────────────────────────────────────────
    FieldDefinition(
        name="net_salary",
        field_type=FieldType.FLOAT,
        required=True,
        description="Net take-home pay after all deductions",
        example=5100.00,
    ),

    # ── Leave adjustments ─────────────────────────────────────────
    FieldDefinition(
        name="unpaid_leave_days",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="Number of unpaid leave days in the cycle",
        example=0.0,
    ),
    FieldDefinition(
        name="unpaid_leave_amount",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="Salary deduction for unpaid leave",
        example=0.00,
    ),

    # ── Payment ───────────────────────────────────────────────────
    FieldDefinition(
        name="payment_date",
        field_type=FieldType.DATE,
        required=True,
        description="Date salary is disbursed (YYYY-MM-DD)",
        example="2024-07-25",
    ),
    FieldDefinition(
        name="payment_method",
        field_type=FieldType.ENUM,
        required=True,
        enum_values=["bank_transfer", "cheque", "cash"],
        description="Payment disbursement method",
        example="bank_transfer",
    ),

    # ── Metadata ──────────────────────────────────────────────────
    FieldDefinition(
        name="payroll_status",
        field_type=FieldType.ENUM,
        required=True,
        enum_values=["draft", "approved", "processed", "paid", "cancelled"],
        description="Status of this payroll record",
        example="approved",
    ),
    FieldDefinition(
        name="processed_at",
        field_type=FieldType.DATETIME,
        required=False,
        nullable=True,
        description="Timestamp when payroll was processed",
        example="2024-07-24T10:30:00Z",
    ),
]


# ════════════════════════════════════════════════════════════════════
# SCHEMA QUERY API
# ════════════════════════════════════════════════════════════════════

def get_required_fields() -> list[FieldDefinition]:
    return [f for f in PAYROLL_SCHEMA if f.required]


def get_field_names() -> list[str]:
    return [f.name for f in PAYROLL_SCHEMA]


def get_required_field_names() -> list[str]:
    return [f.name for f in PAYROLL_SCHEMA if f.required]


def get_field(name: str) -> Optional[FieldDefinition]:
    return next((f for f in PAYROLL_SCHEMA if f.name == name), None)


def to_column_map() -> dict[str, dict]:
    return {f.name: f.to_dict() for f in PAYROLL_SCHEMA}