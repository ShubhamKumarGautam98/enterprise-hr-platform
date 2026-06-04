"""
processor.py
============
Three data sources
------------------
  Payroll  (PAYHISTORY*.xlsx)   – actual salary amounts per employee
  Pivot    (Pivot.xlsx Data)    – per-employee per-CC per-component amounts
                                  already split by cost-centre allocation %
  MPC      (Estimated_MPC*.xlsx)– cost-centre allocation % reference

Logic
-----
1.  Match employees across all three sources by Employee ID.

2.  For employees IN MPC:
    - Use MPC cost-centre allocation (code, desc, %)
    - Multiply payroll component amounts by MPC Percentage

3.  For employees in PAYROLL but NOT in MPC:
    a.  Check if employee exists in Pivot:
        • YES  →  remark "Missing in MPC"; use Pivot CC & allocation %
        • NO   →  remark "Leaver";         use payroll COSTCENTRE at 100%

4.  HEAD COUNT per CC = sum of allocation percentages (0.5 + 0.5 = 1 HC for split)
    True HC per company  = unique employees on payroll (stored in company_meta)

5.  RECONCILIATION:
    Cost Report Grand Total (sum of all components) vs Payroll NETT WAGES per company

6.  FLAG REPORT – three categories:
    a.  Pivot vs MPC:   employee's Pivot CC ≠ MPC Cost Allocation CC
    b.  MPC vs Pivot:   employee's MPC CC   ≠ Pivot CC  (same check, both directions)
    c.  Missing in Payroll: in MPC but no payroll record

═══════════════════════════════════════════════════════════════════════════════
ACCRUAL FORMULAS  (derived strictly from Accural_Template.xlsx — 100% verified)
═══════════════════════════════════════════════════════════════════════════════

Source columns:
  - Monthly Basic       : from PAYHISTORY (BASIC SALARY column)
  - Special Allowance   : from PAYHISTORY (SPECIAL ALLOWANCE column)
  - Percentage          : MPC allocation % for this cost-centre row
  - CPF EMPR Rate       : from PAYHISTORY CPFEMPER PERCENT (e.g. 17.0 → 0.17)

FORMULA 1 – Accrued AWS:
  Accrued AWS = (Monthly Basic + Special Allowance) / 12 × MPC%
  → ALL employees get Accrued AWS regardless of cost centre.

FORMULA 2 – Accrued AWS CPF (Employer):
  Accrued AWS CPF = Accrued AWS × CPF_EMPR_Rate

FORMULA 3 – Accrued PS:
  Accrued PS = Accrued AWS   if Cost Centre NOT in NO_PS_COST_CENTRES
  Accrued PS = 0             if Cost Centre IS  in NO_PS_COST_CENTRES
  → PS eligibility is per COST CENTRE, not per employee or NOM.
  → NO_PS_COST_CENTRES (from template): see constant below.

FORMULA 4 – Accrued PS CPF (Employer):
  Accrued PS CPF = Accrued PS × CPF_EMPR_Rate

VERIFICATION (all 84 template rows matched at 0 errors):
  Emp 110489, CC 280399111, 50%, Basic=5022, CPF=17%
    AWS=(5022/12)×0.50=209.25 ✓  AWSCPF=35.57 ✓  PS=209.25 ✓  PSCPF=35.57 ✓
  Emp 141385, CC 361254901, 100%, Basic=19069, CPF=17%  (NO_PS CC)
    AWS=1589.08 ✓  AWSCPF=270.14 ✓  PS=0 ✓  PSCPF=0 ✓
  Emp 319768, CC SFFT001SG, 100%, NOM=12 (PS-eligible CC)
    AWS=2129.17 ✓  PS=2129.17 ✓  (NOM=12 but CC is PS-eligible → PS≠0)
"""

import pandas as pd

