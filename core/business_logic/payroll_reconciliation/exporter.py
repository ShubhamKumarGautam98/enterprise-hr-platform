"""
core/business/payroll_reconciliation/exporter.py
─────────────────────────────────────────────────
Export runtime for the Payroll Reconciliation module.

Generates a professional Finance & Payroll Management workbook.
Returns (export_bytes, export_filename) — no Streamlit calls.

Sheet inventory (in order):
  ── MAIN REPORT ──────────────────────────────────────────
  1.  Summary             Executive summary (matches reference workbook)
  2.  Variance Bridge     Payroll movement waterfall
  3.  Exceptions          All reconciliation exceptions
  4.  Employee Detail     Per-employee period comparison

  ── SUPPORTING (audit) ───────────────────────────────────
  5.  CPF Audit           CPF compliance findings
  6.  Treasury Audit      Treasury / payout split findings
  7.  Control Totals      High-level control verification

All calculations from the reconciliation engine are preserved
verbatim — no re-computation occurs here.
"""

from __future__ import annotations

import io
from datetime import datetime

import pandas as pd
import xlsxwriter

from core.business_logic.payroll_reconciliation.constants import EXPORT_SHEETS
from core.business_logic.payroll_reconciliation.state import append_audit_event


# ════════════════════════════════════════════════════════════════════
# COLOUR PALETTE  (matches reference workbook)
# ════════════════════════════════════════════════════════════════════

_NAVY        = "#1E3A5F"   # title band / section headers
_NAVY_DARK   = "#162D4A"   # closing totals

_BLUE_HDR    = "#2E4A7A"   # table column-header row
_BLUE_LIGHT  = "#DBEAFE"   # info row background
_BLUE_SECT   = "#D6E4F7"   # section label background (light blue)

_WHITE       = "#FFFFFF"
_GREY_LIGHT  = "#F5F8FC"   # odd row stripe
_GREY_MID    = "#E2E8F0"

_GREEN_TEXT  = "#1A5C38"   # positive variance text
_GREEN_BG    = "#E2F4EC"   # positive cell fill
_RED_TEXT    = "#9B1C1C"   # negative variance text / error label
_RED_BG      = "#FDECEA"   # error row fill
_AMBER_BG    = "#FEF9E7"   # warning row fill
_AMBER_TEXT  = "#7D5A00"
_INFO_BG     = "#EFF6FF"

_GREY_TEXT   = "#64748B"


# ════════════════════════════════════════════════════════════════════
# FORMAT REGISTRY
# ════════════════════════════════════════════════════════════════════

