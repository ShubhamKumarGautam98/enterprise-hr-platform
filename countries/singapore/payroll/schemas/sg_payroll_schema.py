"""
countries/singapore/payroll/schemas/sg_payroll_schema.py
──────────────────────────────────────────────────────────
Singapore-specific upload schema extensions.

Extends the base payroll schema with Singapore-specific
structural requirements (CPF fields, NRIC format, etc.).

NO business validation. NO CPF calculation logic. Pure structural schema.
"""

from __future__ import annotations

from shared.schemas.employee_schema import FieldDefinition, FieldType


# ════════════════════════════════════════════════════════════════════
# SG-SPECIFIC EMPLOYEE SCHEMA ADDITIONS
# ════════════════════════════════════════════════════════════════════

SG_EMPLOYEE_EXTRA_FIELDS: list[FieldDefinition] = [
    FieldDefinition(
        name="nric_type",
        field_type=FieldType.ENUM,
        required=True,
        enum_values=["NRIC", "FIN", "Passport"],
        description="Type of Singapore national identifier document",
        example="NRIC",
    ),
    FieldDefinition(
        name="pass_type",
        field_type=FieldType.ENUM,
        required=False,
        nullable=True,
        enum_values=["EP", "SP", "WP", "DP", "LTVP", "PR", "Citizen"],
        description="Singapore residency / work pass type",
        example="EP",
    ),
    FieldDefinition(
        name="pass_expiry_date",
        field_type=FieldType.DATE,
        required=False,
        nullable=True,
        description="Expiry date of work pass (YYYY-MM-DD)",
        example="2026-03-31",
    ),
]


# ════════════════════════════════════════════════════════════════════
# SG-SPECIFIC PAYROLL SCHEMA ADDITIONS
# ════════════════════════════════════════════════════════════════════

SG_PAYROLL_EXTRA_FIELDS: list[FieldDefinition] = [
    FieldDefinition(
        name="ordinary_wages",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="Ordinary wages subject to CPF (structural field only)",
        example=6000.00,
    ),
    FieldDefinition(
        name="additional_wages",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="Additional wages (e.g. bonus) subject to CPF",
        example=0.00,
    ),
    FieldDefinition(
        name="sdl",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="Skills Development Levy amount (structural field only)",
        example=11.25,
    ),
    FieldDefinition(
        name="sdf",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="Skills Development Fund contribution",
        example=2.00,
    ),
]


# ════════════════════════════════════════════════════════════════════
# SG UPLOAD SCHEMA DEFINITION
# ════════════════════════════════════════════════════════════════════

SG_UPLOAD_SCHEMA: dict = {
    "country":          "SGP",
    "currency":         "SGD",
    "schema_version":   "1.0",
    "required_sheets":  ["Payroll", "Employees"],
    "optional_sheets":  ["Leave", "Allowances", "Deductions"],
    "date_format":      "DD/MM/YYYY",
    "decimal_separator": ".",
    "thousand_separator": ",",
    "supported_providers": ["Talenox", "Payboy", "HReasily", "SimplePay SG"],
    "extra_employee_fields": [f.to_dict() for f in SG_EMPLOYEE_EXTRA_FIELDS],
    "extra_payroll_fields":  [f.to_dict() for f in SG_PAYROLL_EXTRA_FIELDS],
}