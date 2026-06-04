"""
shared/schemas/leave_schema.py
────────────────────────────────
Structural schema definition for leave records.

Defines required fields, data types, and column definitions
for leave upload files and internal leave models.

NO business validation. NO entitlement calculation. Pure schema structure.
"""

from __future__ import annotations

from typing import Optional

from shared.schemas.employee_schema import FieldDefinition, FieldType


# ════════════════════════════════════════════════════════════════════
# LEAVE SCHEMA — canonical internal field definitions
# ════════════════════════════════════════════════════════════════════

LEAVE_SCHEMA: list[FieldDefinition] = [

    # ── Record identity ───────────────────────────────────────────
    FieldDefinition(
        name="leave_record_id",
        field_type=FieldType.STRING,
        required=True,
        max_length=80,
        description="Unique leave record identifier",
        example="LV-SG-2024-07-00045",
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
        description="Legal entity identifier",
        example="SG-TECH-001",
    ),
    FieldDefinition(
        name="country",
        field_type=FieldType.STRING,
        required=True,
        max_length=3,
        description="ISO 3166-1 alpha-3 country code",
        example="SGP",
    ),

    # ── Leave classification ──────────────────────────────────────
    FieldDefinition(
        name="leave_type",
        field_type=FieldType.ENUM,
        required=True,
        enum_values=[
            "annual",
            "medical",
            "childcare",
            "maternity",
            "paternity",
            "compassionate",
            "unpaid",
            "hospitalisation",
            "other",
        ],
        description="Type of leave taken",
        example="annual",
    ),
    FieldDefinition(
        name="leave_status",
        field_type=FieldType.ENUM,
        required=True,
        enum_values=["pending", "approved", "rejected", "cancelled"],
        description="Approval status of this leave application",
        example="approved",
    ),

    # ── Dates ─────────────────────────────────────────────────────
    FieldDefinition(
        name="start_date",
        field_type=FieldType.DATE,
        required=True,
        description="First day of leave (YYYY-MM-DD)",
        example="2024-07-10",
    ),
    FieldDefinition(
        name="end_date",
        field_type=FieldType.DATE,
        required=True,
        description="Last day of leave inclusive (YYYY-MM-DD)",
        example="2024-07-12",
    ),
    FieldDefinition(
        name="days_taken",
        field_type=FieldType.FLOAT,
        required=True,
        description="Number of leave days consumed (can be 0.5 for half-day)",
        example=3.0,
    ),

    # ── Balance snapshot (as-at time of upload; no calculation here) ─
    FieldDefinition(
        name="balance_before",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="Leave balance before this application",
        example=12.0,
    ),
    FieldDefinition(
        name="balance_after",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="Leave balance after this application",
        example=9.0,
    ),

    # ── Payroll linkage ───────────────────────────────────────────
    FieldDefinition(
        name="payroll_cycle",
        field_type=FieldType.STRING,
        required=False,
        nullable=True,
        max_length=7,
        description="Payroll cycle this leave falls within (YYYY-MM)",
        example="2024-07",
    ),
    FieldDefinition(
        name="is_unpaid",
        field_type=FieldType.BOOLEAN,
        required=True,
        description="Whether this leave results in a salary deduction",
        example=False,
    ),

    # ── Approval ──────────────────────────────────────────────────
    FieldDefinition(
        name="applied_by",
        field_type=FieldType.STRING,
        required=True,
        max_length=50,
        description="Employee ID or username who submitted the leave",
        example="EMP-00123",
    ),
    FieldDefinition(
        name="approved_by",
        field_type=FieldType.STRING,
        required=False,
        nullable=True,
        max_length=50,
        description="Employee ID or username who approved the leave",
        example="EMP-00050",
    ),
    FieldDefinition(
        name="applied_at",
        field_type=FieldType.DATETIME,
        required=True,
        description="Timestamp when the leave was submitted",
        example="2024-07-01T09:15:00Z",
    ),
    FieldDefinition(
        name="approved_at",
        field_type=FieldType.DATETIME,
        required=False,
        nullable=True,
        description="Timestamp when leave was approved",
        example="2024-07-02T10:00:00Z",
    ),

    # ── Remarks ───────────────────────────────────────────────────
    FieldDefinition(
        name="remarks",
        field_type=FieldType.STRING,
        required=False,
        nullable=True,
        max_length=500,
        description="Free-text remarks attached to the leave record",
        example="Family vacation",
    ),
]


# ════════════════════════════════════════════════════════════════════
# SCHEMA QUERY API
# ════════════════════════════════════════════════════════════════════

def get_required_fields() -> list[FieldDefinition]:
    return [f for f in LEAVE_SCHEMA if f.required]


def get_field_names() -> list[str]:
    return [f.name for f in LEAVE_SCHEMA]


def get_required_field_names() -> list[str]:
    return [f.name for f in LEAVE_SCHEMA if f.required]


def get_field(name: str) -> Optional[FieldDefinition]:
    return next((f for f in LEAVE_SCHEMA if f.name == name), None)


def to_column_map() -> dict[str, dict]:
    return {f.name: f.to_dict() for f in LEAVE_SCHEMA}