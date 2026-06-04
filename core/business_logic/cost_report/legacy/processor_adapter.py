"""
Cost Report Module – Processor Adapter
Wraps processor.py safely. DO NOT modify processor.py logic.
All processing is delegated to the original engine unchanged.
"""

import pandas as pd

from .processor import process_period, ACCRUAL_FORMULAS, REPORT_TYPES, compute_accruals


def load_payroll_frames(pay_files, pay_header_row: int) -> list[pd.DataFrame]:
    """
    Read all payroll sheets from uploaded files.
    Mirrors the exact loading logic from the original app.py.

    pay_header_row must be 6 (legacy-approved value) — the payroll workbook
    has a 5-row header block before the data header row.

    Column detection is normalised (strip + upper) so that minor whitespace or
    casing variants of 'EMP NO' are correctly accepted.
    """
    print(f"[COST REPORT] HEADER ROW = {pay_header_row}")
    frames = []
    for f in pay_files:
        xl = pd.ExcelFile(f)
        for sheet in xl.sheet_names:
            print(f"[COST REPORT] SHEET = {sheet}")
            try:
                df = pd.read_excel(f, sheet_name=sheet, header=pay_header_row - 1)
                df = df.dropna(how="all")
                print(f"[COST REPORT] SHAPE = {df.shape}")
                print(f"[COST REPORT] COLUMNS = {list(df.columns)}")

                # Normalised column detection — handles whitespace / casing variants
                normalized_cols = {
                    str(col).strip().upper(): col
                    for col in df.columns
                }

                if "EMP NO" not in normalized_cols:
                    print(f"[COST REPORT] SHEET REJECTED — EMP NO not found in {list(normalized_cols.keys())[:10]}")
                    continue

                # Rename any variant back to the canonical 'EMP NO'
                emp_no_actual = normalized_cols["EMP NO"]
                if emp_no_actual != "EMP NO":
                    df = df.rename(columns={emp_no_actual: "EMP NO"})

                if "PERIOD" not in df.columns:
                    df["PERIOD"] = sheet
                frames.append(df)
                print(f"[COST REPORT] SHEET ACCEPTED — {len(df):,} rows")
            except Exception as exc:
                print(f"[COST REPORT] SHEET ERROR — {sheet}: {exc}")
    print(f"[COST REPORT] TOTAL FRAMES LOADED = {len(frames)}")
    return frames


def load_mpc(mpc_file) -> pd.DataFrame:
    """Load MPC file exactly as in the original app."""
    return pd.read_excel(mpc_file, sheet_name=0, header=1)


def load_pivot(pivot_file) -> pd.DataFrame:
    """Load Pivot file exactly as in the original app."""
    return pd.read_excel(pivot_file, sheet_name="Data", header=1)


def run_process_period(
    pay_df: pd.DataFrame,
    pivot_df: pd.DataFrame,
    mpc_df: pd.DataFrame,
    payroll_components: list,
    net_pay_col: str = "NETT WAGES",
    report_type: str = "Full Month",
    prior_pay_df: pd.DataFrame = None,
) -> dict:
    """
    Delegate to the original process_period() engine.
    Parameters and return value are identical to processor.process_period().
    """
    
    result = process_period(
    pay_df=pay_df,
    pivot_df=pivot_df,
    mpc_df=mpc_df,
    payroll_components=payroll_components,
    net_pay_col=net_pay_col,
    report_type=report_type,
    prior_pay_df=prior_pay_df,
)

    print("\n========== PROCESS PERIOD DEBUG ==========")

    gs = result.get("grand_summary")

    if gs is not None:
        print("GRAND SUMMARY SHAPE:", gs.shape)

        if "Grand Total" in gs.columns:
            print("GRAND TOTAL SUM:", gs["Grand Total"].sum())

    print("=========================================\n")

    return result


def run_compute_accruals(
    pay_df: pd.DataFrame,
    mpc_df: pd.DataFrame,
    period: str,
    report_type: str = "Full Month",
) -> pd.DataFrame:
    """Delegate to compute_accruals() unchanged."""
    return compute_accruals(pay_df, mpc_df, period, report_type)


def get_accrual_formulas() -> dict:
    return ACCRUAL_FORMULAS


def get_report_types() -> dict:
    return REPORT_TYPES