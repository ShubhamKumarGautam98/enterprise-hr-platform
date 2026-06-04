"""
shared/contracts/payroll_contract.py
──────────────────────────────────────
Payroll data contract.

Defines the structural contract for what constitutes a valid
payroll record submission. Used by country adapters to confirm
that their output meets the platform's internal standard before
the data is accepted into any workflow.

No calculation logic. No business rules. Pure structural contract.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# ════════════════════════════════════════════════════════════════════
# PAYROLL CONTRACT FIELD DEFINITION
# ════════════════════════════════════════════════════════════════════

@dataclass
class PayrollFieldContract:
    """Defines a single field's structural requirements."""
    field_name:     str
    data_type:      str                 # str | int | decimal | date | bool
    required:       bool = True
    nullable:       bool = False
    description:    str = ""


# ════════════════════════════════════════════════════════════════════
# PAYROLL CONTRACT
# ════════════════════════════════════════════════════════════════════

@dataclass
class PayrollContract:
    """
    Structural contract for PayrollRecord submissions.

    Country adapters must produce output conforming to this contract.
    The contract defines required fields and their expected types.
    """
    contract_id:    str
    contract_name:  str
    version:        str = "1.0"
    country_code:   str = ""
    fields:         list[PayrollFieldContract] = field(default_factory=list)
    description:    str = ""

    def get_required_fields(self) -> list[str]:
        return [f.field_name for f in self.fields if f.required]

    def get_optional_fields(self) -> list[str]:
        return [f.field_name for f in self.fields if not f.required]

    def to_dict(self) -> dict:
        return {
            "contract_id":    self.contract_id,
            "contract_name":  self.contract_name,
            "version":        self.version,
            "country_code":   self.country_code,
            "required_fields": self.get_required_fields(),
            "optional_fields": self.get_optional_fields(),
            "description":    self.description,
        }


# ════════════════════════════════════════════════════════════════════
# STANDARD PAYROLL CONTRACT FIELDS  (shared across all countries)
# ════════════════════════════════════════════════════════════════════

_STANDARD_PAYROLL_FIELDS = [
    PayrollFieldContract("payroll_record_id",    "str",     required=True),
    PayrollFieldContract("employee_id",           "str",     required=True),
    PayrollFieldContract("external_employee_id",  "str",     required=False),
    PayrollFieldContract("payroll_cycle_id",      "str",     required=True),
    PayrollFieldContract("pay_period_start",      "date",    required=True),
    PayrollFieldContract("pay_period_end",        "date",    required=True),
    PayrollFieldContract("payment_date",          "date",    required=False),
    PayrollFieldContract("country_code",          "str",     required=True),
    PayrollFieldContract("company_code",          "str",     required=True),
    PayrollFieldContract("currency",              "str",     required=True),
    PayrollFieldContract("gross_pay",             "decimal", required=True),
    PayrollFieldContract("total_deductions",      "decimal", required=True),
    PayrollFieldContract("net_pay",               "decimal", required=True),
    PayrollFieldContract("employer_cost",         "decimal", required=False),
    PayrollFieldContract("record_status",         "str",     required=True),
    PayrollFieldContract("source_system",         "str",     required=False),
    PayrollFieldContract("ingested_at",           "datetime",required=False),
]

# ════════════════════════════════════════════════════════════════════
# BUILT-IN PAYROLL CONTRACTS
# ════════════════════════════════════════════════════════════════════

PAYROLL_CONTRACTS: dict[str, PayrollContract] = {

    "STANDARD_PAYROLL_RECORD": PayrollContract(
        contract_id="STANDARD_PAYROLL_RECORD",
        contract_name="Standard Internal Payroll Record",
        version="1.0",
        country_code="",    # Platform-wide, not country-specific
        fields=_STANDARD_PAYROLL_FIELDS,
        description=(
            "Baseline payroll record contract all country adapters must satisfy. "
            "Country-specific contracts extend this with statutory fields."
        ),
    ),

    "SG_PAYROLL_RECORD": PayrollContract(
        contract_id="SG_PAYROLL_RECORD",
        contract_name="Singapore Payroll Record",
        version="1.0",
        country_code="SG",
        fields=_STANDARD_PAYROLL_FIELDS + [
            PayrollFieldContract("cpf_employee",  "decimal", required=False,
                                 description="Employee CPF contribution"),
            PayrollFieldContract("cpf_employer",  "decimal", required=False,
                                 description="Employer CPF contribution"),
            PayrollFieldContract("sdl",           "decimal", required=False,
                                 description="Skills Development Levy"),
        ],
        description="Singapore payroll record with CPF and SDL fields.",
    ),

    "ID_PAYROLL_RECORD": PayrollContract(
        contract_id="ID_PAYROLL_RECORD",
        contract_name="Indonesia Payroll Record",
        version="1.0",
        country_code="ID",
        fields=_STANDARD_PAYROLL_FIELDS + [
            PayrollFieldContract("bpjs_tk_employee",  "decimal", required=False,
                                 description="BPJS Ketenagakerjaan (employee)"),
            PayrollFieldContract("bpjs_tk_employer",  "decimal", required=False,
                                 description="BPJS Ketenagakerjaan (employer)"),
            PayrollFieldContract("bpjs_kes_employee", "decimal", required=False,
                                 description="BPJS Kesehatan (employee)"),
            PayrollFieldContract("bpjs_kes_employer", "decimal", required=False,
                                 description="BPJS Kesehatan (employer)"),
            PayrollFieldContract("pph21",             "decimal", required=False,
                                 description="Income tax withheld (PPh 21)"),
        ],
        description="Indonesia payroll record with BPJS and PPh 21 fields.",
    ),
}


def get_payroll_contract(contract_id: str) -> PayrollContract | None:
    return PAYROLL_CONTRACTS.get(contract_id)