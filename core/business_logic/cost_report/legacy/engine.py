"""
Cost Report Module – Engine
Enterprise workflow orchestration. Coordinates uploads, adapters, processing,
state management, and export preparation. No business logic lives here.
"""

import time
from typing import Callable

import pandas as pd
import streamlit as st

from . import state as S
from .config import DEFAULT_COMPONENTS
from .processor_adapter import (
    get_accrual_formulas,
    get_report_types,
    load_mpc,
    load_payroll_frames,
    load_pivot,
    run_compute_accruals,
    run_process_period,
)
from .validators import (
    validate_mpc_df,
    validate_payroll_frames,
    validate_pivot_df,
    validate_upload_set,
)


def apply_overrides(df: pd.DataFrame, company: str, overrides: list = None) -> pd.DataFrame:
    """
    Apply manual CC overrides to a company's cost DataFrame.
    Logic preserved exactly from the original app.py _apply_overrides().
    """
    if overrides is None:
        overrides = S.get_overrides()
    df = df.copy()
    co_overrides = [o for o in overrides if o["company"] == company]
    if not co_overrides:
        return df

    num_cols = [c for c in df.columns
                if c not in ("Cost Center Code", "Cost Center Description",
                              "Head Count", "Grand Total", "Remarks")]

    for ov in co_overrides:
        src      = ov["source_cc"].strip()
        tgt      = ov["target_cc"].strip()
        tgt_desc = ov.get("target_desc", f"Manual Override → {tgt}")
        pct      = float(ov.get("pct", 100)) / 100
        comp     = ov.get("component", "ALL")
        note     = ov.get("note", "Manual CC Override")

        src_mask = df["Cost Center Code"].astype(str).str.strip() == src
        if not src_mask.any():
            continue

        move_cols = num_cols if comp == "ALL" else ([comp] if comp in num_cols else [])
        for col in move_cols:
            move_amt = (df.loc[src_mask, col] * pct).values[0]
            df.loc[src_mask, col] -= move_amt
            tgt_mask = df["Cost Center Code"].astype(str).str.strip() == tgt
            if tgt_mask.any():
                df.loc[tgt_mask, col] += move_amt
            else:
                new_row = {c: 0 for c in df.columns}
                new_row["Cost Center Code"]        = tgt
                new_row["Cost Center Description"] = tgt_desc
                new_row["Head Count"]              = 0
                new_row[col]                       = move_amt
                new_row["Remarks"]                 = note
                df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)

        df.loc[src_mask, "Remarks"] = (
            df.loc[src_mask, "Remarks"].fillna("") + f"; Manual Override → {tgt}"
        ).str.lstrip("; ")

        df["Grand Total"] = df[num_cols].sum(axis=1).round(2)

    return df


def run_processing(
    pay_files,
    pivot_file,
    mpc_file,
    pay_header_row: int,
    payroll_components: list,
    net_pay_col: str,
    report_type: str,
    progress_callback: Callable = None,
) -> bool:
    """
    Full processing pipeline:
      1. Validate uploads
      2. Load all three sources
      3. Process each period via processor adapter
      4. Store results in session state

    Returns True on success, False on failure.
    Displays st.error() on failure — caller need not re-raise.
    """
    # ── Validate uploads ───────────────────────────────────────────────────
    uv = validate_upload_set(pay_files, pivot_file, mpc_file)
    if not uv.ok:
        for e in uv.errors:
            st.error(e)
        return False

    try:
        t0 = time.time()

        # ── Load MPC ───────────────────────────────────────────────────────
        if progress_callback:
            progress_callback(0.05, "📂 Loading MPC file…")
        mpc_raw = load_mpc(mpc_file)
        mv = validate_mpc_df(mpc_raw)
        if not mv.ok:
            for e in mv.errors:
                st.error(e)
            return False

        # ── Load Pivot ─────────────────────────────────────────────────────
        if progress_callback:
            progress_callback(0.15, "📂 Loading Pivot file…")
        pivot_raw = load_pivot(pivot_file)
        piv = validate_pivot_df(pivot_raw)
        if not piv.ok:
            for e in piv.errors:
                st.error(e)
            return False

        # ── Load Payroll ───────────────────────────────────────────────────
        if progress_callback:
            progress_callback(0.25, "📂 Loading Payroll file(s)…")
        frames = load_payroll_frames(pay_files, pay_header_row)
        fv = validate_payroll_frames(frames)
        if not fv.ok:
            for e in fv.errors:
                st.error(e)
            return False

        all_pay = pd.concat(frames, ignore_index=True).drop_duplicates()
        periods = sorted(all_pay["PERIOD"].dropna().unique())

        # ── Process each period ────────────────────────────────────────────
        all_results = {}
        n = len(periods)
        for i, period in enumerate(periods):
            pct = 0.30 + (0.65 * (i / max(n, 1)))
            if progress_callback:
                progress_callback(pct, f"⚙️ Processing period {period} ({i+1}/{n})…")

            period_pay = all_pay[all_pay["PERIOD"] == period].copy()
            result = run_process_period(
                pay_df=period_pay,
                pivot_df=pivot_raw,
                mpc_df=mpc_raw,
                payroll_components=payroll_components,
                net_pay_col=net_pay_col,
                report_type=report_type,
            )
            all_results[period] = result

        if progress_callback:
            progress_callback(1.0, f"✅ Done in {time.time()-t0:.1f}s")

        S.set_results(all_results, periods, net_pay_col, report_type, all_pay, mpc_raw)
        return True

    except Exception as exc:
        st.error(f"Processing failed: {exc}")
        st.exception(exc)
        return False


def get_display_df(period, selected_co: str) -> pd.DataFrame:
    """Return the display DataFrame for a given company/period, with overrides applied."""
    results = S.get_results()
    result  = results[period]
    overrides = S.get_overrides()

    if selected_co == "All Companies":
        return result["grand_summary"]
    raw_df = result["company_data"][selected_co]
    return apply_overrides(raw_df, selected_co, overrides)


def get_accrual_df(period, selected_co: str, all_pay: pd.DataFrame, mpc_raw: pd.DataFrame,
                   report_type: str) -> pd.DataFrame:
    """Compute and return per-employee accruals for the given period/company."""
    period_pay = all_pay[all_pay["PERIOD"] == period].copy()
    period_pay["_ID"] = period_pay["EMP NO"].apply(
        lambda v: str(v).strip().zfill(6)
        if str(v).strip().isdigit() else str(v).strip()
        if str(v).strip() not in ("", "nan") else str(v)
    )
    acc_df = run_compute_accruals(period_pay, mpc_raw, str(period), report_type)
    if selected_co != "All Companies" and not acc_df.empty:
        acc_df = acc_df[acc_df["Company"] == selected_co]
    return acc_df
