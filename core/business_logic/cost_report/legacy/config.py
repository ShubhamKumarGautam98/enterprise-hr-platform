"""
Cost Report Module – Config
Centralized constants, labels, icons, and UI tokens.
"""

# ── Module identity ────────────────────────────────────────────────────────────
MODULE_TITLE    = "Cost Report Engine"
MODULE_SUBTITLE = "Enterprise Cost Allocation & Matrix Reporting"
MODULE_ICON     = "💰"

# ── Default payroll components ────────────────────────────────────────────────
DEFAULT_COMPONENTS = [
    "BASIC SALARY", "ANNUAL LEAVE PAY *", "ANNUAL WAGE SUPPLEMENT",
    "BACK PAY OF BASIC", "COMMISSION", "HOUSING ALLOWANCE",
    "INCENTIVE PAYMENT", "IT STANDBY ALLOWANCE", "MONTHLY ALLOWANCE",
    "PROFIT SHARING", "SPECIAL ALLOWANCE", "TRANSPORT ALLOWANCE",
    "NATIONAL SERVICE PAY DEDUCTION", "GROSS WAGES",
    "CHINESE DEV'T ASST. FUND", "MOSQUE MENDAKI BLDG FUND", "SINDA FUND",
    "EMPLOYEE CPF", "NETT WAGES", "EMPLOYER CPF", "TOTAL CPF", "SDF", "FWL",
]

# ── Report types ───────────────────────────────────────────────────────────────
REPORT_TYPES = {
    "Full Month":    "All components included.",
    "Month END":     "Monthly components only (Basic, Allowances, CPF, SDF, FWL). Excludes Profit Share / Bonus / AWS.",
    "Bonus/Special": "Profit Share / Bonus / AWS and their CPF compliance components only.",
}

# ── Export ─────────────────────────────────────────────────────────────────────
EXPORT_MIME      = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
COMBINED_FNAME   = "Cost_Report_{period}.xlsx"

# ── Design tokens ──────────────────────────────────────────────────────────────
COLORS = {
    "primary":   "#1F4E79",
    "accent":    "#2E75B6",
    "success":   "#2D6A4F",
    "warning":   "#B5451B",
    "surface":   "#F0F4F8",
    "border":    "#D9E2EC",
    "flag_warn": "#FFF8E1",
    "flag_err":  "#FFEBEE",
    "flag_info": "#E3F2FD",
    "ok":        "#E8F5E9",
    "manual":    "#F3E5F5",
}

# ── KPI icons ──────────────────────────────────────────────────────────────────
KPI_ICONS = {
    "companies":  "🏢",
    "headcount":  "👤",
    "total":      "💵",
    "flags":      "🚩",
    "missing":    "⚠️",
}