def _add_formats(wb: xlsxwriter.Workbook) -> dict:
    B = {"font_name": "Calibri", "font_size": 10}

    def f(**kw):
        return wb.add_format({**B, **kw})

    return {
        # ── Title band ───────────────────────────────────────────────
        "title_band": f(
            bold=True, font_size=16, font_color=_WHITE,
            bg_color=_NAVY, align="left", valign="vcenter",
        ),
        "subtitle_band": f(
            font_size=9, font_color="#94A3B8", italic=True,
            bg_color=_NAVY, align="left", valign="vcenter",
        ),

        # ── Section heading (bold left-aligned, light blue bg) ───────
        "section": f(
            bold=True, font_size=10, font_color=_NAVY,
            bg_color=_BLUE_SECT, border=1,
        ),

        # ── Table column headers (navy bg, white text) ───────────────
        "col_hdr": f(
            bold=True, font_size=10, font_color=_WHITE,
            bg_color=_BLUE_HDR, border=1, align="center", valign="vcenter",
            text_wrap=True,
        ),
        "col_hdr_left": f(
            bold=True, font_size=10, font_color=_WHITE,
            bg_color=_BLUE_HDR, border=1, align="left", valign="vcenter",
        ),

        # ── Data cells ───────────────────────────────────────────────
        "text":         f(border=1, valign="vcenter"),
        "text_bold":    f(bold=True, border=1, valign="vcenter"),
        "text_centre":  f(border=1, align="center", valign="vcenter"),
        "text_italic":  f(italic=True, font_color=_GREY_TEXT, font_size=9),

        "number":       f(num_format="#,##0.00", border=1, valign="vcenter"),
        "integer":      f(num_format="#,##0", border=1, valign="vcenter", align="center"),
        "pct":          f(num_format="0.0%", border=1, valign="vcenter", align="right"),
        "pct_signed":   f(num_format="+0.0%;-0.0%;0.0%", border=1,
                          valign="vcenter", align="right"),

        # ── Variance colours ─────────────────────────────────────────
        "var_pos":      f(num_format="#,##0.00", border=1,
                          font_color=_GREEN_TEXT, bg_color=_GREEN_BG, valign="vcenter"),
        "var_neg":      f(num_format="#,##0.00", border=1,
                          font_color=_RED_TEXT, valign="vcenter"),
        "var_zero":     f(num_format="#,##0.00", border=1,
                          font_color=_GREY_TEXT, valign="vcenter"),
        "var_pct_pos":  f(num_format="(0.0%)", border=1,
                          font_color=_RED_TEXT, valign="vcenter", align="right"),
        "var_pct_neg":  f(num_format="(0.0%)", border=1,
                          font_color=_RED_TEXT, valign="vcenter", align="right"),
        "var_pct_zero": f(num_format="0.0%", border=1,
                          font_color=_GREY_TEXT, valign="vcenter", align="right"),
        "pct_pos_green":f(num_format="(0.0%)", border=1,
                          font_color=_GREEN_TEXT, bg_color=_GREEN_BG,
                          valign="vcenter", align="right"),

        # ── Totals row ───────────────────────────────────────────────
        "total_lbl":    f(bold=True, border=2, bg_color=_GREY_LIGHT, valign="vcenter"),
        "total_num":    f(bold=True, num_format="#,##0.00", border=2,
                          bg_color=_GREY_LIGHT, valign="vcenter"),

        # ── Exception severity labels ─────────────────────────────────
        "err_lbl":      f(bold=True, bg_color=_RED_BG,   font_color=_RED_TEXT,
                          border=1, valign="vcenter"),
        "err_num":      f(bg_color=_RED_BG,   num_format="#,##0.00",
                          border=1, valign="vcenter"),
        "err_int":      f(bg_color=_RED_BG,   num_format="#,##0",
                          border=1, valign="vcenter", align="center"),
        "warn_lbl":     f(bold=True, bg_color=_AMBER_BG, font_color=_AMBER_TEXT,
                          border=1, valign="vcenter"),
        "warn_num":     f(bg_color=_AMBER_BG, num_format="#,##0.00",
                          border=1, valign="vcenter"),
        "warn_int":     f(bg_color=_AMBER_BG, num_format="#,##0",
                          border=1, valign="vcenter", align="center"),
        "info_lbl":     f(bg_color=_INFO_BG, border=1, valign="vcenter"),
        "info_num":     f(bg_color=_INFO_BG, num_format="#,##0.00",
                          border=1, valign="vcenter"),
        "info_int":     f(bg_color=_INFO_BG, num_format="#,##0",
                          border=1, valign="vcenter", align="center"),

        # ── Row stripes ──────────────────────────────────────────────
        "stripe_odd":       f(bg_color=_GREY_LIGHT, border=1, valign="vcenter"),
        "stripe_odd_num":   f(bg_color=_GREY_LIGHT, num_format="#,##0.00",
                              border=1, valign="vcenter"),
        "stripe_odd_ctr":   f(bg_color=_GREY_LIGHT, border=1,
                              align="center", valign="vcenter"),
        "stripe_even":      f(bg_color=_WHITE, border=1, valign="vcenter"),
        "stripe_even_num":  f(bg_color=_WHITE, num_format="#,##0.00",
                              border=1, valign="vcenter"),
        "stripe_even_ctr":  f(bg_color=_WHITE, border=1,
                              align="center", valign="vcenter"),

        # ── Bridge ───────────────────────────────────────────────────
        "bridge_lbl":       f(border=1, valign="vcenter"),
        "bridge_pos":       f(num_format="+#,##0.00;-#,##0.00", border=1,
                              font_color=_GREEN_TEXT, valign="vcenter"),
        "bridge_neg":       f(num_format="+#,##0.00;-#,##0.00", border=1,
                              font_color=_RED_TEXT, valign="vcenter"),
        "bridge_running":   f(num_format="#,##0.00", border=1,
                              bg_color=_BLUE_LIGHT, valign="vcenter"),
        "bridge_open":      f(bold=True, num_format="#,##0.00", border=2,
                              bg_color=_NAVY, font_color=_WHITE, valign="vcenter"),
        "bridge_open_lbl":  f(bold=True, border=2,
                              bg_color=_NAVY, font_color=_WHITE, valign="vcenter"),
        "bridge_close":     f(bold=True, num_format="#,##0.00", border=2,
                              bg_color=_NAVY_DARK, font_color=_WHITE, valign="vcenter"),
        "bridge_close_lbl": f(bold=True, border=2,
                              bg_color=_NAVY_DARK, font_color=_WHITE, valign="vcenter"),

        # ── Notes ────────────────────────────────────────────────────
        "note_lbl":     f(bold=True, font_size=10, font_color=_NAVY),
        "note_text":    f(font_size=9, font_color="#374151", text_wrap=True,
                          valign="top"),

        # ── Misc ─────────────────────────────────────────────────────
        "generated":    f(font_color=_GREY_TEXT, font_size=9),
        "blank_navy":   f(bg_color=_NAVY),
        "ok_green":     f(bold=True, font_color=_GREEN_TEXT, border=1,
                          align="center", valign="vcenter"),
    }


