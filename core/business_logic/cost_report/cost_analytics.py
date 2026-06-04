"""
core/business_logic/cost_report/cost_analytics.py
──────────────────────────────────────────────────
Enterprise analytics engine for Cost Report KPI computation.

Derives aggregated KPI figures from already-processed period results.
Zero allocation logic — reads only from processed result dicts.
"""

from __future__ import annotations

import pandas as pd

from .cost_models import CostAnalyticsData
from .legacy.utils import period_label, safe_sum


class CostAnalyticsEngine:
    """
    Compute display-ready KPI aggregates from raw period result dicts.

    Input:  dict[period → legacy result dict]  (output of process_period)
    Output: CostAnalyticsData
    """

    def compute(
        self,
        period_results: dict,
        net_pay_col: str = "NETT WAGES",
    ) -> CostAnalyticsData:

        analytics = CostAnalyticsData()

        all_companies:  set[str]         = set()
        total_headcount: int             = 0
        total_cost:     float            = 0.0
        total_flags:    int              = 0
        missing_mpc:    int              = 0
        reconciled:     bool             = True
        company_totals: dict[str, float] = {}
        period_labels:  list[str]        = []

        for period, result in period_results.items():
            period_labels.append(period_label(period))

            company_data  = result.get("company_data", {})
            flag_df       = result.get("flag_df",       pd.DataFrame())
            pay_report    = result.get("payroll_report", pd.DataFrame())
            nett_recon    = result.get("nett_recon",    pd.DataFrame())
            company_meta  = result.get("company_meta",  {})

            all_companies.update(company_data.keys())

            # Headcount — prefer company_meta true_hc, fall back to CC sum
            for co, meta in company_meta.items():
                hc = int(meta.get("true_hc", 0))
                total_headcount += hc

            if not company_meta:
                # fallback from grand summary
                gs = result.get("grand_summary", pd.DataFrame())
                if not gs.empty and "Head Count" in gs.columns:
                    total_headcount += int(safe_sum(gs["Head Count"]))

            # Total cost from grand summary Grand Total
            gs = result.get("grand_summary", pd.DataFrame())
            if not gs.empty and "Grand Total" in gs.columns:
                period_total = safe_sum(gs["Grand Total"])
                total_cost += period_total

            # Per-company cost
            for co, cost_df in company_data.items():
                if not cost_df.empty and "Grand Total" in cost_df.columns:
                    co_total = safe_sum(cost_df["Grand Total"])
                    company_totals[co] = company_totals.get(co, 0.0) + co_total

            # Flags
            if not flag_df.empty:
                total_flags += len(flag_df)

            # Missing MPC count
            if not pay_report.empty:
                missing_mpc += pay_report["Remark"].str.contains(
                    "Missing", na=False
                ).sum()

            # Reconciliation check
            if not nett_recon.empty and "Difference" in nett_recon.columns:
                total_row = nett_recon[nett_recon["Company"] == "** TOTAL **"]
                if not total_row.empty:
                    diff = abs(float(total_row["Difference"].values[0]))
                    if diff >= 0.01:
                        reconciled = False

        analytics.total_companies   = len(all_companies)
        analytics.total_headcount   = total_headcount
        analytics.total_cost        = total_cost
        analytics.total_flags       = total_flags
        analytics.missing_mpc       = missing_mpc
        analytics.reconciled        = reconciled
        analytics.periods_processed = len(period_results)
        analytics.company_totals    = company_totals
        analytics.period_labels     = period_labels

        return analytics