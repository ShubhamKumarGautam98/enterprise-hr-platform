"""
core/business_logic/mpc_headcount/constants.py
────────────────────────────────────────────────
Static configuration, column alias maps, and Excel styling constants
for the MPC Head Count Runtime.

All magic strings and alias lists are centralised here.
Business logic modules import from this file — never hardcode.
"""

from __future__ import annotations

# ── Column alias detection map ─────────────────────────────────────────────────
# Maps a canonical field key → list of known column name variants (case-insensitive).
COLUMN_ALIASES: dict[str, list[str]] = {
    # PRIMARY row hierarchy field — used directly, never reconstructed
    "cost_allocation_cost_center": [
        "cost allocation cost center",
        "cost allocation - cost center",
        "cost alloc cost center",
        "allocation cost center",
        "cost allocation costcenter",
        "costallocationcostcenter",
        "cost center allocation",
        "alloc cost center",
    ],
    "company": [
        "company",
        "company name",
        "company desc",
        "companydesc",
        "legal entity",
        "legal entity name",
        "entity",
        "employer",
        "organisation",
        "organization",
        "org name",
        "business entity",
    ],
    "allocation_value": [
        # MPC-specific aliases — checked first to avoid fallback to 1.0 FTE
        "percentage",
        "fte adjusted percentage",
        # Generic aliases
        "allocation value",
        "allocation",
        "allocation %",
        "allocation pct",
        "allocation percentage",
        "alloc",
        "alloc %",
        "alloc pct",
        "fte",
        "fte value",
        "fte allocation",
        "fte %",
        "weighted allocation",
        "headcount",
        "head count",
        "hc",
        "value",
        "amount",
        "weighted",
    ],
    "employee_id": [
        "employee id",
        "emp id",
        "emp no",
        "employee no",
        "employee number",
        "empno",
        "empid",
        "id",
        "worker id",
        "personnel number",
        "person id",
    ],
}

# ── Header scan settings ───────────────────────────────────────────────────────
MAX_HEADER_SCAN_ROWS: int = 12

# ── Excel workbook settings ────────────────────────────────────────────────────
EXCEL_SHEET_NAME: str = "Head Count Matrix"

EXCEL_FONTS = {
    "header": {"name": "Calibri", "size": 10, "bold": True,  "color": "1F4E78"},
    "body":   {"name": "Calibri", "size": 10, "bold": False, "color": "333333"},
    "total":  {"name": "Calibri", "size": 10, "bold": True,  "color": "1F4E78"},
}

EXCEL_FILLS = {
    "header": "DDEBF7",
    "alt_row": "F3F6FA",
    "total":   "D6E4F7",
}

EXCEL_COLUMN_WIDTHS = {
    "row_label": 52,   # Column A — Cost Allocation Cost Center
    "data_col":  22,   # All other columns
}

# ── Sentinel values ────────────────────────────────────────────────────────────
GRAND_TOTAL_LABEL: str = "Grand Total"
FALLBACK_ALLOCATION_VALUE: float = 1.0
ALLOCATION_ROUND_PRECISION: int = 2