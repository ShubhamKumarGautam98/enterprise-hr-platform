"""
core/business_logic/e_banking/constants.py
───────────────────────────────────────────
All E-Banking business constants.
Sourced from legacy config.py — no business logic lives here.
"""

# ─── Payroll Header Aliases ───────────────────────────────────────────────────

HEADER_ALIASES: dict[str, list[str]] = {
    "nett":        ["NETT WAGES", "NETT WAGE"],
    "termination": ["TERMINATION DATE", "TERMINATION"],
    "name":        ["EMP NAME", "EMPLOYEE NAME", "NAME"],
    "company":     ["COMPANYDESC", "COMPANY DESC"],
}

# ─── Net Wages Salary Components ─────────────────────────────────────────────
# Ordered list drives the SUM formula in the Working Sheet.

NET_WAGES_COMPONENTS: list[str] = [
    "BASIC SALARY",
    "ANNUAL LEAVE PAY *",
    "ANNUAL WAGE SUPPLEMENT",
    "BACK PAY OF BASIC",
    "COMMISSION",
    "HOUSING ALLOWANCE",
    "INCENTIVE PAYMENT",
    "IT STANDBY ALLOWANCE",
    "MONTHLY ALLOWANCE",
    "PROFIT SHARING",
    "SPECIAL ALLOWANCE",
    "TRANSPORT ALLOWANCE",
    "NATIONAL SERVICE PAY DEDUCTION",
    "CHINESE DEV'T ASST. FUND",
    "MOSQUE MENDAKI BLDG FUND",
    "SINDA FUND",
    "EMPLOYEE CPF",
]

# ─── Export / Workbook Constants ──────────────────────────────────────────────

EXPORT_FILENAME_TEMPLATE: str = "E Banking_SGP_{period}.xlsx"
EXPORT_MIME: str = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

WORKING_SHEET_ADDED_COL_HEADERS: list[str] = ["Net Wages", "Check", "Currency", "Mode"]
WORKING_SHEET_ADDED_COL_WIDTHS:  list[int]  = [13, 13, 13, 13]

SUMMARY_HEADERS: list[str] = [
    "COMPANYDESC",
    "Currency",
    "Net Amount Payable",
    "No Of Transactions",
]

SUMMARY_COL_WIDTHS: dict[str, float] = {
    "A": 52.77734375,
    "B": 9.6640625,
    "C": 15.6640625,
    "D": 15.0,
}

# ─── Currency Rules ───────────────────────────────────────────────────────────
# Employee name fragments that trigger a non-default currency assignment.
# Extend this list to support future employee-level currency overrides
# without modifying the CurrencyClassifier.

CURRENCY_OVERRIDE_RULES: list[dict] = [
    {
        "first_name_fragment": "RAJESH",
        "surname_fragments": ["RANAWAT", "RANAVAT"],
        "currency": "USD",
    },
]

DEFAULT_CURRENCY: str = "SGD"

# ─── Reconciliation Threshold ─────────────────────────────────────────────────

RECONCILIATION_ROUNDING_PLACES: int = 2

# ─── Payment Mode ─────────────────────────────────────────────────────────────

DEFAULT_PAYMENT_MODE: str = "Bank"
