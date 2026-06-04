"""
reporter.py
===========
Builds two kinds of Excel outputs:

1. build_excel_report()
   Combined workbook (one per period):
     • One sheet per company  – Cost Report
     • All Companies          – Grand Summary
     • Reconciliation         – NETT WAGES + Grand Total vs Payroll
     • Payroll Report         – Employees missing from MPC
     • Flag Report            – CC mismatches and missing employees

2. build_company_report()
   Per-company workbook named:
     Payroll Summary Report_{Company}_{Month Year}_SGP.xlsx
   Contains:
     • Cost Report sheet       – full breakdown including manual CC overrides
     • Profit/Bonus Report     – bonus components only, with compliance note
     • Reconciliation          – NETT WAGES check for this company
     • Payroll Report          – missing MPC employees for this company
     • Flag Report             – flags for this company
"""

import io
import calendar
import pandas as pd
import xlsxwriter

# ── Palette ───────────────────────────────────────────────────────────────────
HDR_BG  = "#1F4E79"; HDR_FG  = "#FFFFFF"
TOT_BG  = "#2E75B6"; TOT_FG  = "#FFFFFF"
ALT_BG  = "#EBF3FB"; FLAG_BG = "#FFF8E1"
OK_BG   = "#E8F5E9"; ERR_BG  = "#FFEBEE"
WARN_BG = "#FFF3CD"; INFO_BG = "#D1ECF1"
MAN_BG  = "#F3E5F5"  # light purple – manual override rows
BONUS_BG= "#E8F5E9"  # light green  – bonus/profit rows
FONT    = "Calibri"; SZ = 10

# ── Bonus / Profit components ─────────────────────────────────────────────────
BONUS_COMPONENTS = [
    "ANNUAL WAGE SUPPLEMENT",
    "COMMISSION",
    "INCENTIVE PAYMENT",
    "PROFIT SHARING",
]

# ── Helpers ───────────────────────────────────────────────────────────────────

def _safe_name(name: str, used: dict) -> str:
    clean = "".join(c if c not in r'\/:*?[]' else "_" for c in str(name))[:28]
    if clean in used:
        used[clean] += 1
        return f"{clean}_{used[clean]}"
    used[clean] = 0
    return clean


def _period_to_month_year(period: str) -> str:
    """'202604' → 'April 2026'"""
    try:
        y = int(str(period)[:4])
        m = int(str(period)[4:6])
        return f"{calendar.month_name[m]} {y}"
    except Exception:
        return str(period)


def _company_filename(company: str, period: str) -> str:
    """Return the strict filename format required."""
    safe = "".join(c if c.isalnum() or c in " .-_()" else "_" for c in company).strip()
    month_year = _period_to_month_year(period)
    return f"Payroll Summary Report_{safe}_{month_year}_SGP.xlsx"


# ── Shared format factory ─────────────────────────────────────────────────────

def _make_formats(wb):
    def f(**kw):
        base = {"font_name": FONT, "font_size": SZ, "border": 1, "valign": "vcenter"}
        base.update(kw)
        return wb.add_format(base)

    return {
        "hdr":    f(bold=True, bg_color=HDR_BG, font_color=HDR_FG, align="center", text_wrap=True),
        "cell":   f(),
        "alt":    f(bg_color=ALT_BG),
        "num":    f(num_format="#,##0.00", align="right"),
        "num_a":  f(num_format="#,##0.00", align="right", bg_color=ALT_BG),
        "pct":    f(num_format="0.0000",   align="center"),
        "pct_a":  f(num_format="0.0000",   align="center", bg_color=ALT_BG),
        "flag":   f(bg_color=FLAG_BG, text_wrap=True),
        "ok":     f(bg_color=OK_BG),
        "err":    f(bg_color=ERR_BG),
        "warn":   f(bg_color=WARN_BG, text_wrap=True),
        "info":   f(bg_color=INFO_BG, text_wrap=True),
        "man":    f(bg_color=MAN_BG, text_wrap=True),    # manual override
        "bonus":  f(bg_color=BONUS_BG),                  # bonus row
        "tot_l":  f(bold=True, bg_color=TOT_BG, font_color=TOT_FG, align="right"),
        "tot_n":  f(bold=True, bg_color=TOT_BG, font_color=TOT_FG,
                    num_format="#,##0.00", align="right"),
        "tot_p":  f(bold=True, bg_color=TOT_BG, font_color=TOT_FG,
                    num_format="0.0000", align="center"),
        "title":  wb.add_format({"bold": True, "font_name": FONT, "font_size": 13,
                                  "font_color": HDR_BG, "align": "center", "valign": "vcenter"}),
        "sub":    wb.add_format({"bold": True, "font_name": FONT, "font_size": 10,
                                  "font_color": "#555555", "italic": True}),
    }


