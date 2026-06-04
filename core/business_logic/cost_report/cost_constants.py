"""
core/business_logic/cost_report/cost_constants.py
──────────────────────────────────────────────────
Centralized constants, labels, tokens, and identifiers for the
Cost Report enterprise module.

All consuming modules import from here — no magic strings in page files.
"""

from __future__ import annotations

# ── Module identity ────────────────────────────────────────────────────────────

WORKFLOW_ID     = "cost_report_generation"
MODULE_TITLE    = "Cost Report Generation"
MODULE_SUBTITLE = "Enterprise Payroll Cost Allocation & Governance Runtime"
MODULE_ICON     = "💰"
NAV_PATH        = "Singapore → Payroll → Cost Report Generation"

# ── Report types ───────────────────────────────────────────────────────────────

SUPPORTED_REPORT_TYPES = [
    "Full Month",
    "Month END",
    "Bonus/Special",
]

REPORT_TYPE_DESCRIPTIONS: dict[str, str] = {
    "Full Month":    "All payroll components included.",
    "Month END":     "Monthly components only — Basic, Allowances, CPF, SDF, FWL. Excludes Profit Share / Bonus / AWS.",
    "Bonus/Special": "Profit Share / Bonus / AWS and their CPF compliance components only.",
}

# ── Upload ─────────────────────────────────────────────────────────────────────

DEFAULT_NET_PAY_COL   = "NETT WAGES"
DEFAULT_PAY_HEADER_ROW = 6

SUPPORTED_UPLOAD_TYPES = ["xlsx", "xls"]

UPLOAD_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

# ── Session state keys ────────────────────────────────────────────────────────

SK_RESULT           = "cr_v2_result"
SK_SELECTED_PERIOD  = "cr_v2_period"
SK_SELECTED_COMPANY = "cr_v2_company"
SK_OVERRIDES        = "cr_v2_overrides"
SK_PROCESSING       = "cr_v2_processing"
SK_UPLOAD_PAYLOAD   = "cr_v2_upload_payload"
SK_REVIEW_FILTER    = "cr_v2_review_filter"

# ── KPI labels ────────────────────────────────────────────────────────────────

KPI_LABELS: dict[str, dict] = {
    "companies": {
        "title":    "Companies Processed",
        "icon":     "🏢",
        "subtitle": "Runtime grouping",
    },
    "headcount": {
        "title":    "Total Head Count",
        "icon":     "👤",
        "subtitle": "Payroll true HC",
    },
    "total_cost": {
        "title":    "Total Allocated Cost",
        "icon":     "💵",
        "subtitle": "Grand total across CCs",
    },
    "flags": {
        "title":    "Allocation Flags",
        "icon":     "🚩",
        "subtitle": "CC mismatches detected",
    },
    "missing_mpc": {
        "title":    "Missing MPC",
        "icon":     "⚠️",
        "subtitle": "Employees without MPC mapping",
    },
    "reconciliation": {
        "title":    "Reconciliation",
        "icon":     "🔄",
        "subtitle": "NETT WAGES status",
    },
    "periods": {
        "title":    "Periods Processed",
        "icon":     "📅",
        "subtitle": "Payroll periods",
    },
    "insights": {
        "title":    "Review Insights",
        "icon":     "🔍",
        "subtitle": "Smart review findings",
    },
}

# ── Governance labels ──────────────────────────────────────────────────────────

GOVERNANCE_LABELS: dict[str, dict] = {
    "VALIDATION_FAILED": {
        "label":       "VALIDATION FAILED",
        "icon":        "🔴",
        "css_class":   "failed",
        "description": "Blocking errors detected. Resolve all issues and re-upload.",
    },
    "REVIEW_PENDING": {
        "label":       "REVIEW PENDING",
        "icon":        "🟡",
        "css_class":   "review",
        "description": "Reconciliation mismatch detected. Workflow awaits human review.",
    },
    "UNDER_REVIEW": {
        "label":       "UNDER REVIEW",
        "icon":        "🟠",
        "css_class":   "review",
        "description": "High-severity allocation flags detected. Review findings before proceeding.",
    },
    "APPROVAL_PENDING": {
        "label":       "APPROVAL PENDING",
        "icon":        "🟢",
        "css_class":   "approved",
        "description": "All checks passed. Cost report is ready for payroll approval.",
    },
    "APPROVED": {
        "label":       "APPROVED",
        "icon":        "✅",
        "css_class":   "approved",
        "description": "Cost report approved. Proceeding to export.",
    },
    "COMPLETED": {
        "label":       "COMPLETED",
        "icon":        "✅",
        "css_class":   "approved",
        "description": "Cost report exported and workflow completed.",
    },
}

# ── Severity colors (CSS background / border / text) ──────────────────────────

SEVERITY_COLORS: dict[str, dict[str, str]] = {
    "high": {
        "background": "#fef2f2",
        "border":     "#ef4444",
        "text":       "#b91c1c",
        "icon":       "🔴",
        "label":      "High",
    },
    "medium": {
        "background": "#fffbeb",
        "border":     "#f59e0b",
        "text":       "#92400e",
        "icon":       "🟡",
        "label":      "Medium",
    },
    "low": {
        "background": "#f0fdf4",
        "border":     "#4ade80",
        "text":       "#166534",
        "icon":       "🟢",
        "label":      "Low",
    },
    "info": {
        "background": "#eff6ff",
        "border":     "#3b82f6",
        "text":       "#1e40af",
        "icon":       "🔵",
        "label":      "Info",
    },
}

# ── Insight type labels ────────────────────────────────────────────────────────

INSIGHT_TYPE_LABELS: dict[str, str] = {
    "missing_mpc":          "Missing MPC Mapping",
    "cc_mismatch":          "Cost Centre Mismatch",
    "nett_mismatch":        "NETT Reconciliation Mismatch",
    "negative_allocation":  "Negative Allocation",
    "zero_cost":            "Zero-Cost Allocation",
    "hc_anomaly":           "Head Count Anomaly",
    "accrual_zero":         "Zero Accrued AWS",
    "override_audit":       "Manual Override Active",
    "duplicate":            "Duplicate CC Allocation",
    "abnormal_pct":         "Abnormal Allocation Percentage",
}

# ── Export ─────────────────────────────────────────────────────────────────────

EXPORT_COMBINED_FNAME   = "Cost_Report_{period}.xlsx"
EXPORT_COMPANY_FNAME    = "Cost_Report_{company}_{period}.xlsx"

# ── Payroll components ─────────────────────────────────────────────────────────
# Full ordered list of payroll column names passed to the allocation engine.
# Matches legacy modules/cost_report/config.py DEFAULT_COMPONENTS exactly.
# The processor intersects this list with actual payroll columns at runtime,
# so extra entries are harmless — but missing entries produce zero Grand Totals.

DEFAULT_PAYROLL_COMPONENTS: list[str] = [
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
    "GROSS WAGES",
    "CHINESE DEV'T ASST. FUND",
    "MOSQUE MENDAKI BLDG FUND",
    "SINDA FUND",
    "EMPLOYEE CPF",
    "NETT WAGES",
    "EMPLOYER CPF",
    "TOTAL CPF",
    "SDF",
    "FWL",
]