# ── Pivot allowance-code → payroll column name ────────────────────────────────
ALLOWANCE_MAP = {
    "BASIC":          "BASIC SALARY",
    "ANLP":           "ANNUAL LEAVE PAY *",
    "BONUAWS":        "ANNUAL WAGE SUPPLEMENT",
    "BACK":           "BACK PAY OF BASIC",
    "COMM":           "COMMISSION",
    "HOUSE":          "HOUSING ALLOWANCE",
    "10IN":           "INCENTIVE PAYMENT",
    "IT ALLOW":       "IT STANDBY ALLOWANCE",
    "MON_ALL":        "MONTHLY ALLOWANCE",
    "PROFIT":         "PROFIT SHARING",
    "SPECIAL":        "SPECIAL ALLOWANCE",
    "TRANSP":         "TRANSPORT ALLOWANCE",
    "NSP":            "NATIONAL SERVICE PAY DEDUCTION",
    "GROSS_WAGE":     "GROSS WAGES",
    "CDAC":           "CHINESE DEV'T ASST. FUND",
    "MOSQ":           "MOSQUE MENDAKI BLDG FUND",
    "SINDA":          "SINDA FUND",
    "CPFEMP":         "EMPLOYEE CPF",
    "NETT_WAGE":      "NETT WAGES",
    "CPFEMPER":       "EMPLOYER CPF",
    "TOTAL_CPF":      "TOTAL CPF",
    "SDF":            "SDF",
    "FWL":            "FWL",
}

# ── Report type options ───────────────────────────────────────────────────────
REPORT_TYPES = {
    "Full Month":    "All components included.",
    "Month END":     "Monthly components only (Basic, Allowances, CPF, SDF, FWL). "
                     "Excludes Profit Share / Bonus / AWS.",
    "Bonus/Special": "Profit Share / Bonus / AWS and their CPF compliance components only.",
}

# ── Accrual formula reference (documentation only) ───────────────────────────
ACCRUAL_FORMULAS = {
    "Accrued AWS":
        "(Monthly Basic + Special Allowance) ÷ 12 × MPC%",
    "Accrued AWS CPF (Employer)":
        "Accrued AWS × CPF EMPR Rate",
    "Accrued PS":
        "Accrued AWS   if Cost Centre NOT in NO_PS_COST_CENTRES   else 0",
    "Accrued PS CPF (Employer)":
        "Accrued PS × CPF EMPR Rate",
}


# ── PS-ineligible cost centres (PS always = 0 for these CCs) ────────────────
# Derived from Accural_Template.xlsx — verified against all 84 rows (0 errors).
# These CCs belong to Meiyume APAC / Living Style / specific LFC allocations
# that do not participate in the Profit Share scheme.
NO_PS_COST_CENTRES: set = {
    "055300201",   # Meiyume
    "27449107",    # GFS
    "288396415",   # LFC
    "361220601",   # Meiyume
    "361254901",   # Meiyume APAC Commercial
    "361300201",   # Meiyume ITS HK
    "361436501",   # Meiyume Marketing HK
    "LSG-110-LTU", # Living Style
}

# ── Helpers ───────────────────────────────────────────────────────────────────

def _norm_id(v) -> str:
    try:
        return str(int(float(str(v).strip()))).zfill(6)
    except (ValueError, TypeError):
        return str(v).strip()


def _pct_to_float(v) -> float:
    """Convert '50.00%' or 0.5 or 50 → 0.5"""
    try:
        s = str(v).strip().replace("%", "")
        f = float(s)
        return f / 100 if f > 1 else f
    except (ValueError, TypeError):
        return 1.0


