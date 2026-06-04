"""
countries/indonesia/payroll/mappings/gadjian_mappings.py
─────────────────────────────────────────────────────────
Column mapping definitions for Gadjian (Indonesia payroll provider).

Maps Gadjian export column names → internal canonical field names.
Isolated per provider. No business logic. Pure mapping tables.
"""

from __future__ import annotations


# ── Employee column mappings ──────────────────────────────────────
GADJIAN_EMPLOYEE_COLUMN_MAP: dict[str, str] = {
    "ID Karyawan":              "employee_id",
    "Nama Lengkap":             "full_name",
    "Nama Depan":               "first_name",
    "Nama Belakang":            "last_name",
    "NIK":                      "national_id",
    "Tanggal Lahir":            "date_of_birth",
    "Jenis Kelamin":            "gender",
    "Kewarganegaraan":          "nationality",
    "Status Karyawan":          "employment_status",
    "Tipe Karyawan":            "employment_type",
    "Tanggal Bergabung":        "hire_date",
    "Tanggal Keluar":           "termination_date",
    "Perusahaan":               "company_id",
    "Departemen":               "department",
    "Jabatan":                  "job_title",
    "Pusat Biaya":              "cost_center",
    "ID Atasan":                "manager_id",
    "Negara Kerja":             "work_country",
    "Lokasi Kerja":             "work_location",
    "Nama Bank":                "bank_code",
    "Nomor Rekening":           "bank_account_number",
    "Mata Uang":                "currency",
}

# ── Payroll column mappings ───────────────────────────────────────
GADJIAN_PAYROLL_COLUMN_MAP: dict[str, str] = {
    "ID Gaji":                  "payroll_record_id",
    "ID Karyawan":              "employee_id",
    "Perusahaan":               "company_id",
    "Periode Gaji":             "payroll_cycle",
    "Negara":                   "country",
    "Mata Uang":                "currency",
    "Gaji Pokok":               "basic_salary",
    "Gaji Bruto":               "gross_salary",
    "Total Tunjangan":          "allowances_total",
    "Lembur":                   "overtime_pay",
    "Bonus":                    "bonus",
    "Komisi":                   "commission",
    "Total Potongan":           "deductions_total",
    "BPJS Tenaga Kerja Karyawan": "employee_cpf",
    "BPJS Tenaga Kerja Perusahaan": "employer_cpf",
    "PPh 21":                   "income_tax",
    "Gaji Bersih":              "net_salary",
    "Hari Cuti Tidak Dibayar":  "unpaid_leave_days",
    "Potongan Cuti Tidak Dibayar": "unpaid_leave_amount",
    "Tanggal Pembayaran":       "payment_date",
    "Metode Pembayaran":        "payment_method",
    "Status":                   "payroll_status",
}

# ── Leave column mappings ─────────────────────────────────────────
GADJIAN_LEAVE_COLUMN_MAP: dict[str, str] = {
    "ID Cuti":                  "leave_record_id",
    "ID Karyawan":              "employee_id",
    "Perusahaan":               "company_id",
    "Jenis Cuti":               "leave_type",
    "Status":                   "leave_status",
    "Tanggal Mulai":            "start_date",
    "Tanggal Selesai":          "end_date",
    "Jumlah Hari":              "days_taken",
    "Saldo Sebelum":            "balance_before",
    "Saldo Sesudah":            "balance_after",
    "Periode Gaji":             "payroll_cycle",
    "Cuti Tidak Dibayar":       "is_unpaid",
    "Diajukan Oleh":            "applied_by",
    "Disetujui Oleh":           "approved_by",
    "Tanggal Pengajuan":        "applied_at",
    "Tanggal Persetujuan":      "approved_at",
    "Keterangan":               "remarks",
}

# ── Value normalization maps ──────────────────────────────────────

GADJIAN_EMPLOYMENT_STATUS_MAP: dict[str, str] = {
    "Aktif":       "active",
    "Tidak Aktif": "inactive",
    "Keluar":      "terminated",
    "Cuti":        "on_leave",
}

GADJIAN_EMPLOYMENT_TYPE_MAP: dict[str, str] = {
    "Tetap":       "full_time",
    "Paruh Waktu": "part_time",
    "Kontrak":     "contract",
    "Magang":      "intern",
}

GADJIAN_LEAVE_TYPE_MAP: dict[str, str] = {
    "Cuti Tahunan":        "annual",
    "Cuti Sakit":          "medical",
    "Cuti Anak":           "childcare",
    "Cuti Melahirkan":     "maternity",
    "Cuti Ayah":           "paternity",
    "Cuti Duka":           "compassionate",
    "Cuti Tanpa Bayar":    "unpaid",
    "Cuti Rawat Inap":     "hospitalisation",
    "Lainnya":             "other",
}

GADJIAN_PAYROLL_STATUS_MAP: dict[str, str] = {
    "Draft":       "draft",
    "Disetujui":   "approved",
    "Diproses":    "processed",
    "Dibayar":     "paid",
    "Dibatalkan":  "cancelled",
}

GADJIAN_GENDER_MAP: dict[str, str] = {
    "Laki-laki": "M",
    "Perempuan":  "F",
}