# ════════════════════════════════════════════════════════════════════
# SHARED HELPERS
# ════════════════════════════════════════════════════════════════════

def _title_band(ws, fmt: dict, title: str, subtitle: str,
                cols: int = 8) -> int:
    ws.set_row(0, 36)
    ws.set_row(1, 16)
    ws.merge_range(0, 0, 0, cols - 1, title,    fmt["title_band"])
    ws.merge_range(1, 0, 1, cols - 1, subtitle, fmt["subtitle_band"])
    return 2


def _col_headers(ws, fmt: dict, headers: list[str],
                 row: int, widths: list[int]) -> None:
    ws.set_row(row, 20)
    for i, h in enumerate(headers):
        ws.write(row, i, h, fmt["col_hdr"])
        ws.set_column(i, i, widths[i] if i < len(widths) else 14)


def _var_fmt(fmt: dict, value: float):
    if value > 0:   return fmt["var_pos"]
    if value < 0:   return fmt["var_neg"]
    return fmt["var_zero"]


def _stripe_t(fmt: dict, i: int):
    return fmt["stripe_odd"]     if i % 2 == 0 else fmt["stripe_even"]


def _stripe_n(fmt: dict, i: int):
    return fmt["stripe_odd_num"] if i % 2 == 0 else fmt["stripe_even_num"]


def _stripe_c(fmt: dict, i: int):
    return fmt["stripe_odd_ctr"] if i % 2 == 0 else fmt["stripe_even_ctr"]


def _stamp(ws, fmt: dict, row: int, col: int = 0) -> None:
    ws.write(row, col,
             f"Generated: {datetime.now().strftime('%d %b %Y  %H:%M')}",
             fmt["generated"])


# ════════════════════════════════════════════════════════════════════
# PERIOD LABEL HELPERS
# ════════════════════════════════════════════════════════════════════

