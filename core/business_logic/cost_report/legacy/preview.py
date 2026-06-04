"""
Cost Report Module – Preview
Matrix previews, summary previews, flag previews, and accrual previews.
Presentation wrappers only — no processing logic.
"""

import pandas as pd
import streamlit as st

from .reporter_adapter import get_bonus_components
from .styles import banner
from .utils import fmt_currency, safe_sum, style_cost_df, style_recon_df


# ── Cost Matrix ────────────────────────────────────────────────────────────────

def render_matrix_preview(display_df: pd.DataFrame, selected_co: str,
                           meta_hc: int, meta_cc_hc: float):
    """Render the main cost allocation matrix table."""
    st.markdown(f"##### Cost Report — {selected_co}")
    st.caption(
        f"True HC (unique payroll employees): **{meta_hc}** | "
        f"CC HC (sum of MPC allocation %): **{meta_cc_hc:.4f}** | "
        f"🟡 Highlighted = Leaver/Missing in MPC | 🟣 Purple = Manual Override"
    )
    st.dataframe(
        style_cost_df(display_df),
        use_container_width=True,
        height=min(650, 70 + len(display_df) * 35),
        hide_index=True,
    )


# ── Reconciliation ─────────────────────────────────────────────────────────────

def render_recon_preview(nett_recon: pd.DataFrame, selected_co: str):
    """Render NETT WAGES reconciliation table."""
    if selected_co == "All Companies":
        nr_show = nett_recon
    else:
        nr_show = nett_recon[nett_recon["Company"].isin([selected_co, "** TOTAL **"])]

    st.dataframe(style_recon_df(nr_show), use_container_width=True, hide_index=True)

    total_diff = nett_recon[nett_recon["Company"] == "** TOTAL **"]["Difference"].values
    if len(total_diff) > 0 and abs(float(total_diff[0])) < 0.01:
        banner("✅ <b>NETT WAGES fully reconciled.</b> The cost report preserves 100% of payroll net pay.", "ok")
    else:
        banner("❌ NETT WAGES mismatch — review the reconciliation table above.", "err")
    st.caption("🟢 Matched | 🟡 Rounding diff (<0.01) | 🔴 Mismatch")


# ── Payroll Report ─────────────────────────────────────────────────────────────

def render_payroll_report(pay_report: pd.DataFrame, selected_co: str):
    """Render employees missing from MPC."""
    pr_show = (pay_report[pay_report["Company"] == selected_co]
               if selected_co != "All Companies" and not pay_report.empty
               else pay_report)

    if pr_show.empty:
        banner("✅ No employees missing from MPC.", "ok")
        return

    for _, row in pr_show.iterrows():
        kind = "flag" if row["Remark"] == "Missing in MPC" else "err"
        banner(
            f"⚠️ <b>{row['Employee ID']}</b> – {row['Employee Name']} ({row['Company']}) — "
            f"<b>{row['Remark']}</b> | CC: {row['Cost Centre']}",
            kind,
        )
    st.dataframe(pr_show, use_container_width=True, hide_index=True)


# ── Flag Report ────────────────────────────────────────────────────────────────

def render_flag_report(flag_df: pd.DataFrame, selected_co: str):
    """Render CC mismatch and missing-employee flags."""
    fl_show = (flag_df[flag_df["Company"] == selected_co]
               if selected_co != "All Companies" and not flag_df.empty
               else flag_df)

    if fl_show.empty:
        banner("✅ No flags for this selection.", "ok")
        return

    for ftype in fl_show["Flag Type"].unique():
        grp  = fl_show[fl_show["Flag Type"] == ftype]
        kind = ("err"  if "Payroll"      in ftype else
                "flag" if "Pivot vs MPC" in ftype else "info")
        with st.expander(f"{ftype}  ({len(grp)})", expanded=True):
            for _, row in grp.iterrows():
                banner(
                    f"🚩 <b>{row['Employee ID']}</b> – {row['Employee Name']} ({row['Company']})<br>"
                    f"{row['Issue']}",
                    kind,
                )
            st.dataframe(grp, use_container_width=True, hide_index=True)


# ── Profit & Bonus ─────────────────────────────────────────────────────────────

def render_bonus_preview(display_df: pd.DataFrame, selected_co: str):
    """Render the Profit/Bonus breakdown tab."""
    bonus_components = get_bonus_components()
    b_cols = [c for c in bonus_components if c in display_df.columns]

    if not b_cols:
        st.info("No bonus/profit components found in this period.")
        return

    bonus_df = display_df.copy()
    bonus_df["Bonus Grand Total"] = bonus_df[b_cols].sum(axis=1)
    bonus_show = bonus_df[bonus_df["Bonus Grand Total"] != 0][
        ["Cost Center Code", "Cost Center Description", "Head Count"]
        + b_cols + ["Bonus Grand Total", "Remarks"]
    ]

    banner(
        "📋 <b>Compliance Note:</b> Bonus and profit-sharing payments are subject to CPF "
        "contributions where applicable. AWS is payable once per calendar year. "
        "Commission and incentive payments follow contractual agreements and must be "
        "reported under IR8A. Approve before disbursement.",
        "flag",
    )

    fmt = {c: "{:,.2f}" for c in b_cols + ["Bonus Grand Total"]}
    if "Head Count" in bonus_show.columns:
        fmt["Head Count"] = "{:.4f}"
    st.dataframe(bonus_show.style.format(fmt), use_container_width=True, hide_index=True)
    st.info(
        f"**Total Bonus Grand Total for {selected_co}:** "
        f"**{bonus_show['Bonus Grand Total'].sum():,.2f}**"
    )


# ── Accruals ───────────────────────────────────────────────────────────────────

def render_accruals_preview(acc_df: pd.DataFrame, accrual_formulas: dict,
                              report_type: str, report_types: dict):
    """Render the accruals tab with formula documentation."""
    st.markdown("##### 📐 Accrued Component Formulas")
    banner(
        "CPF % rates are read from the Payroll report: "
        "<b>CPFEMPER PERCENT</b> (Employer) and <b>CPFEMPEE PERCENT</b> (Employee).",
        "info",
    )
    for fname, formula in accrual_formulas.items():
        st.markdown(f"**{fname}** = `{formula}`")
    st.divider()
    st.info(f"**Active Report Type:** {report_type} — {report_types.get(report_type, '')}")

    if acc_df.empty:
        st.info("No accrual data for this selection.")
        return

    num_acc = ["Monthly Basic", "Special Allowance", "CPF EMPR Rate",
               "Accrued AWS", "Accrued AWS CPF",
               "Accrued PS", "Accrued PS CPF"]
    fmt = {c: "{:,.2f}" for c in num_acc if c in acc_df.columns}
    st.dataframe(
        acc_df.style.format(fmt),
        use_container_width=True,
        height=min(600, 70 + len(acc_df) * 35),
        hide_index=True,
    )
    t = {c: acc_df[c].sum() for c in num_acc if c in acc_df.columns}
    st.success(
        f"Accrued AWS: **{t.get('Accrued AWS', 0):,.2f}** | "
        f"AWS CPF Er: **{t.get('Accrued AWS CPF', 0):,.2f}** | "
        f"Accrued PS: **{t.get('Accrued PS', 0):,.2f}** | "
        f"PS CPF Er: **{t.get('Accrued PS CPF', 0):,.2f}**"
    )