# ── Core cost-sheet writer ─────────────────────────────────────────────────────

def _write_cost_sheet(ws, df: pd.DataFrame, title: str, F: dict):
    fixed    = ["Cost Center Code", "Cost Center Description", "Head Count"]
    rmk_col  = ["Remarks"] if "Remarks" in df.columns else []
    num_cols = [c for c in df.columns if c not in fixed + ["Grand Total"] + rmk_col]
    all_cols = fixed + num_cols + ["Grand Total"] + rmk_col

    ws.merge_range(0, 0, 0, len(all_cols) - 1, title, F["title"])
    ws.set_row(0, 22); ws.set_row(1, 32)
    for ci, col in enumerate(all_cols):
        ws.write(1, ci, col, F["hdr"])

    ws.set_column(0, 0, 22); ws.set_column(1, 1, 55); ws.set_column(2, 2, 10)
    ws.set_column(3, max(3, len(all_cols) - 2), 18)
    if rmk_col:
        ws.set_column(len(all_cols) - 1, len(all_cols) - 1, 28)
    ws.freeze_panes(2, 0)
    ws.autofilter(1, 0, 1 + len(df), len(all_cols) - 1)

    for ri, (_, row) in enumerate(df.iterrows()):
        er  = 2 + ri
        alt = ri % 2 == 1
        rmk = str(row.get("Remarks", "")).strip()
        is_manual  = "Manual Override" in rmk
        is_leaver  = "Leaver"          in rmk
        is_missing = "Missing in MPC"  in rmk

        fc = (F["man"]  if is_manual  else
              F["flag"] if is_leaver or is_missing else
              F["alt"]  if alt else F["cell"])
        fn = (F["man"]  if is_manual  else
              F["flag"] if is_leaver or is_missing else
              F["num_a"] if alt else F["num"])
        fp = (F["man"]  if is_manual  else
              F["flag"] if is_leaver or is_missing else
              F["pct_a"] if alt else F["pct"])

        for ci, col in enumerate(all_cols):
            v = row.get(col, "")
            if col == "Head Count":
                try:    ws.write_number(er, ci, float(v), fp)
                except: ws.write(er, ci, str(v) if pd.notna(v) else "", fp)
            elif col in fixed or col == "Remarks":
                ws.write(er, ci, str(v) if pd.notna(v) else "", fc)
            else:
                try:    ws.write_number(er, ci, float(v), fn)
                except: ws.write(er, ci, str(v) if pd.notna(v) else "", fn)

    # Totals
    tr = 2 + len(df)
    ws.set_row(tr, 16)
    ws.write(tr, 0, "TOTAL", F["tot_l"]); ws.write(tr, 1, "", F["tot_l"])
    ws.write_number(tr, 2, round(df["Head Count"].sum(), 4), F["tot_p"])
    for ci, col in enumerate(all_cols[3:], 3):
        if col == "Remarks":
            ws.write(tr, ci, "", F["tot_l"])
        else:
            ws.write_number(
                tr, ci,
                round(pd.to_numeric(df[col], errors="coerce").sum(), 2),
                F["tot_n"]
            )

    # Legend
    legend_row = tr + 2
    ws.write(legend_row, 0, "Colour Legend:", F["sub"])
    ws.write(legend_row, 1, "Leaver / Missing in MPC", F["flag"])
    ws.write(legend_row, 2, "Manual CC Override", F["man"])


