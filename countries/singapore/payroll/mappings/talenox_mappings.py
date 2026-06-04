"""
countries/singapore/payroll/mappings/talenox_mappings.py
─────────────────────────────────────────────────────────
Column mapping definitions for Talenox (Singapore payroll provider).

Maps Talenox export column names → internal canonical field names.
Isolated per provider. No business logic. Pure mapping tables.
"""

from __future__ import annotations


# ── Employee column mappings ──────────────────────────────────────
TALENOX_EMPLOYEE_COLUMN_MAP: dict[str, str] = {
    "Employee ID":              "employee_id",
    "Full Name":                "full_name",
    "First Name":               "first_name",
    "Last Name":                "last_name",
    "NRIC/FIN":                 "national_id",
    "Date of Birth":            "date_of_birth",
    "Gender":                   "gender",
    "Nationality":              "nationality",
    "Employment Status":        "employment_status",
    "Employment Type":          "employment_type",
    "Date Joined":              "hire_date",
    "Resignation Date":         "termination_date",
    "Company":                  "company_id",
    "Department":               "department",
    "Designation":              "job_title",
    "Cost Centre":              "cost_center",
    "Reporting Manager ID":     "manager_id",
    "Work Country":             "work_country",
    "Work Location":            "work_location",
    "Bank":                     "bank_code",
    "Bank Account No":          "bank_account_number",
    "Currency":                 "currency",
}

# ── Payroll column mappings ───────────────────────────────────────
TALENOX_PAYROLL_COLUMN_MAP: dict[str, str] = {
    "Payroll ID":               "payroll_record_id",
    "Employee ID":              "employee_id",
    "Company":                  "company_id",
    "Payroll Month":            "payroll_cycle",
    "Country":                  "country",
    "Currency":                 "currency",
    "Basic Salary":             "basic_salary",
    "Gross Salary":             "gross_salary",
    "Total Allowances":         "allowances_total",
    "Overtime":                 "overtime_pay",
    "Bonus":                    "bonus",
    "Commission":               "commission",
    "Total Deductions":         "deductions_total",
    "Employee CPF":             "employee_cpf",
    "Employer CPF":             "employer_cpf",
    "Income Tax":               "income_tax",
    "Net Salary":               "net_salary",
    "Unpaid Leave Days":        "unpaid_leave_days",
    "Unpaid Leave Deduction":   "unpaid_leave_amount",
    "Payment Date":             "payment_date",
    "Payment Method":           "payment_method",
    "Status":                   "payroll_status",
}

# ── Leave column mappings ─────────────────────────────────────────
TALENOX_LEAVE_COLUMN_MAP: dict[str, str] = {
    "Leave ID":                 "leave_record_id",
    "Employee ID":              "employee_id",
    "Company":                  "company_id",
    "Leave Type":               "leave_type",
    "Status":                   "leave_status",
    "Start Date":               "start_date",
    "End Date":                 "end_date",
    "Days":                     "days_taken",
    "Balance Before":           "balance_before",
    "Balance After":            "balance_after",
    "Payroll Month":            "payroll_cycle",
    "Is Unpaid":                "is_unpaid",
    "Applied By":               "applied_by",
    "Approved By":              "approved_by",
    "Applied At":               "applied_at",
    "Approved At":              "approved_at",
    "Remarks":                  "remarks",
}

# ── Value normalization maps ──────────────────────────────────────
# Maps Talenox display values → internal enum values

TALENOX_EMPLOYMENT_STATUS_MAP: dict[str, str] = {
    "Active":      "active",
    "Inactive":    "inactive",
    "Resigned":    "terminated",
    "Terminated":  "terminated",
    "On Leave":    "on_leave",
}

TALENOX_EMPLOYMENT_TYPE_MAP: dict[str, str] = {
    "Full-time":    "full_time",
    "Part-time":    "part_time",
    "Contract":     "contract",
    "Intern":       "intern",
    "Internship":   "intern",
}

TALENOX_LEAVE_TYPE_MAP: dict[str, str] = {
    "Annual Leave":           "annual",
    "Medical Leave":          "medical",
    "Childcare Leave":        "childcare",
    "Maternity Leave":        "maternity",
    "Paternity Leave":        "paternity",
    "Compassionate Leave":    "compassionate",
    "No Pay Leave":           "unpaid",
    "Hospitalisation Leave":  "hospitalisation",
    "Others":                 "other",
}

TALENOX_PAYROLL_STATUS_MAP: dict[str, str] = {
    "Draft":      "draft",
    "Approved":   "approved",
    "Processed":  "processed",
    "Paid":       "paid",
    "Cancelled":  "cancelled",
    "Void":       "cancelled",
}