_MONTH_NAMES = [
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
_MONTH_SHORT = [
    "", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]


def _parse_period_labels(period_label: str) -> tuple[str, str, str, str]:
    """
    Returns (cur_long, prev_long, cur_short, prev_short).
    e.g. ("May 2026", "April 2026", "May", "Apr")
    """
    try:
        year  = int(period_label[:4])
        month = int(period_label[4:6])
        pm    = month - 1 if month > 1 else 12
        py    = year if month > 1 else year - 1
        return (
            f"{_MONTH_NAMES[month]} {year}",
            f"{_MONTH_NAMES[pm]} {py}",
            _MONTH_SHORT[month],
            _MONTH_SHORT[pm],
        )
    except Exception:
        return "Current Period", "Prior Period", "P2", "P1"


# ════════════════════════════════════════════════════════════════════
# SHEET 1 — SUMMARY  (matches reference workbook layout exactly)
# ════════════════════════════════════════════════════════════════════

def _sheet_summary(wb, fmt: dict, result: dict,
                   cur_long: str, prev_long: str,
                   cur_short: str, prev_short: str) -> None:
    ws = wb.add_worksheet("Summary")

    # Column widths  (A=label ~30, B-F data ~14 each, rest narrow)
    ws.set_column(0, 0, 30)
    ws.set_column(1, 5, 16)
    ws.set_column(6, 9, 14)

    counts     = result["counts"]
    totals     = result["totals"]
    exceptions = result.get("exceptions", pd.DataFrame())

    if exceptions.empty:
        n_errors = n_warnings = n_infos = 0
    else:
        n_errors   = int((exceptions["Severity"] == "ERROR").sum())
        n_warnings = int((exceptions["Severity"] == "WARNING").sum())
        n_infos    = int((exceptions["Severity"] == "INFO").sum())

    # ── Title band ───────────────────────────────────────────────────
    title = f"Payroll reconciliation  —  {cur_long} vs {prev_long}"
    r = _title_band(ws, fmt, title,
                    "Single SGD population (Singapore CPF).",
                    cols=8)
    r += 1   # blank spacer row

    # ── HEADCOUNT section ────────────────────────────────────────────
    ws.write(r, 0, "Headcount", fmt["section"])
    ws.write(r, 1, "", fmt["section"])
    ws.write(r, 2, "", fmt["section"])
    ws.write(r, 3, "", fmt["section"])
    ws.write(r, 4, "", fmt["section"])
    ws.write(r, 5, "", fmt["section"])
    r += 1

    # Column headers
    hc_headers = [
        f"Opening ({prev_short})", "New hires", "Leavers",
        "Closing (calc)", "Closing (reported)", "Tie-out",
    ]
    _col_headers(ws, fmt, hc_headers, r, [20, 14, 14, 16, 18, 12])
    r += 1

    opening   = counts["opening"]
    new_hires = counts["new"]
    leavers   = counts["leavers"]
    closing_c = opening + new_hires - leavers
    closing_r = counts["closing"]
    tie_out   = "OK" if closing_c == closing_r else "FAIL"
    tie_fmt   = fmt["ok_green"] if tie_out == "OK" else fmt["err_lbl"]

    ws.write(r, 0, opening,   fmt["integer"])
    ws.write(r, 1, new_hires, fmt["integer"])
    ws.write(r, 2, -leavers,  fmt["integer"])
    ws.write(r, 3, closing_c, fmt["integer"])
    ws.write(r, 4, closing_r, fmt["integer"])
    ws.write(r, 5, tie_out,   tie_fmt)
    r += 2   # data row + spacer

    # ── TOTALS section ────────────────────────────────────────────────
    ws.write(r, 0, "Totals (SGD)", fmt["section"])
    for c in range(1, 5):
        ws.write(r, c, "", fmt["section"])
    r += 1

    tot_headers = ["Metric", prev_short, cur_short, "Variance", "% change"]
    _col_headers(ws, fmt, tot_headers, r, [22, 16, 16, 16, 12])
    r += 1

    metric_order = [
        ("Gross wages",   "Gross wages"),
        ("Net wages",     "Net wages"),
        ("Employee CPF",  "Employee CPF"),
        ("Employer CPF",  "Employer CPF"),
    ]
    for i, (label, key) in enumerate(metric_order):
        if key not in totals:
            continue
        prior_v, curr_v = totals[key]
        variance  = curr_v - prior_v
        pct_chg   = (variance / prior_v) if prior_v else 0.0

        tf = _stripe_t(fmt, i)
        nf = _stripe_n(fmt, i)

        ws.write(r, 0, label,    tf)
        ws.write(r, 1, prior_v,  nf)
        ws.write(r, 2, curr_v,   nf)
        ws.write(r, 3, variance, _var_fmt(fmt, variance))

        # % change — reference shows negative in red parentheses
        if pct_chg < 0:
            ws.write(r, 4, pct_chg, fmt["var_pct_neg"])
        elif pct_chg > 0:
            ws.write(r, 4, pct_chg, fmt["pct_pos_green"])
        else:
            ws.write(r, 4, pct_chg, fmt["var_pct_zero"])
        r += 1
    r += 1   # spacer

    # ── EXCEPTIONS section ────────────────────────────────────────────
    ws.write(r, 0, "Exceptions", fmt["section"])
    ws.write(r, 1, "", fmt["section"])
    r += 1

    ws.write(r, 0, "Errors",   fmt["err_lbl"])
    ws.write(r, 1, n_errors,   fmt["err_int"])
    r += 1
    ws.write(r, 0, "Warnings", fmt["warn_lbl"])
    ws.write(r, 1, n_warnings, fmt["warn_int"])
    r += 1
    ws.write(r, 0, "Infos",    fmt["info_lbl"])
    ws.write(r, 1, n_infos,    fmt["info_int"])
    r += 2   # spacer

    # ── NOTES section ─────────────────────────────────────────────────
    ws.write(r, 0, "Notes / data-quality observations", fmt["note_lbl"])
    r += 1

    notes = [
        (
            "Employee IDs are stored as text in the prior period (e.g. 000045) "
            "but as numbers in the current period (45). "
            "Normalised before matching — without this, all continuing staff "
            "would falsely read as both new hires and leavers."
        ),
        (
            "Pay-element columns may differ between months. "
            "Any columns unique to one period are reconciled on their union set."
        ),
        (
            "Standard working days for the month are detected from the data; "
            "proration is checked both against the system's working-day field "
            "and independently from hire/termination dates (hire date counted inclusively)."
        ),
        (
            "CPF validated against current rules from the data: "
            "$8,000 Ordinary Wage ceiling, contribution = rate × capped wages (round-half-up), "
            "and OW/AW employee, employer and total components tie. "
            "Non-CPF (foreign pass) staff excluded."
        ),
        (
            "Not yet validated — needs more data: correct CPF rate for each person's "
            "age band and residency (needs date of birth + citizenship/PR status), "
            "and the Additional Wage annual ceiling / CPF annual limit "
            "(needs year-to-date CPF wages)."
        ),
    ]

    for note in notes:
        ws.set_row(r, 42)
        ws.merge_range(r, 0, r, 6, f"• {note}", fmt["note_text"])
        r += 1

    r += 1
    _stamp(ws, fmt, r)


# ════════════════════════════════════════════════════════════════════
# SHEET 2 — VARIANCE BRIDGE
# ════════════════════════════════════════════════════════════════════

def _sheet_variance_bridge(wb, fmt: dict, result: dict,
                           cur_long: str, prev_long: str,
                           cur_short: str, prev_short: str) -> None:
    ws = wb.add_worksheet("Variance Bridge")
    ws.set_column(0, 0, 50)
    ws.set_column(1, 1, 18)
    ws.set_column(2, 2, 18)
    ws.freeze_panes(4, 0)

    title = f"Variance bridge — gross wages (SGD)"
    r = _title_band(ws, fmt, title,
                    f"Gross pay movement  ·  {prev_long}  →  {cur_long}",
                    cols=3)

    _col_headers(ws, fmt, ["Step", "Amount", "Running total"],
                 r, [50, 18, 18])
    r += 1

    bridge  = result["bridge"]
    running = 0.0

    for i, (label, amount) in enumerate(bridge):
        is_first = i == 0
        is_last  = i == len(bridge) - 1

        if is_first:
            running = amount
            ws.write(r, 0, label,   fmt["bridge_open_lbl"])
            ws.write(r, 1, amount,  fmt["bridge_open"])
            ws.write(r, 2, running, fmt["bridge_open"])
        elif is_last:
            running += amount
            ws.write(r, 0, label,   fmt["bridge_close_lbl"])
            ws.write(r, 1, amount,  fmt["bridge_close"])
            ws.write(r, 2, running, fmt["bridge_close"])
        else:
            running += amount
            lf = _stripe_t(fmt, i)
            af = fmt["bridge_pos"] if amount >= 0 else fmt["bridge_neg"]
            ws.write(r, 0, label,   lf)
            ws.write(r, 1, amount,  af)
            ws.write(r, 2, running, fmt["bridge_running"])
        r += 1

    # Reference shows reconciliation check rows below the bridge
    r += 1
    ws.write(r, 0, "Bridge result",         fmt["text"])
    ws.write(r, 2, running,                 fmt["bridge_running"])
    r += 1
    cur_gross = result["totals"]["Gross wages"][1]
    ws.write(r, 0, f"Reported current gross ({cur_short})", fmt["text"])
    ws.write(r, 2, cur_gross, fmt["bridge_running"])
    r += 1
    diff = cur_gross - running
    ws.write(r, 0, "Unexplained difference", fmt["text_bold"])
    ws.write(r, 2, diff,
             fmt["var_pos"] if diff > 0 else (fmt["var_neg"] if diff < 0
                                              else fmt["var_zero"]))
    r += 2
    _stamp(ws, fmt, r)


# ════════════════════════════════════════════════════════════════════
# SHEET 3 — EXCEPTIONS
# ════════════════════════════════════════════════════════════════════

def _sheet_exceptions(wb, fmt: dict, result: dict) -> None:
    ws  = wb.add_worksheet("Exceptions")
    exc = result.get("exceptions", pd.DataFrame())

    ws.set_column(0, 0, 22)   # Group
    ws.set_column(1, 1, 10)   # Severity
    ws.set_column(2, 2, 26)   # Check
    ws.set_column(3, 3, 12)   # Emp No
    ws.set_column(4, 4, 28)   # Name
    ws.set_column(5, 5, 60)   # Detail
    ws.set_column(6, 6, 14)   # Impact
    ws.freeze_panes(4, 0)

    r = _title_band(ws, fmt,
                    "Exceptions — system output validation",
                    "All reconciliation exceptions · sorted by severity",
                    cols=7)

    _col_headers(ws, fmt,
                 ["Group", "Severity", "Check", "Emp No", "Name",
                  "Detail", "Impact (SGD)"],
                 r, [22, 10, 26, 12, 28, 60, 14])
    r += 1
    ws.autofilter(r - 1, 0, r - 1, 6)

    if exc.empty:
        ws.merge_range(r, 0, r, 6,
                       "✅  No exceptions recorded for this period.",
                       fmt["text"])
        return

    # Derive group from check name
    def _group(check: str) -> str:
        c = check.lower()
        if "gross" in c or "net" in c:
            return "Calculation consistency"
        if "cpf" in c:
            return "CPF compliance"
        if "payout" in c or "treasury" in c:
            return "Treasury"
        if "proration" in c or "working day" in c:
            return "Proration"
        return "Review / data quality"

    for _, row in exc.iterrows():
        sev = row["Severity"]
        if sev == "ERROR":
            tf, nf = fmt["err_lbl"],  fmt["err_num"]
        elif sev == "WARNING":
            tf, nf = fmt["warn_lbl"], fmt["warn_num"]
        else:
            tf, nf = fmt["info_lbl"], fmt["info_num"]

        ws.write(r, 0, _group(row["Check"]), tf)
        ws.write(r, 1, sev,           tf)
        ws.write(r, 2, row["Check"],  tf)
        ws.write(r, 3, row["Emp No"], tf)
        ws.write(r, 4, row["Name"],   tf)
        ws.write(r, 5, row["Detail"], tf)
        ws.write(r, 6, row["Impact"], nf)
        r += 1

    r += 1
    _stamp(ws, fmt, r)


# ════════════════════════════════════════════════════════════════════
# SHEET 4 — EMPLOYEE DETAIL
# ════════════════════════════════════════════════════════════════════

def _sheet_employee_detail(wb, fmt: dict, result: dict,
                           cur_short: str, prev_short: str) -> None:
    ws     = wb.add_worksheet("Employee Detail")
    detail = result.get("detail", pd.DataFrame())

    ws.set_column(0, 0, 12)   # Emp No
    ws.set_column(1, 1, 30)   # Name
    ws.set_column(2, 2, 12)   # Company
    ws.set_column(3, 3, 12)   # Status
    ws.set_column(4, 4, 14)   # Gross P1
    ws.set_column(5, 5, 14)   # Gross P2
    ws.set_column(6, 6, 14)   # Δ Gross
    ws.set_column(7, 7, 14)   # Net P1
    ws.set_column(8, 8, 14)   # Net P2
    ws.set_column(9, 9, 14)   # Rate P1
    ws.set_column(10, 10, 14) # Rate P2
    ws.set_column(11, 11, 14) # Δ Rate
    ws.set_column(12, 12, 14) # Work days
    ws.freeze_panes(4, 4)

    r = _title_band(ws, fmt,
                    f"Employee detail — {prev_short} vs {cur_short}",
                    "Per-employee comparison across both periods",
                    cols=13)

    headers = [
        "Emp No", "Name", "Company", "Status",
        f"Gross {prev_short}", f"Gross {cur_short}", "Δ Gross",
        f"Net {prev_short}", f"Net {cur_short}",
        f"Rate {prev_short}", f"Rate {cur_short}", "Δ Rate",
        f"Work days {cur_short}",
    ]
    _col_headers(ws, fmt, headers,
                 r, [12, 30, 12, 12, 14, 14, 14, 14, 14, 14, 14, 14, 14])
    r += 1
    ws.autofilter(r - 1, 0, r - 1, 12)

    if detail.empty:
        ws.merge_range(r, 0, r, 12,
                       "No employee detail available.", fmt["text"])
        return

    gross_p1_total = gross_p2_total = 0.0
    net_p1_total   = net_p2_total   = 0.0

    for i, (_, row) in enumerate(detail.iterrows()):
        tf = _stripe_t(fmt, i)
        nf = _stripe_n(fmt, i)
        cf = _stripe_c(fmt, i)

        g1 = float(row.get("Gross P1", 0) or 0)
        g2 = float(row.get("Gross P2", 0) or 0)
        n1 = float(row.get("Net P1",   0) or 0)
        n2 = float(row.get("Net P2",   0) or 0)
        r1 = float(row.get("Rate P1",  0) or 0)
        r2 = float(row.get("Rate P2",  0) or 0)
        wd = float(row.get("Work days P2", 0) or 0)
        dg = g2 - g1
        dr = r2 - r1

        gross_p1_total += g1
        gross_p2_total += g2
        net_p1_total   += n1
        net_p2_total   += n2

        ws.write(r, 0,  str(row.get("Emp No",  "")),   tf)
        ws.write(r, 1,  str(row.get("Name",    "")),   tf)
        ws.write(r, 2,  str(row.get("Company", "")),   cf)
        ws.write(r, 3,  str(row.get("Status",  "")),   cf)
        ws.write(r, 4,  g1,  nf)
        ws.write(r, 5,  g2,  nf)
        ws.write(r, 6,  dg,  _var_fmt(fmt, dg))
        ws.write(r, 7,  n1,  nf)
        ws.write(r, 8,  n2,  nf)
        ws.write(r, 9,  r1,  nf)
        ws.write(r, 10, r2,  nf)
        ws.write(r, 11, dr,  _var_fmt(fmt, dr))
        ws.write(r, 12, wd,  cf)
        r += 1

    # Totals row (matches reference — TOTAL label in Status col)
    ws.write(r, 0, "",                   fmt["total_lbl"])
    ws.write(r, 1, "",                   fmt["total_lbl"])
    ws.write(r, 2, "",                   fmt["total_lbl"])
    ws.write(r, 3, "TOTAL",              fmt["total_lbl"])
    ws.write(r, 4, gross_p1_total,       fmt["total_num"])
    ws.write(r, 5, gross_p2_total,       fmt["total_num"])
    ws.write(r, 6, "",                   fmt["total_lbl"])
    ws.write(r, 7, net_p1_total,         fmt["total_num"])
    ws.write(r, 8, net_p2_total,         fmt["total_num"])
    ws.write(r, 9, "",                   fmt["total_lbl"])
    ws.write(r, 10,"",                   fmt["total_lbl"])
    ws.write(r, 11,"",                   fmt["total_lbl"])
    ws.write(r, 12,"",                   fmt["total_lbl"])
    r += 2
    _stamp(ws, fmt, r)


# ════════════════════════════════════════════════════════════════════
# SUPPORTING SHEET — generic exception filter
# ════════════════════════════════════════════════════════════════════

def _sheet_exc_filtered(wb, fmt: dict, result: dict,
                        sheet_name: str, title: str, subtitle: str,
                        prefixes: list[str]) -> None:
    ws  = wb.add_worksheet(sheet_name)
    exc = result.get("exceptions", pd.DataFrame())
    if not exc.empty:
        exc = exc[exc["Check"].apply(
            lambda c: any(c.startswith(p) for p in prefixes)
        )]

    ws.set_column(0, 0, 10)
    ws.set_column(1, 1, 26)
    ws.set_column(2, 2, 14)
    ws.set_column(3, 3, 28)
    ws.set_column(4, 4, 60)
    ws.set_column(5, 5, 16)
    ws.freeze_panes(4, 0)

    r = _title_band(ws, fmt, title, subtitle, cols=6)
    _col_headers(ws, fmt,
                 ["Severity", "Check", "Emp No", "Name", "Detail", "Impact (SGD)"],
                 r, [10, 26, 14, 28, 60, 16])
    r += 1
    ws.autofilter(r - 1, 0, r - 1, 5)

    if exc.empty:
        ws.merge_range(r, 0, r, 5,
                       "✅  No exceptions found.", fmt["text"])
        return

    for _, row in exc.iterrows():
        sev = row["Severity"]
        tf  = fmt["err_lbl"]  if sev == "ERROR"   else (
              fmt["warn_lbl"] if sev == "WARNING"  else fmt["info_lbl"])
        nf  = fmt["err_num"]  if sev == "ERROR"   else (
              fmt["warn_num"] if sev == "WARNING"  else fmt["info_num"])
        ws.write(r, 0, sev,           tf)
        ws.write(r, 1, row["Check"],  tf)
        ws.write(r, 2, row["Emp No"], tf)
        ws.write(r, 3, row["Name"],   tf)
        ws.write(r, 4, row["Detail"], tf)
        ws.write(r, 5, row["Impact"], nf)
        r += 1

    r += 1
    _stamp(ws, fmt, r)


# ════════════════════════════════════════════════════════════════════
# SUPPORTING SHEET — CONTROL TOTALS
# ════════════════════════════════════════════════════════════════════

def _sheet_control_totals(wb, fmt: dict, result: dict,
                          cur_short: str, prev_short: str) -> None:
    ws = wb.add_worksheet("Control Totals")
    ws.set_column(0, 0, 28)
    ws.set_column(1, 3, 18)
    ws.freeze_panes(4, 0)

    r = _title_band(ws, fmt,
                    "Control Totals",
                    f"High-level control verification  ·  {prev_short} vs {cur_short}",
                    cols=4)

    _col_headers(ws, fmt,
                 ["Item", f"Prior ({prev_short})", f"Current ({cur_short})",
                  "Variance"],
                 r, [28, 18, 18, 18])
    r += 1

    counts = result["counts"]
    totals = result["totals"]

    hc_var = counts["closing"] - counts["opening"]
    ws.write(r, 0, "Employee Count",       fmt["text_bold"])
    ws.write(r, 1, counts["opening"],      fmt["integer"])
    ws.write(r, 2, counts["closing"],      fmt["integer"])
    ws.write(r, 3, hc_var,                _var_fmt(fmt, hc_var))
    r += 1

    for i, (name, (prior_v, curr_v)) in enumerate(totals.items()):
        delta = curr_v - prior_v
        ws.write(r, 0, name,    _stripe_t(fmt, i + 1))
        ws.write(r, 1, prior_v, _stripe_n(fmt, i + 1))
        ws.write(r, 2, curr_v,  _stripe_n(fmt, i + 1))
        ws.write(r, 3, delta,   _var_fmt(fmt, delta))
        r += 1

    r += 1
    _stamp(ws, fmt, r)


# ════════════════════════════════════════════════════════════════════
# PUBLIC API
# ════════════════════════════════════════════════════════════════════

def generate_export(
    reconciliation_result: dict,
    period_label: str = "",
    country_code: str = "SG",
) -> tuple[bytes, str]:
    """
    Generate the professional 7-sheet payroll reconciliation workbook.

    Parameters
    ----------
    reconciliation_result : dict from PayrollReconciliationEngine.run()
    period_label          : e.g. "202505" — used for month labels and filename.
    country_code          : "SG" | "ID"

    Returns
    -------
    (export_bytes, export_filename)
    Compatible with the platform Export Runtime.
    """
    cur_long, prev_long, cur_short, prev_short = _parse_period_labels(period_label)

    output = io.BytesIO()
    wb     = xlsxwriter.Workbook(output, {"in_memory": True})
    fmt    = _add_formats(wb)

    # ── Main report sheets ───────────────────────────────────────────
    _sheet_summary(
        wb, fmt, reconciliation_result,
        cur_long, prev_long, cur_short, prev_short)                      # Sheet 1

    _sheet_variance_bridge(
        wb, fmt, reconciliation_result,
        cur_long, prev_long, cur_short, prev_short)                      # Sheet 2

    _sheet_exceptions(
        wb, fmt, reconciliation_result)                                   # Sheet 3

    _sheet_employee_detail(
        wb, fmt, reconciliation_result, cur_short, prev_short)           # Sheet 4

    # ── Supporting / audit sheets ────────────────────────────────────
    _sheet_exc_filtered(                                                  # Sheet 5
        wb, fmt, reconciliation_result,
        "CPF Audit", "CPF Audit",
        "CPF Compliance Findings  ·  Singapore",
        ["CPF"])

    _sheet_exc_filtered(                                                  # Sheet 6
        wb, fmt, reconciliation_result,
        "Treasury Audit", "Treasury Audit",
        "Bank & Cheque Payout Split Verification",
        ["Payout"])

    _sheet_control_totals(
        wb, fmt, reconciliation_result, cur_short, prev_short)           # Sheet 7

    wb.close()
    export_bytes = output.getvalue()

    datestamp       = datetime.now().strftime("%Y%m%d")
    period_suffix   = f"_{period_label}" if period_label else ""
    export_filename = (
        f"Payroll_Reconciliation_{country_code}{period_suffix}_{datestamp}.xlsx"
    )

    append_audit_event(
        "EXPORT_GENERATED",
        f"{export_filename} · 7 sheets · {len(export_bytes):,} bytes",
        "INFO",
    )

    return export_bytes, export_filename