# ── Bonus / Profit sheet writer ───────────────────────────────────────────────

def _write_bonus_sheet(ws, df: pd.DataFrame, company: str, period: str, F: dict):
    """Write a Profit/Bonus breakdown sheet with compliance note."""
    bonus_cols = [c for c in BONUS_COMPONENTS if c in df.columns]
    if not bonus_cols:
        ws.write(0, 0, "No bonus/profit components in this period.", F["cell"])
        return

    fixed    = ["Cost Center Code", "Cost Center Description", "Head Count"]
    rmk_col  = ["Remarks"] if "Remarks" in df.columns else []
    all_cols = fixed + bonus_cols + ["Bonus Grand Total"] + rmk_col

    title = f"Profit / Bonus Report – {company} | Period: {period}"
    ws.merge_range(0, 0, 0, len(all_cols) - 1, title, F["title"])

    # Compliance note
    note = (
        "COMPLIANCE NOTE: Bonus and profit-sharing payments are subject to CPF "
        "contributions where the employee's total wages (including bonus) do not "
        "exceed the CPF Wage Ceiling. AWS is payable once per calendar year. "
        "Commission and incentive payments follow the contractual agreement and "
        "must be reported to IRAS under IR8A. This report is for internal "
        "management review only and must be approved before disbursement."
    )
    ws.merge_range(1, 0, 2, len(all_cols) - 1, note, F["warn"])
    ws.set_row(1, 30); ws.set_row(2, 30); ws.set_row(3, 28)

    for ci, col in enumerate(all_cols):
        ws.write(3, ci, col, F["hdr"])

    ws.set_column(0, 0, 22); ws.set_column(1, 1, 55); ws.set_column(2, 2, 10)
    ws.set_column(3, len(all_cols) - 1, 20)
    ws.freeze_panes(4, 0)

    # Build bonus-only view (exclude rows where all bonus cols are 0)
    bonus_df = df.copy()
    bonus_df["Bonus Grand Total"] = bonus_df[bonus_cols].sum(axis=1).round(2)
    bonus_df = bonus_df[bonus_df["Bonus Grand Total"] != 0].copy()

    for ri, (_, row) in enumerate(bonus_df.iterrows()):
        er = 4 + ri
        for ci, col in enumerate(all_cols):
            v = row.get(col, "")
            if col == "Head Count":
                try:    ws.write_number(er, ci, float(v), F["pct"])
                except: ws.write(er, ci, str(v) if pd.notna(v) else "", F["pct"])
            elif col in fixed or col == "Remarks":
                ws.write(er, ci, str(v) if pd.notna(v) else "", F["bonus"])
            else:
                try:    ws.write_number(er, ci, float(v), F["num"])
                except: ws.write(er, ci, str(v) if pd.notna(v) else "", F["bonus"])

    # Totals
    tr = 4 + len(bonus_df)
    ws.write(tr, 0, "TOTAL", F["tot_l"]); ws.write(tr, 1, "", F["tot_l"])
    ws.write_number(tr, 2, round(bonus_df["Head Count"].sum(), 4), F["tot_p"])
    for ci, col in enumerate(all_cols[3:], 3):
        if col == "Remarks":
            ws.write(tr, ci, "", F["tot_l"])
        else:
            ws.write_number(
                tr, ci,
                round(pd.to_numeric(bonus_df[col], errors="coerce").sum(), 2),
                F["tot_n"]
            )


# ── Reconciliation sheet writer ───────────────────────────────────────────────

