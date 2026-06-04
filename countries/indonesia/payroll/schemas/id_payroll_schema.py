"""
countries/indonesia/payroll/schemas/id_payroll_schema.py
──────────────────────────────────────────────────────────
Indonesia-specific upload schema extensions.

Extends the base payroll schema with Indonesia-specific
structural requirements (BPJS fields, NIK format, PPh21, etc.).

NO business validation. NO BPJS calculation logic. Pure structural schema.
"""

from __future__ import annotations

from shared.schemas.employee_schema import FieldDefinition, FieldType


# ════════════════════════════════════════════════════════════════════
# ID-SPECIFIC EMPLOYEE SCHEMA ADDITIONS
# ════════════════════════════════════════════════════════════════════

ID_EMPLOYEE_EXTRA_FIELDS: list[FieldDefinition] = [
    FieldDefinition(
        name="npwp",
        field_type=FieldType.STRING,
        required=False,
        nullable=True,
        max_length=20,
        description="Indonesian Tax ID number (Nomor Pokok Wajib Pajak)",
        example="12.345.678.9-012.000",
    ),
    FieldDefinition(
        name="bpjs_ketenagakerjaan_no",
        field_type=FieldType.STRING,
        required=False,
        nullable=True,
        max_length=20,
        description="BPJS Ketenagakerjaan (employment insurance) member number",
        example="10012345678",
    ),
    FieldDefinition(
        name="bpjs_kesehatan_no",
        field_type=FieldType.STRING,
        required=False,
        nullable=True,
        max_length=20,
        description="BPJS Kesehatan (health insurance) member number",
        example="0001234567890",
    ),
    FieldDefinition(
        name="marital_status",
        field_type=FieldType.ENUM,
        required=False,
        nullable=True,
        enum_values=["TK/0", "K/0", "K/1", "K/2", "K/3"],
        description="Tax marital/dependant status for PPh21 (structural field only)",
        example="TK/0",
    ),
]


# ════════════════════════════════════════════════════════════════════
# ID-SPECIFIC PAYROLL SCHEMA ADDITIONS
# ════════════════════════════════════════════════════════════════════

ID_PAYROLL_EXTRA_FIELDS: list[FieldDefinition] = [
    FieldDefinition(
        name="bpjs_jkk",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="BPJS Jaminan Kecelakaan Kerja (work accident insurance) amount",
        example=120_000.0,
    ),
    FieldDefinition(
        name="bpjs_jkm",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="BPJS Jaminan Kematian (death insurance) amount",
        example=60_000.0,
    ),
    FieldDefinition(
        name="bpjs_jht_employee",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="BPJS JHT employee contribution (old age savings)",
        example=300_000.0,
    ),
    FieldDefinition(
        name="bpjs_jht_employer",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="BPJS JHT employer contribution",
        example=540_000.0,
    ),
    FieldDefinition(
        name="pph21",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="PPh 21 income tax withheld (structural field only)",
        example=450_000.0,
    ),
    FieldDefinition(
        name="thr",
        field_type=FieldType.FLOAT,
        required=False,
        nullable=True,
        description="Tunjangan Hari Raya (religious holiday allowance) amount",
        example=0.0,
    ),
]


# ════════════════════════════════════════════════════════════════════
# ID UPLOAD SCHEMA DEFINITION
# ════════════════════════════════════════════════════════════════════

ID_UPLOAD_SCHEMA: dict = {
    "country":           "IDN",
    "currency":          "IDR",
    "schema_version":    "1.0",
    "required_sheets":   ["Penggajian", "Karyawan"],
    "optional_sheets":   ["Cuti", "Tunjangan", "Potongan"],
    "date_format":       "DD-MM-YYYY",
    "decimal_separator": ",",
    "thousand_separator": ".",
    "supported_providers": ["Gadjian", "Talenta", "Sleekr HR", "PayrollBozz"],
    "extra_employee_fields": [f.to_dict() for f in ID_EMPLOYEE_EXTRA_FIELDS],
    "extra_payroll_fields":  [f.to_dict() for f in ID_PAYROLL_EXTRA_FIELDS],
}