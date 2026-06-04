"""
core/business/payroll_reconciliation/constants.py
──────────────────────────────────────────────────
All configuration-driven constants for the Payroll Reconciliation module.

Country-specific localisation rules live here so all business engines
remain country-agnostic. To add a new country, extend COUNTRY_CONFIG only.
"""

from __future__ import annotations

# ════════════════════════════════════════════════════════════════════
# FILE PARSING
# ════════════════════════════════════════════════════════════════════

HEADER_ROW: int = 5          # 0-indexed row containing column headers in the payroll export
SUPPORTED_EXTENSIONS: tuple[str, ...] = (".xlsx", ".xls", ".csv")

# ════════════════════════════════════════════════════════════════════
# PAY COMPONENT REGISTRY
# Sourced verbatim from the approved standalone engine.
# DO NOT modify without change-control sign-off.
# ════════════════════════════════════════════════════════════════════

EARNINGS: list[str] = [
    "BASIC SALARY",
    "ANNUAL LEAVE PAY *",
    "BACK PAY OF BASIC",
    "HOUSING ALLOWANCE",
    "INCENTIVE PAYMENT",
    "IT STANDBY ALLOWANCE",
    "MONTHLY ALLOWANCE",
    "PROFIT SHARING",
    "SIGNED ON BONUS",
    "SPECIAL ALLOWANCE",
    "TRANSPORT ALLOWANCE",
    "33(UNPAID LEAVE)",
    "ANNUAL WAGE SUPPLEMENT",
    "COMMISSION",
    "NATIONAL SERVICE PAY DEDUCTION",
]

DEDUCTIONS: list[str] = [
    "EMPLOYEE CPF",
    "CHINESE DEV'T ASST. FUND",
    "MOSQUE MENDAKI BLDG FUND",
    "SINDA FUND",
]

NUMERIC_COLUMNS: list[str] = list(
    dict.fromkeys(
        EARNINGS
        + DEDUCTIONS
        + [
            "FULL BASIC",
            "GROSS WAGES",
            "NETT WAGES",
            "BANK AMOUNT",
            "CHEQ AMOUNT",
            "EMPLOYER CPF",
            "SDF",
            "FWL",
            "WORKING DAY",
            "CPFEMPEE PERCENT",
            "CPFEMPER PERCENT",
            "EARNED CPF ORDINARY WAGES",
            "EARNED CPF ADDITIONAL WAGES",
            "OWCPFEMPEE",
            "OWCPFEMPER",
            "AWCPFEMPEE",
            "AWCPFEMPER",
            "TOTAL CPF",
        ]
    )
)

# ════════════════════════════════════════════════════════════════════
# COUNTRY CONFIGURATION
# ════════════════════════════════════════════════════════════════════

COUNTRY_CONFIG: dict[str, dict] = {
    "SG": {
        # CPF statutory parameters (Singapore, effective 1 Jan 2026)
        "cpf_ow_ceiling": 8_000.0,
        "cpf_max_ee_rate": 20.0,          # % — aged 55 and below
        "cpf_max_er_rate": 17.0,          # % — aged 55 and below
        "cpf_enabled": True,
        # Funds that are country-specific statutory deductions
        "statutory_deduction_labels": [
            "CHINESE DEV'T ASST. FUND",
            "MOSQUE MENDAKI BLDG FUND",
            "SINDA FUND",
        ],
        # Label used in exception messages
        "country_label": "Singapore",
        "currency": "SGD",
        "working_days_calendar": "SG",    # numpy busday calendar alias
        "pay_rate_warning_threshold_pct": 0.0,  # flag ALL basic-rate changes
    },
    "ID": {
        # Indonesia — no CPF equivalent; THR / BPJS governs separately
        "cpf_ow_ceiling": None,
        "cpf_max_ee_rate": None,
        "cpf_max_er_rate": None,
        "cpf_enabled": False,
        "statutory_deduction_labels": [],
        "country_label": "Indonesia",
        "currency": "IDR",
        "working_days_calendar": "ID",
        "pay_rate_warning_threshold_pct": 0.0,
    },
}

DEFAULT_COUNTRY: str = "SG"

# ════════════════════════════════════════════════════════════════════
# EXCEPTION SEVERITY ORDER
# ════════════════════════════════════════════════════════════════════

SEVERITY_ORDER: dict[str, int] = {
    "CRITICAL": 0,
    "ERROR":    1,
    "WARNING":  2,
    "INFO":     3,
}

# ════════════════════════════════════════════════════════════════════
# EXPORT WORKSHEET NAMES (in order)
# ════════════════════════════════════════════════════════════════════

EXPORT_SHEETS: list[str] = [
    "Executive Summary",
    "Headcount Reconciliation",
    "Payroll Movement Bridge",
    "Employee Reconciliation",
    "Gross Pay Validation",
    "Net Pay Validation",
    "Treasury Reconciliation",
    "CPF Compliance Audit",
    "Salary Movement Analysis",
    "Exception Register",
    "Control Totals",
]

# ════════════════════════════════════════════════════════════════════
# MODULE METADATA
# ════════════════════════════════════════════════════════════════════

MODULE_ID: str    = "payroll_reconciliation"
MODULE_LABEL: str = "Payroll Report Reconciliation"
ROUTE_KEY: str    = "payroll_report_reconciliation"
WORKFLOW_ID: str  = "payroll_report_reconciliation"