def _write_recon_sheet(ws, nett_recon: pd.DataFrame, recon_df: pd.DataFrame,
                       net_pay_col: str, period: str, F: dict):
    cols = list(nett_recon.columns)
    ws.merge_range(0, 0, 0, len(cols) - 1,
                   f"NETT WAGES Reconciliation – Period {period}", F["title"])
    ws.set_row(0, 22); ws.set_row(1, 28)
    for ci, col in enumerate(cols):
        ws.write(1, ci, col, F["hdr"])
    ws.set_column(0, 0, 45); ws.set_column(1, len(cols) - 1, 22)

    nf = F["num"]
    for ri, (_, row) in enumerate(nett_recon.iterrows()):
        er = 2 + ri
        st = str(row.get("Status", ""))
        rf = F["ok"] if "✅" in st else (F["err"] if "❌" in st else F["warn"])
        for ci, col in enumerate(cols):
            v = row[col]
            if col in ("Cost Report NETT WAGES", "Payroll NETT WAGES",
                        "Difference", "CC Head Count (sum %)"):
                try:    ws.write_number(er, ci, float(v), nf)
                except: ws.write(er, ci, str(v), rf)
            elif col == "True Head Count":
                try:    ws.write_number(er, ci, int(float(v)), nf)
                except: ws.write(er, ci, str(v), rf)
            else:
                ws.write(er, ci, str(v) if pd.notna(v) else "", rf)


# ── Payroll report sheet writer ───────────────────────────────────────────────

def _write_payroll_report_sheet(ws, pay_report: pd.DataFrame, period: str, F: dict):
    pr_cols = list(pay_report.columns) if not pay_report.empty else \
        ["Employee ID", "Employee Name", "Company", "Cost Centre",
         "CC Description", "Termination Date", "Remark"]
    ws.merge_range(0, 0, 0, len(pr_cols) - 1,
                   f"Payroll Report – Employees Missing from MPC | Period: {period}",
                   F["title"])
    ws.set_row(0, 22); ws.set_row(1, 28)
    for ci, col in enumerate(pr_cols):
        ws.write(1, ci, col, F["hdr"])
    ws.set_column(0, 0, 14); ws.set_column(1, 1, 30)
    ws.set_column(2, 2, 40); ws.set_column(3, 3, 20)
    ws.set_column(4, 4, 55); ws.set_column(5, 5, 18); ws.set_column(6, 6, 20)

    if not pay_report.empty:
        for ri, (_, row) in enumerate(pay_report.iterrows()):
            er  = 2 + ri
            rmk = str(row.get("Remark", ""))
            rf  = F["warn"] if rmk == "Missing in MPC" else F["err"]
            for ci, col in enumerate(pr_cols):
                ws.write(er, ci,
                          str(row.get(col, "")) if pd.notna(row.get(col, "")) else "", rf)
    else:
        ws.write(2, 0, "No employees missing from MPC ✅", F["ok"])


# ── Flag report sheet writer ──────────────────────────────────────────────────

def _write_flag_sheet(ws, flag_df: pd.DataFrame, period: str, F: dict):
    fl_cols = ["Flag Type", "Employee ID", "Employee Name", "Company",
               "Issue", "Pivot CC", "MPC CC", "Pivot %", "MPC %"]
    ws.merge_range(0, 0, 0, len(fl_cols) - 1,
                   f"Flag Report – Reconciliation Issues | Period: {period}", F["title"])
    ws.set_row(0, 22); ws.set_row(1, 28)
    for ci, col in enumerate(fl_cols):
        ws.write(1, ci, col, F["hdr"])
    ws.set_column(0, 0, 38); ws.set_column(1, 1, 14)
    ws.set_column(2, 2, 28); ws.set_column(3, 3, 40)
    ws.set_column(4, 4, 80); ws.set_column(5, 6, 22); ws.set_column(7, 8, 15)

    if not flag_df.empty:
        for ri, (_, row) in enumerate(flag_df.iterrows()):
            er   = 2 + ri
            ftyp = str(row.get("Flag Type", ""))
            rf   = (F["err"]  if "Missing in Payroll" in ftyp else
                    F["warn"] if "Pivot vs MPC"        in ftyp else
                    F["info"])
            for ci, col in enumerate(fl_cols):
                ws.write(er, ci,
                          str(row.get(col, "")) if pd.notna(row.get(col, "")) else "", rf)
    else:
        ws.write(2, 0, "No flags – all allocations match ✅", F["ok"])