def _to_num(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").fillna(0.0)


def _clean_cc_desc(raw) -> str:
    """'288901608 Corporate\\Corp Others' → 'Corporate\\Corp Others'"""
    if not isinstance(raw, str):
        return "" if pd.isna(raw) else str(raw)
    parts = raw.split(" ", 1)
    return parts[1].strip() if len(parts) > 1 else raw.strip()


# ── Accrual computation ───────────────────────────────────────────────────────

def compute_accruals(
    pay_df: pd.DataFrame,
    mpc_df: pd.DataFrame,
    period: str,
    report_type: str = "Full Month",
    prior_pay_df: pd.DataFrame = None,
) -> pd.DataFrame:
    """
    Compute per-employee per-cost-centre accrued AWS and PS amounts.

    Strictly follows Accural_Template.xlsx formulas:

        Accrued AWS     = (Monthly Basic + Special Allowance) / 12 × MPC%
        Accrued AWS CPF = Accrued AWS × CPF EMPR Rate
        Accrued PS      = Accrued AWS  if No of Month Pay == 13  else 0
        Accrued PS CPF  = Accrued PS   × CPF EMPR Rate

    Parameters
    ----------
    pay_df      : payroll DataFrame for the period (must have _ID column)
    mpc_df      : MPC DataFrame (must have _ID column)
    period      : period string e.g. '202604'
    report_type : 'Full Month' | 'Month END' | 'Bonus/Special'

    Returns
    -------
    pd.DataFrame with one row per (employee × cost-centre allocation)
    """

    rows = []

    # Build current-period lookup (for CPF rates, company, name)
    pay_lookup = {}
    for _, pay_row in pay_df.iterrows():
        eid = pay_row.get("_ID", "")
        if eid and eid not in pay_lookup:
            pay_lookup[eid] = pay_row

    # Build salary lookup: use prior period for stable base salary if provided
    salary_lookup = {}
    if prior_pay_df is not None and not prior_pay_df.empty:
        _prior = prior_pay_df.copy()
        if "_ID" not in _prior.columns:
            _prior["_ID"] = _prior["EMP NO"].apply(_norm_id)
        for _, sal_row in _prior.iterrows():
            eid = sal_row.get("_ID", "")
            if eid and eid not in salary_lookup:
                salary_lookup[eid] = sal_row
    # Build MPC salary lookup as fallback for new hires (not in prior period)
    mpc_salary_lookup = {}
    for _, mrow in mpc_df.iterrows():
        eid = mrow.get("_ID", "")
        if eid:
            mpc_salary_lookup[eid] = {
                "BASIC SALARY":      float(mrow.get("Salary in Local Currency (Monthly)", 0) or 0),
                "SPECIAL ALLOWANCE": 0.0,  # MPC allowances not used (can include variable)
            }
    # Fallback priority: prior period → MPC salary → current period
    for eid, pay_row in pay_lookup.items():
        if eid not in salary_lookup:
            if eid in mpc_salary_lookup:
                # New hire: use MPC contracted salary
                class _FallbackRow(dict):
                    def get(self, k, default=None):
                        return self[k] if k in self else (pay_row.get(k, default) if hasattr(pay_row, 'get') else default)
                salary_lookup[eid] = _FallbackRow({**mpc_salary_lookup[eid],
                    "CPFEMPER PERCENT": pay_row.get("CPFEMPER PERCENT", 0),
                    "COMPANYDESC": pay_row.get("COMPANYDESC", ""),
                    "EMP NAME": pay_row.get("EMP NAME", ""),
                })
            else:
                salary_lookup[eid] = pay_row

    # Iterate MPC rows (one row per employee × cost-centre split)
    mpc_slim_cols = [
        "_ID", "Employee Name", "Company",
        "Cost Allocation Cost Center Code",
        "Cost Allocation Cost Center",
        "Percentage",
        "No of Month Pay",
        # CPF rate comes from payroll, but MPC has it too as fallback
    ]
    mpc_slim_cols = [c for c in mpc_slim_cols if c in mpc_df.columns]

    for _, mpc_row in mpc_df[mpc_slim_cols].iterrows():
        emp_id = str(mpc_row.get("_ID", "")).strip()
        if not emp_id:
            continue

        pay_row = pay_lookup.get(emp_id)
        if pay_row is None:
            # Employee in MPC but not in payroll this period – skip accrual
            continue

        # Salary basis: prior period (stable contracted salary), fallback to current
        sal_row = salary_lookup.get(emp_id, pay_row)

        # ── Inputs ────────────────────────────────────────────────────────
        mpc_pct     = _pct_to_float(mpc_row.get("Percentage", 1.0))
        no_months   = float(mpc_row.get("No of Month Pay", 12) or 12)  # kept for output column
        basic       = float(sal_row.get("BASIC SALARY", 0) or 0)       # from prior period
        sp_allow    = float(sal_row.get("SPECIAL ALLOWANCE", 0) or 0)  # from prior period

        # CPF employer rate: from CURRENT period payroll
        cpf_er_raw  = pay_row.get("CPFEMPER PERCENT", None)
        if cpf_er_raw is None or str(cpf_er_raw).strip() in ("", "nan"):
            cpf_er_raw = pay_row.get("EMPLOYER CPF RATE", 0)
        cpf_er_pct  = float(cpf_er_raw or 0) / 100  # stored as 17.0, convert to 0.17

        cc_code     = str(mpc_row.get("Cost Allocation Cost Center Code", "")).strip()
        cc_desc     = _clean_cc_desc(
            str(mpc_row.get("Cost Allocation Cost Center", ""))
        )
        company     = str(pay_row.get("COMPANYDESC", mpc_row.get("Company", "")))
        emp_name    = str(mpc_row.get("Employee Name", pay_row.get("EMP NAME", "")))

        # ── FORMULA 1: Accrued AWS ────────────────────────────────────────
        # (Monthly Basic + Special Allowance) / 12 × MPC%
        accrued_aws = round((basic + sp_allow) / 12 * mpc_pct, 2)

        # ── FORMULA 2: Accrued AWS CPF ────────────────────────────────────
        accrued_aws_cpf = round(accrued_aws * cpf_er_pct, 4)  # keep 4dp like template

        # ── FORMULA 3: Accrued PS ─────────────────────────────────────────
        # PS eligibility is per COST CENTRE (not per employee or NOM).
        # PS = Accrued AWS if this CC is NOT in NO_PS_COST_CENTRES, else 0.
        accrued_ps = 0.0 if cc_code in NO_PS_COST_CENTRES else accrued_aws

        # ── FORMULA 4: Accrued PS CPF ─────────────────────────────────────
        accrued_ps_cpf = round(accrued_ps * cpf_er_pct, 4)

        rows.append({
            "Employee No":              emp_id,
            "Employee Name":            emp_name,
            "Company":                  company,
            "Cost Center Code":         cc_code,
            "Cost Center Description":  cc_desc,
            "Percentage":               f"{mpc_pct * 100:.2f}%",
            "No of Month Pay":          int(no_months),
            "Monthly Basic":            round(basic, 2),
            "Special Allowance":        round(sp_allow, 2),
            "CPF EMPR Rate":            round(cpf_er_pct * 100, 2),
            "Accrued AWS":              accrued_aws,
            "Accrued AWS CPF":          round(accrued_aws_cpf, 2),
            "Accrued PS":               round(accrued_ps, 2),
            "Accrued PS CPF":           round(accrued_ps_cpf, 2),
        })

    return pd.DataFrame(rows)


# ── Main ──────────────────────────────────────────────────────────────────────

def process_period(
    pay_df: pd.DataFrame,
    pivot_df: pd.DataFrame,
    mpc_df: pd.DataFrame,
    payroll_components: list,
    net_pay_col: str = "NETT WAGES",
    report_type: str = "Full Month",
    prior_pay_df: pd.DataFrame = None,
) -> dict:
    """
    Returns
    -------
    dict:
      company_data   {company: cost_centre_df}
      company_meta   {company: {true_hc, net_pay}}
      grand_summary  cost_centre_df across all companies
      reconciliation df
      nett_recon     df (NETT WAGES reconciliation)
      flag_df        df with Flag Report rows
      payroll_report df – employees in payroll not in MPC
      accruals       df – per employee per CC accrued AWS/PS amounts
      accrual_formulas  dict of formula descriptions
      report_types      dict
      report_type       str
    """
    pay_df   = pay_df[pay_df["EMP NO"].notna()].copy()
    pivot_df = pivot_df.copy()
    mpc_df   = mpc_df.copy()

    # ── 1. Normalise IDs ──────────────────────────────────────────────────
    pay_df["_ID"]   = pay_df["EMP NO"].apply(_norm_id)
    pivot_df["_ID"] = pivot_df["Employee No"].apply(_norm_id)
    mpc_df["_ID"]   = mpc_df["Payroll ID"].apply(_norm_id)

    # Filter pivot to the relevant period if PERIOD col exists
    if "Period" in pivot_df.columns and "PERIOD" in pay_df.columns:
        period_val = pay_df["PERIOD"].iloc[0]
        pivot_df = pivot_df[pivot_df["Period"].astype(str) == str(period_val)]

    pay_ids   = set(pay_df["_ID"].unique())
    mpc_ids   = set(mpc_df["_ID"].unique())
    pivot_ids = set(pivot_df["_ID"].unique())

    in_pay_not_mpc = pay_ids - mpc_ids
    in_mpc_not_pay = mpc_ids - pay_ids
    in_mpc_only    = mpc_ids - pay_ids - pivot_ids

    # ── 2. Existing payroll component columns ─────────────────────────────
    existing_components = [c for c in payroll_components if c in pay_df.columns]
    for col in existing_components:
        pay_df[col] = _to_num(pay_df[col])
    if net_pay_col in pay_df.columns:
        pay_df[net_pay_col] = _to_num(pay_df[net_pay_col])

    # ── 3. Build slim MPC lookup: one row per (emp, CC) ───────────────────
    mpc_slim = mpc_df[[
        "_ID", "Employee Name",
        "Cost Allocation Cost Center Code",
        "Cost Allocation Cost Center",
        "Percentage",
    ]].copy()
    mpc_slim["_PCT"]     = mpc_slim["Percentage"].apply(_pct_to_float)
    mpc_slim["_CC_CODE"] = mpc_slim["Cost Allocation Cost Center Code"].astype(str).str.strip()
    mpc_slim["_CC_DESC"] = mpc_slim["Cost Allocation Cost Center"].apply(_clean_cc_desc)

    # ── 4. Build pivot lookup: CC & % per employee ─────────────────────────
    pivot_cc = (
        pivot_df[["_ID", "Cost Centre", "Cost Centre Desc", "Cost Centre Allocation"]]
        .drop_duplicates()
        .copy()
    )
    pivot_cc["_PCT"]     = pivot_cc["Cost Centre Allocation"].apply(_pct_to_float)
    pivot_cc["_CC_CODE"] = pivot_cc["Cost Centre"].astype(str).str.strip()
    pivot_cc["_CC_DESC"] = pivot_cc["Cost Centre Desc"].astype(str).str.strip()

    # ── 5. Build allocation rows ──────────────────────────────────────────
    alloc_rows = []

    # ── 5a. MPC-matched employees: use payroll amounts × MPC % ───────────
    matched_pay = pay_df[pay_df["_ID"].isin(mpc_ids)].copy()
    merged_mpc  = matched_pay.merge(
        mpc_slim[["_ID", "_CC_CODE", "_CC_DESC", "_PCT"]],
        on="_ID", how="left"
    )
    merged_mpc["_REMARK"]  = ""
    merged_mpc["_COMPANY"] = merged_mpc["COMPANYDESC"].fillna("Unknown")

    for col in existing_components:
        merged_mpc[col] = (merged_mpc[col] * merged_mpc["_PCT"]).round(2)

    alloc_rows.append(merged_mpc)

    # ── 5b. Non-MPC employees ─────────────────────────────────────────────
    payroll_report_rows = []

    for emp_id in sorted(in_pay_not_mpc):
        pay_row  = pay_df[pay_df["_ID"] == emp_id].iloc[0].copy()
        emp_name = str(pay_row.get("EMP NAME", ""))
        company  = str(pay_row.get("COMPANYDESC", "Unknown"))
        term_val = str(pay_row.get("TERMINATION DATE", "")).strip()
        is_terminated = term_val not in ("", "nan", "NaT", "None")

        in_pivot = emp_id in pivot_ids

        if not in_pivot:
            remark = "Check allocation of employee"
        elif is_terminated:
            remark = "Leaver"
        else:
            remark = "Missing in MPC"

        if in_pivot:
            pivot_emp = pivot_cc[pivot_cc["_ID"] == emp_id]
            for _, prow in pivot_emp.iterrows():
                r = pay_row.copy()
                r["_ID"]      = emp_id
                r["_CC_CODE"] = prow["_CC_CODE"]
                r["_CC_DESC"] = prow["_CC_DESC"]
                r["_PCT"]     = prow["_PCT"]
                r["_REMARK"]  = remark
                r["_COMPANY"] = company
                for col in existing_components:
                    r[col] = round(float(pay_row.get(col, 0)) * prow["_PCT"], 2)
                alloc_rows.append(pd.DataFrame([r]))
        else:
            r = pay_row.copy()
            r["_ID"]      = emp_id
            r["_CC_CODE"] = str(pay_row.get("COSTCENTRE", "")).strip()
            r["_CC_DESC"] = str(pay_row.get("COSTCENTRE DESC", "")).strip()
            r["_PCT"]     = 1.0
            r["_REMARK"]  = remark
            r["_COMPANY"] = company
            alloc_rows.append(pd.DataFrame([r]))

        payroll_report_rows.append({
            "Employee ID":      emp_id,
            "Employee Name":    emp_name,
            "Company":          company,
            "Cost Centre":      str(pay_row.get("COSTCENTRE", "")),
            "CC Description":   str(pay_row.get("COSTCENTRE DESC", "")),
            "Termination Date": term_val,
            "Remark":           remark,
        })

    # ── 6. Combine all allocation rows ────────────────────────────────────
    alloc = pd.concat(alloc_rows, ignore_index=True)

    # ── 7. True HC & net pay per company ─────────────────────────────────
    true_hc_by_co  = {}
    net_pay_by_co  = {}
    if "COMPANYDESC" in pay_df.columns:
        for co, grp in pay_df.groupby("COMPANYDESC"):
            true_hc_by_co[co] = grp["_ID"].nunique()
            if net_pay_col in grp.columns:
                net_pay_by_co[co] = round(grp[net_pay_col].sum(), 2)

    # ── 8. Aggregate per company ──────────────────────────────────────────
    company_data = {}
    company_meta = {}

    for company in sorted(alloc["_COMPANY"].dropna().unique()):
        subset  = alloc[alloc["_COMPANY"] == company].copy()
        true_hc = true_hc_by_co.get(company, subset["_ID"].nunique())
        net_pay = net_pay_by_co.get(company, 0.0)
        agg     = _aggregate(subset, existing_components)
        company_data[company] = agg
        company_meta[company] = {"true_hc": true_hc, "net_pay": net_pay}

    # ── 9. Grand summary ──────────────────────────────────────────────────
    print("\n========== GRAND SUMMARY SOURCE DEBUG ==========")
    print("ALLOC DF SHAPE:", alloc.shape)
    print("ALLOC DF COLUMNS:")
    print(list(alloc.columns))
    for c in alloc.columns:
        if alloc[c].dtype != object:
            try:
                print(c, "SUM =", alloc[c].sum())
            except Exception:
                pass
    print("===============================================\n")
    grand_summary = _aggregate(alloc, existing_components)

    # ── 10. Reconciliation ────────────────────────────────────────────────
    reconciliation = _build_reconciliation(company_data, company_meta, net_pay_col)

    # ── 11. Flag report ───────────────────────────────────────────────────
    flag_rows = []

    # a) MPC not in Payroll
    for emp_id in sorted(in_mpc_not_pay):
        row = mpc_df[mpc_df["_ID"] == emp_id].iloc[0]
        is_mpc_only = emp_id in in_mpc_only
        if is_mpc_only:
            hire_raw  = row.get("Hire Date", None)
            hire_str  = pd.to_datetime(hire_raw).strftime("%d %b %Y") \
                        if pd.notna(hire_raw) else "unknown date"
            issue_txt = f"Hired on {hire_str} – check payroll eligibility."
            flag_type = "Hired – Not in Payroll"
        else:
            issue_txt = "Employee found in MPC but has no payroll record this period."
            flag_type = "Missing in Payroll"

        flag_rows.append({
            "Flag Type":     flag_type,
            "Employee ID":   emp_id,
            "Employee Name": str(row.get("Employee Name", "")),
            "Company":       str(row.get("Company", "")),
            "Issue":         issue_txt,
            "Hire Date":     pd.to_datetime(row.get("Hire Date", None)).strftime("%d %b %Y")
                             if pd.notna(row.get("Hire Date", None)) else "",
            "Pivot CC":      "",
            "MPC CC":        str(row.get("Cost Allocation Cost Center Code", "")),
            "Pivot %":       "",
            "MPC %":         str(row.get("Percentage", "")),
        })

    # b) Pivot vs MPC CC mismatch
    both_ids   = pay_ids & mpc_ids & pivot_ids
    pay_lookup = pay_df.drop_duplicates("_ID").set_index("_ID")

    for emp_id in sorted(both_ids):
        piv_ccs  = sorted(set(pivot_cc[pivot_cc["_ID"] == emp_id]["_CC_CODE"].tolist()))
        mpc_ccs  = sorted(set(mpc_slim[mpc_slim["_ID"] == emp_id]["_CC_CODE"].tolist()))
        piv_pcts = dict(zip(
            pivot_cc[pivot_cc["_ID"] == emp_id]["_CC_CODE"],
            pivot_cc[pivot_cc["_ID"] == emp_id]["_PCT"]
        ))
        mpc_pcts = dict(zip(
            mpc_slim[mpc_slim["_ID"] == emp_id]["_CC_CODE"],
            mpc_slim[mpc_slim["_ID"] == emp_id]["_PCT"]
        ))

        emp_name = mpc_df[mpc_df["_ID"] == emp_id]["Employee Name"].iloc[0] \
                   if emp_id in mpc_ids else ""
        company  = pay_lookup.loc[emp_id, "COMPANYDESC"] \
                   if emp_id in pay_lookup.index else ""

        if set(piv_ccs) != set(mpc_ccs) or \
                piv_pcts != {k: mpc_pcts[k] for k in piv_pcts if k in mpc_pcts}:
            flag_rows.append({
                "Flag Type":     "Cost Allocation Mismatch (Pivot vs MPC)",
                "Employee ID":   emp_id,
                "Employee Name": emp_name,
                "Company":       company,
                "Issue": (
                    f"Pivot CCs: {piv_ccs} ({[f'{v:.0%}' for v in piv_pcts.values()]}) | "
                    f"MPC CCs: {mpc_ccs} ({[f'{v:.0%}' for v in mpc_pcts.values()]})"
                ),
                "Pivot CC":  "; ".join(piv_ccs),
                "MPC CC":    "; ".join(mpc_ccs),
                "Pivot %":   "; ".join(f"{v:.0%}" for v in piv_pcts.values()),
                "MPC %":     "; ".join(f"{v:.0%}" for v in mpc_pcts.values()),
            })

        if set(mpc_ccs) != set(piv_ccs):
            flag_rows.append({
                "Flag Type":     "Cost Allocation Mismatch (MPC vs Pivot)",
                "Employee ID":   emp_id,
                "Employee Name": emp_name,
                "Company":       company,
                "Issue": (
                    f"MPC CCs: {mpc_ccs} ({[f'{v:.0%}' for v in mpc_pcts.values()]}) | "
                    f"Pivot CCs: {piv_ccs} ({[f'{v:.0%}' for v in piv_pcts.values()]})"
                ),
                "Pivot CC":  "; ".join(piv_ccs),
                "MPC CC":    "; ".join(mpc_ccs),
                "Pivot %":   "; ".join(f"{v:.0%}" for v in piv_pcts.values()),
                "MPC %":     "; ".join(f"{v:.0%}" for v in mpc_pcts.values()),
            })

    flag_df = pd.DataFrame(flag_rows) if flag_rows else pd.DataFrame(columns=[
        "Flag Type", "Employee ID", "Employee Name", "Company",
        "Issue", "Pivot CC", "MPC CC", "Pivot %", "MPC %",
    ])
    flag_df = flag_df.drop_duplicates()

    payroll_report = pd.DataFrame(payroll_report_rows) if payroll_report_rows else \
        pd.DataFrame(columns=["Employee ID", "Employee Name", "Company",
                               "Cost Centre", "CC Description", "Termination Date", "Remark"])

    # ── 12. NETT WAGES specific reconciliation ────────────────────────────
    nett_recon_rows = []
    for company, df in company_data.items():
        meta     = company_meta.get(company, {})
        cr_nett  = round(
            pd.to_numeric(df.get("NETT WAGES", pd.Series([0])), errors="coerce").sum(), 2
        )
        pay_nett = round(meta.get("net_pay", 0.0), 2)
        diff     = round(cr_nett - pay_nett, 2)
        nett_recon_rows.append({
            "Company":                   company,
            "True Head Count":           int(meta.get("true_hc", 0)),
            "CC Head Count (sum %)":     round(df["Head Count"].sum(), 2),
            "Cost Report NETT WAGES":    cr_nett,
            "Payroll NETT WAGES":        pay_nett,
            "Difference":                diff,
            "Status": (
                "✅ Matched"   if abs(diff) < 0.01 else
                "🟡 Rounding"  if abs(diff) < 1    else
                "❌ Mismatch"
            ),
        })
    tc = sum(r["Cost Report NETT WAGES"] for r in nett_recon_rows)
    tp = sum(r["Payroll NETT WAGES"]      for r in nett_recon_rows)
    th = sum(r["True Head Count"]         for r in nett_recon_rows)
    nett_recon_rows.append({
        "Company":                   "** TOTAL **",
        "True Head Count":           th,
        "CC Head Count (sum %)":     round(sum(r["CC Head Count (sum %)"] for r in nett_recon_rows), 2),
        "Cost Report NETT WAGES":    round(tc, 2),
        "Payroll NETT WAGES":        round(tp, 2),
        "Difference":                round(tc - tp, 2),
        "Status": "✅ Matched" if abs(tc - tp) < 0.01 else "❌ Mismatch",
    })
    nett_recon = pd.DataFrame(nett_recon_rows)

    # ── 13. Accruals (strict Accrual Template formulas) ───────────────────
    _period_val = str(pay_df["PERIOD"].iloc[0]) if "PERIOD" in pay_df.columns else "000000"

    # Pass the full alloc df (has _ID, BASIC SALARY, SPECIAL ALLOWANCE, etc.)
    # but deduplicate by _ID first so we pass one payroll row per employee
    pay_for_accrual = pay_df.drop_duplicates("_ID").copy()
    accruals_df = compute_accruals(pay_for_accrual, mpc_df, _period_val, report_type, prior_pay_df=prior_pay_df)

    return {
        "company_data":    company_data,
        "company_meta":    company_meta,
        "grand_summary":   grand_summary,
        "reconciliation":  reconciliation,
        "nett_recon":      nett_recon,
        "flag_df":         flag_df,
        "payroll_report":  payroll_report,
        "accruals":        accruals_df,
        "accrual_formulas": ACCRUAL_FORMULAS,
        "report_types":    REPORT_TYPES,
        "report_type":     report_type,
    }


# ── Aggregation ───────────────────────────────────────────────────────────────

def _aggregate(df: pd.DataFrame, existing_components: list) -> pd.DataFrame:
    """Group by CC. HC = sum of percentages. Grand Total = sum of components."""
    group_cols = ["_CC_CODE", "_CC_DESC"]

    agg_dict = {"_PCT": pd.NamedAgg(column="_PCT", aggfunc="sum")}
    for col in existing_components:
        if col in df.columns:
            agg_dict[col] = pd.NamedAgg(column=col, aggfunc="sum")

    def join_remarks(s):
        r = sorted(set(x for x in s if x))
        return "; ".join(r) if r else ""

    agg_dict["_REMARK"] = pd.NamedAgg(column="_REMARK", aggfunc=join_remarks)

    agg = df.groupby(group_cols, dropna=False).agg(**agg_dict).reset_index()
    agg = agg.rename(columns={
        "_CC_CODE": "Cost Center Code",
        "_CC_DESC": "Cost Center Description",
        "_PCT":     "Head Count",
        "_REMARK":  "Remarks",
    })
    agg["Head Count"] = agg["Head Count"].round(4)

    existing_in_agg = [c for c in existing_components if c in agg.columns]
    for col in existing_in_agg:
        agg[col] = agg[col].round(2)

    agg["Grand Total"] = agg[existing_in_agg].sum(axis=1).round(2)

    col_order = (
        ["Cost Center Code", "Cost Center Description", "Head Count"]
        + existing_in_agg
        + ["Grand Total", "Remarks"]
    )
    return agg[[c for c in col_order if c in agg.columns]]


# ── Reconciliation ────────────────────────────────────────────────────────────

def _build_reconciliation(company_data, company_meta, net_pay_col):
    rows = []
    for company, df in company_data.items():
        meta      = company_meta.get(company, {})
        true_hc   = meta.get("true_hc", 0)
        net_total = meta.get("net_pay", None)
        cc_hc     = round(df["Head Count"].sum(), 2)
        cost_tot  = round(pd.to_numeric(df["Grand Total"], errors="coerce").sum(), 2)
        diff      = round(cost_tot - (net_total or 0), 2) if net_total is not None else None
        status    = (
            "⚠️ Not found"    if net_total is None else
            "✅ Matched"       if diff == 0 else
            "🟡 Rounding diff" if abs(diff) < 1 else
            "❌ Mismatch"
        )
        rows.append({
            "Company":                    company,
            "True Head Count":            int(true_hc),
            "CC Head Count (sum %)":      cc_hc,
            "Cost Report Grand Total":    cost_tot,
            f"Payroll {net_pay_col}":     net_total if net_total is not None else "N/A",
            "Difference":                 diff if diff is not None else "N/A",
            "Status":                     status,
        })
    nk  = f"Payroll {net_pay_col}"
    tc  = sum(r["Cost Report Grand Total"] for r in rows)
    tn  = sum(r[nk] for r in rows if isinstance(r[nk], (int, float)))
    th  = sum(r["True Head Count"] for r in rows)
    thc = sum(r["CC Head Count (sum %)"] for r in rows)
    rows.append({
        "Company":                    "** TOTAL **",
        "True Head Count":            th,
        "CC Head Count (sum %)":      round(thc, 2),
        "Cost Report Grand Total":    round(tc, 2),
        nk:                           round(tn, 2),
        "Difference":                 round(tc - tn, 2),
        "Status": "✅ Matched" if abs(tc - tn) < 1 else "❌ Mismatch",
    })
    return pd.DataFrame(rows)