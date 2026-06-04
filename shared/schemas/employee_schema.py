"""
shared/schemas/employee_schema.py
──────────────────────────────────
Structural schema definition for employee records.

Defines required fields, data types, and column definitions
for all employee-related uploads and internal models.

NO business validation. Only structural schema contracts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class FieldType(str, Enum):
    STRING   = "string"
    INTEGER  = "integer"
    FLOAT    = "float"
    DATE     = "date"       # ISO 8601: YYYY-MM-DD
    DATETIME = "datetime"   # ISO 8601 with time
    BOOLEAN  = "boolean"
    ENUM     = "enum"


@dataclass
class FieldDefinition:
    """Structural definition of a single schema field."""
    name:         str
    field_type:   FieldType
    required:     bool                  = True
    nullable:     bool                  = False
    max_length:   Optional[int]         = None
    enum_values:  Optional[list[str]]   = None
    description:  str                   = ""
    example:      Optional[Any]         = None

    def to_dict(self) -> dict:
        return {
            "name":        self.name,
            "type":        self.field_type.value,
            "required":    self.required,
            "nullable":    self.nullable,
            "max_length":  self.max_length,
            "enum_values": self.enum_values,
            "description": self.description,
            "example":     self.example,
        }


# ════════════════════════════════════════════════════════════════════
# EMPLOYEE SCHEMA — canonical internal field definitions
# ════════════════════════════════════════════════════════════════════

EMPLOYEE_SCHEMA: list[FieldDefinition] = [

    # ── Identity ──────────────────────────────────────────────────
    FieldDefinition(
        name="employee_id",
        field_type=FieldType.STRING,
        required=True,
        max_length=50,
        description="Unique internal employee identifier",
        example="EMP-00123",
    ),
    FieldDefinition(
        name="full_name",
        field_type=FieldType.STRING,
        required=True,
        max_length=200,
        description="Employee full legal name",
        example="Jane Tan Wei Ling",
    ),
    FieldDefinition(
        name="first_name",
        field_type=FieldType.STRING,
        required=True,
        max_length=100,
        description="Given name",
        example="Jane",
    ),
    FieldDefinition(
        name="last_name",
        field_type=FieldType.STRING,
        required=True,
        max_length=100,
        description="Family name",
        example="Tan",
    ),
    FieldDefinition(
        name="national_id",
        field_type=FieldType.STRING,
        required=True,
        max_length=30,
        description="Government-issued national ID number (format varies by country)",
        example="S9012345A",
    ),
    FieldDefinition(
        name="date_of_birth",
        field_type=FieldType.DATE,
        required=True,
        description="Date of birth (YYYY-MM-DD)",
        example="1990-06-15",
    ),
    FieldDefinition(
        name="gender",
        field_type=FieldType.ENUM,
        required=False,
        nullable=True,
        enum_values=["M", "F", "U"],
        description="Gender code: M / F / U (undisclosed)",
        example="F",
    ),
    FieldDefinition(
        name="nationality",
        field_type=FieldType.STRING,
        required=True,
        max_length=3,
        description="ISO 3166-1 alpha-3 country code of nationality",
        example="SGP",
    ),

    # ── Employment ────────────────────────────────────────────────
    FieldDefinition(
        name="employment_status",
        field_type=FieldType.ENUM,
        required=True,
        enum_values=["active", "inactive", "terminated", "on_leave"],
        description="Current employment status",
        example="active",
    ),
    FieldDefinition(
        name="employment_type",
        field_type=FieldType.ENUM,
        required=True,
        enum_values=["full_time", "part_time", "contract", "intern"],
        description="Employment arrangement type",
        example="full_time",
    ),
    FieldDefinition(
        name="hire_date",
        field_type=FieldType.DATE,
        required=True,
        description="Date employee commenced employment",
        example="2019-03-01",
    ),
    FieldDefinition(
        name="termination_date",
        field_type=FieldType.DATE,
        required=False,
        nullable=True,
        description="Date of termination (null if still employed)",
        example=None,
    ),

    # ── Organisational ────────────────────────────────────────────
    FieldDefinition(
        name="company_id",
        field_type=FieldType.STRING,
        required=True,
        max_length=50,
        description="Legal entity / company identifier",
        example="SG-TECH-001",
    ),
    FieldDefinition(
        name="department",
        field_type=FieldType.STRING,
        required=True,
        max_length=100,
        description="Department name",
        example="Engineering",
    ),
    FieldDefinition(
        name="job_title",
        field_type=FieldType.STRING,
        required=True,
        max_length=150,
        description="Job title",
        example="Senior Software Engineer",
    ),
    FieldDefinition(
        name="cost_center",
        field_type=FieldType.STRING,
        required=False,
        nullable=True,
        max_length=20,
        description="Cost center code for payroll allocation",
        example="CC-ENG-001",
    ),
    FieldDefinition(
        name="manager_id",
        field_type=FieldType.STRING,
        required=False,
        nullable=True,
        max_length=50,
        description="Employee ID of direct manager",
        example="EMP-00050",
    ),

    # ── Location ──────────────────────────────────────────────────
    FieldDefinition(
        name="work_country",
        field_type=FieldType.STRING,
        required=True,
        max_length=3,
        description="ISO 3166-1 alpha-3 work country code",
        example="SGP",
    ),
    FieldDefinition(
        name="work_location",
        field_type=FieldType.STRING,
        required=False,
        nullable=True,
        max_length=100,
        description="Office or site location name",
        example="Marina Bay Office",
    ),

    # ── Bank / Disbursement ───────────────────────────────────────
    FieldDefinition(
        name="bank_code",
        field_type=FieldType.STRING,
        required=False,
        nullable=True,
        max_length=20,
        description="Bank institution code",
        example="DBS",
    ),
    FieldDefinition(
        name="bank_account_number",
        field_type=FieldType.STRING,
        required=False,
        nullable=True,
        max_length=50,
        description="Bank account number for salary disbursement",
        example="0123456789",
    ),
    FieldDefinition(
        name="currency",
        field_type=FieldType.STRING,
        required=True,
        max_length=3,
        description="ISO 4217 salary currency code",
        example="SGD",
    ),
]


# ════════════════════════════════════════════════════════════════════
# SCHEMA QUERY API
# ════════════════════════════════════════════════════════════════════

def get_required_fields() -> list[FieldDefinition]:
    return [f for f in EMPLOYEE_SCHEMA if f.required]


def get_field_names() -> list[str]:
    return [f.name for f in EMPLOYEE_SCHEMA]


def get_required_field_names() -> list[str]:
    return [f.name for f in EMPLOYEE_SCHEMA if f.required]


def get_field(name: str) -> Optional[FieldDefinition]:
    return next((f for f in EMPLOYEE_SCHEMA if f.name == name), None)


def to_column_map() -> dict[str, dict]:
    """Return schema as a dict keyed by field name — useful for adapter mapping."""
    return {f.name: f.to_dict() for f in EMPLOYEE_SCHEMA}