# ── Accruals sheet writer ─────────────────────────────────────────────────────

def _write_accruals_sheet(ws, accruals_df: pd.DataFrame, formulas: dict,
                           report_type: str, period: str, F: dict):
    """Write the accruals sheet with formulas declared at the top."""
    ws.set_row(0, 22)

    # Title
    title_cols = max(len(accruals_df.columns) - 1, 6)
    ws.merge_range(0, 0, 0, title_cols,
                   f"Accrued Components – Period {period}", F["title"])

    # Report type note — inlined to avoid circular/missing import from .processor
    _REPORT_TYPE_NOTES = {
        "Full Month":    "All payroll components included.",
        "Month END":     "Monthly components only — Basic, Allowances, CPF, SDF, FWL.",
        "Bonus/Special": "Profit Share / Bonus / AWS and CPF compliance components only.",
    }
    rtype_note = _REPORT_TYPE_NOTES.get(report_type, "")
    ws.set_row(1, 20)
    ws.merge_range(1, 0, 1, title_cols,
                   f"Report Type: {report_type} — {rtype_note}", F["warn"])

    # Declared formulas block
    ws.set_row(2, 14)
    ws.write(2, 0, "Accrual Formulas (CPF % sourced from payroll CPFEMPER PERCENT column):", F["sub"])
    formula_rows = list(formulas.items())
    for fi, (fname, fformula) in enumerate(formula_rows):
        ws.set_row(3 + fi, 18)
        ws.write(3 + fi, 0, f"  {fname}:", F["warn"])
        ws.merge_range(3 + fi, 1, 3 + fi, title_cols, fformula, F["info"])

    header_row = 3 + len(formula_rows) + 1
    ws.set_row(header_row, 26)
    ws.set_row(header_row - 1, 8)  # spacer

    # Data headers
    if accruals_df.empty:
        ws.write(header_row, 0, "No accrual data available.", F["cell"])
        return

    ac_cols = list(accruals_df.columns)
    for ci, col in enumerate(ac_cols):
        ws.write(header_row, ci, col, F["hdr"])

    ws.set_column(0, 0, 14); ws.set_column(1, 1, 28)
    ws.set_column(2, 2, 40); ws.set_column(3, len(ac_cols) - 1, 20)
    ws.freeze_panes(header_row + 1, 0)

    num_cols = ["Basic Salary", "AWS Paid YTD", "Accrued AWS",
                "Accrued AWS CPF Employer", "PS Paid YTD",
                "Accrued PS", "Accrued PS CPF Employer", "CPF Employer %"]

    for ri, (_, row) in enumerate(accruals_df.iterrows()):
        er = header_row + 1 + ri
        alt = ri % 2 == 1
        for ci, col in enumerate(ac_cols):
            v = row.get(col, "")
            if col in num_cols:
                try:    ws.write_number(er, ci, float(v), F["num_a"] if alt else F["num"])
                except: ws.write(er, ci, str(v), F["alt"] if alt else F["cell"])
            else:
                ws.write(er, ci, str(v) if pd.notna(v) else "", F["alt"] if alt else F["cell"])

    # Totals row
    tr = header_row + 1 + len(accruals_df)
    ws.write(tr, 0, "TOTAL", F["tot_l"])
    ws.write(tr, 1, "", F["tot_l"]); ws.write(tr, 2, "", F["tot_l"])
    for ci, col in enumerate(ac_cols[3:], 3):
        if col in num_cols:
            ws.write_number(tr, ci,
                round(pd.to_numeric(accruals_df[col], errors="coerce").sum(), 2),
                F["tot_n"])
        else:
            ws.write(tr, ci, "", F["tot_l"])

# ══════════════════════════════════════════════════════════════════════════════
# Public API
# ══════════════════════════════════════════════════════════════════════════════

