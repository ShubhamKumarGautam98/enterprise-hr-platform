"""
shared/contracts/upload_contract.py
─────────────────────────────────────
Upload metadata contract.

Defines the reusable contract structure for all file uploads.
Every upload workflow step validates incoming files against an
UploadContract before creating an UploadRecord.

This is the structural layer only — no business validation rules.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


# ════════════════════════════════════════════════════════════════════
# UPLOAD CONTRACT DEFINITION
# ════════════════════════════════════════════════════════════════════

@dataclass
class UploadContract:
    """
    Defines what a valid upload must look like for a given context.

    One UploadContract is defined per upload type (e.g., SG_PAYROLL_INPUT,
    ID_EMPLOYEE_MASTER). Contracts are instantiated from the schema registry
    and used during the Upload step of any workflow.
    """

    # ── Contract Identity ────────────────────────────────────────
    contract_id:        str                     # Unique contract key
    contract_name:      str                     # Human-readable label
    contract_version:   str = "1.0"

    # ── Allowed File Formats ─────────────────────────────────────
    allowed_file_types: list[str] = field(default_factory=lambda: ["csv", "xlsx"])
    max_file_size_mb:   float = 50.0

    # ── Required Context ─────────────────────────────────────────
    country_code:       str = ""                # If country-specific, set here
    workflow_id:        Optional[str] = None    # If tied to a specific workflow
    payroll_cycle_required: bool = False        # Must upload context include cycle?

    # ── Column Contract ──────────────────────────────────────────
    required_columns:   list[str] = field(default_factory=list)
    optional_columns:   list[str] = field(default_factory=list)
    column_types:       dict[str, str] = field(default_factory=dict)    # col -> dtype

    # ── Row Constraints ──────────────────────────────────────────
    min_rows:           int = 1
    max_rows:           Optional[int] = None    # None = unlimited

    # ── Metadata ─────────────────────────────────────────────────
    description:        str = ""
    metadata:           dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "contract_id":           self.contract_id,
            "contract_name":         self.contract_name,
            "contract_version":      self.contract_version,
            "allowed_file_types":    self.allowed_file_types,
            "max_file_size_mb":      self.max_file_size_mb,
            "country_code":          self.country_code,
            "workflow_id":           self.workflow_id,
            "payroll_cycle_required": self.payroll_cycle_required,
            "required_columns":      self.required_columns,
            "optional_columns":      self.optional_columns,
            "column_types":          self.column_types,
            "min_rows":              self.min_rows,
            "max_rows":              self.max_rows,
            "description":           self.description,
            "metadata":              self.metadata,
        }


# ════════════════════════════════════════════════════════════════════
# UPLOAD CONTRACT RESULT  — outcome of contract evaluation
# ════════════════════════════════════════════════════════════════════

@dataclass
class UploadContractResult:
    """
    Result produced after evaluating a file against an UploadContract.

    Returned by the structural validation layer (schema validation),
    NOT by business rule validation.
    """
    contract_id:        str
    passed:             bool
    errors:             list[str] = field(default_factory=list)
    warnings:           list[str] = field(default_factory=list)
    row_count:          int = 0
    column_count:       int = 0
    missing_columns:    list[str] = field(default_factory=list)
    unknown_columns:    list[str] = field(default_factory=list)
    evaluated_at:       Optional[datetime] = None

    def to_dict(self) -> dict:
        return {
            "contract_id":     self.contract_id,
            "passed":          self.passed,
            "errors":          self.errors,
            "warnings":        self.warnings,
            "row_count":       self.row_count,
            "column_count":    self.column_count,
            "missing_columns": self.missing_columns,
            "unknown_columns": self.unknown_columns,
            "evaluated_at":    self.evaluated_at.isoformat() if self.evaluated_at else None,
        }


# ════════════════════════════════════════════════════════════════════
# UPLOAD CONTEXT  — runtime upload metadata
# ════════════════════════════════════════════════════════════════════

@dataclass
class UploadContext:
    """
    Runtime metadata attached to a file when uploaded.

    Provided by the user / workflow at upload time.
    Used to populate UploadRecord and select the correct UploadContract.
    """
    filename:           str
    upload_time:        datetime
    upload_status:      str = "pending"
    workflow_id:        Optional[str] = None
    workflow_step_id:   Optional[str] = None
    country:            str = ""
    payroll_cycle:      Optional[str] = None
    company_code:       Optional[str] = None
    uploaded_by:        Optional[str] = None
    metadata:           dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "filename":         self.filename,
            "upload_time":      self.upload_time.isoformat(),
            "upload_status":    self.upload_status,
            "workflow_id":      self.workflow_id,
            "workflow_step_id": self.workflow_step_id,
            "country":          self.country,
            "payroll_cycle":    self.payroll_cycle,
            "company_code":     self.company_code,
            "uploaded_by":      self.uploaded_by,
            "metadata":         self.metadata,
        }


# ════════════════════════════════════════════════════════════════════
# BUILT-IN CONTRACTS REGISTRY
# ════════════════════════════════════════════════════════════════════

UPLOAD_CONTRACTS: dict[str, UploadContract] = {

    "SG_PAYROLL_INPUT": UploadContract(
        contract_id="SG_PAYROLL_INPUT",
        contract_name="Singapore Payroll Input File",
        country_code="SG",
        workflow_id="payroll_input_creation",
        payroll_cycle_required=True,
        required_columns=[
            "employee_id", "full_name", "basic_salary",
            "pay_period_start", "pay_period_end",
        ],
        optional_columns=[
            "overtime", "bonus", "allowance", "commission",
            "cpf_employee", "cpf_employer", "sdl",
        ],
        column_types={
            "employee_id":      "str",
            "basic_salary":     "decimal",
            "pay_period_start": "date",
            "pay_period_end":   "date",
        },
        description="Monthly payroll input file for Singapore entities.",
    ),

    "SG_EMPLOYEE_MASTER": UploadContract(
        contract_id="SG_EMPLOYEE_MASTER",
        contract_name="Singapore Employee Master File",
        country_code="SG",
        required_columns=[
            "employee_id", "full_name", "nric", "hire_date",
            "department_code", "position_title",
        ],
        optional_columns=[
            "email", "bank_code", "bank_account",
            "employment_type", "date_of_birth",
        ],
        column_types={
            "employee_id": "str",
            "hire_date":   "date",
        },
        description="Employee master data file for Singapore entities.",
    ),

    "ID_PAYROLL_INPUT": UploadContract(
        contract_id="ID_PAYROLL_INPUT",
        contract_name="Indonesia Payroll Input File",
        country_code="ID",
        workflow_id="payroll_input_creation",
        payroll_cycle_required=True,
        required_columns=[
            "nik", "nama_karyawan", "gaji_pokok",
            "periode_awal", "periode_akhir",
        ],
        optional_columns=[
            "tunjangan_transport", "tunjangan_makan", "lembur",
            "bpjs_ketenagakerjaan_karyawan", "bpjs_kesehatan_karyawan",
            "bpjs_ketenagakerjaan_perusahaan", "bpjs_kesehatan_perusahaan",
            "pph21",
        ],
        column_types={
            "nik":          "str",
            "gaji_pokok":   "decimal",
            "periode_awal": "date",
            "periode_akhir": "date",
        },
        description="Monthly payroll input file for Indonesia entities.",
    ),

    "ID_EMPLOYEE_MASTER": UploadContract(
        contract_id="ID_EMPLOYEE_MASTER",
        contract_name="Indonesia Employee Master File",
        country_code="ID",
        required_columns=[
            "nik", "nama_karyawan", "tanggal_masuk",
            "departemen", "jabatan",
        ],
        optional_columns=[
            "email", "no_rekening", "nama_bank",
            "npwp", "bpjs_ketenagakerjaan_no", "bpjs_kesehatan_no",
        ],
        column_types={
            "nik":           "str",
            "tanggal_masuk": "date",
        },
        description="Employee master data file for Indonesia entities.",
    ),
}


def get_upload_contract(contract_id: str) -> UploadContract | None:
    return UPLOAD_CONTRACTS.get(contract_id)


def list_contracts_for_country(country_code: str) -> list[UploadContract]:
    return [c for c in UPLOAD_CONTRACTS.values() if c.country_code == country_code]