def build_excel_report(
    company_data: dict,
    grand_summary: pd.DataFrame,
    reconciliation: pd.DataFrame,
    nett_recon: pd.DataFrame,
    payroll_report: pd.DataFrame,
    flag_df: pd.DataFrame,
    accruals_df: pd.DataFrame,
    accrual_formulas: dict,
    period: str,
    net_pay_col: str = "NETT WAGES",
    report_type: str = "Full Month",
) -> bytes:
    """Combined workbook – one per period."""
    buf = io.BytesIO()
    wb  = xlsxwriter.Workbook(buf, {"in_memory": True, "nan_inf_to_errors": True})
    F   = _make_formats(wb)
    used = {}

    for company, df in company_data.items():
        ws = wb.add_worksheet(_safe_name(company, used))
        _write_cost_sheet(ws, df, f"Cost Report – {company} | Period: {period}", F)

    ws_all = wb.add_worksheet(_safe_name("All Companies", used))
    _write_cost_sheet(ws_all, grand_summary,
                      f"Cost Report – All Companies | Period: {period}", F)

    ws_r = wb.add_worksheet("Reconciliation")
    _write_recon_sheet(ws_r, nett_recon, reconciliation, net_pay_col, period, F)

    ws_pr = wb.add_worksheet("Payroll Report")
    _write_payroll_report_sheet(ws_pr, payroll_report, period, F)

    ws_f = wb.add_worksheet("Flag Report")
    _write_flag_sheet(ws_f, flag_df, period, F)

    ws_ac = wb.add_worksheet("Accrued Components")
    _write_accruals_sheet(ws_ac, accruals_df, accrual_formulas, report_type, period, F)

    wb.close(); buf.seek(0)
    return buf.read()


def build_company_report(
    company: str,
    cost_df: pd.DataFrame,
    nett_recon: pd.DataFrame,
    payroll_report: pd.DataFrame,
    flag_df: pd.DataFrame,
    accruals_df: pd.DataFrame,
    accrual_formulas: dict,
    period: str,
    net_pay_col: str = "NETT WAGES",
    report_type: str = "Full Month",
) -> tuple:
    """
    Per-company workbook.
    Returns (filename, bytes).
    """
    filename = _company_filename(company, period)
    month_year = _period_to_month_year(period)
    buf = io.BytesIO()
    wb  = xlsxwriter.Workbook(buf, {"in_memory": True, "nan_inf_to_errors": True})
    F   = _make_formats(wb)

    # 1. Cost Report
    ws_c = wb.add_worksheet("Cost Report")
    _write_cost_sheet(
        ws_c, cost_df,
        f"Payroll Summary Report – {company} | {month_year}", F
    )

    # 2. Profit/Bonus Report
    ws_b = wb.add_worksheet("Profit & Bonus Report")
    _write_bonus_sheet(ws_b, cost_df, company, month_year, F)

    # 3. Reconciliation (this company only)
    co_recon = nett_recon[nett_recon["Company"].isin([company, "** TOTAL **"])].copy()
    ws_r = wb.add_worksheet("Reconciliation")
    _write_recon_sheet(ws_r, co_recon, pd.DataFrame(), net_pay_col, month_year, F)

    # 4. Payroll Report (this company only)
    co_pay_report = (payroll_report[payroll_report["Company"] == company].copy()
                     if not payroll_report.empty else payroll_report)
    ws_pr = wb.add_worksheet("Payroll Report")
    _write_payroll_report_sheet(ws_pr, co_pay_report, month_year, F)

    # 5. Flag Report (this company only)
    co_flags = (flag_df[flag_df["Company"] == company].copy()
                if not flag_df.empty else flag_df)
    ws_f = wb.add_worksheet("Flag Report")
    _write_flag_sheet(ws_f, co_flags, month_year, F)

    # 6. Accruals (this company only)
    co_accruals = (accruals_df[accruals_df["Company"] == company].copy()
                   if not accruals_df.empty else accruals_df)
    ws_ac = wb.add_worksheet("Accrued Components")
    _write_accruals_sheet(ws_ac, co_accruals, accrual_formulas, report_type, month_year, F)

    wb.close(); buf.seek(0)
    return filename, buf.read()