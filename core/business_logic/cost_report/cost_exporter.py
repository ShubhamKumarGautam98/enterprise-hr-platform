"""
core/business_logic/cost_report/cost_exporter.py
─────────────────────────────────────────────────
Enterprise Export Runtime for Cost Report.

Delegates ALL workbook construction to legacy reporter engine via
reporter_adapter.  Zero formatting logic lives here.

Supported modes
───────────────
- Combined workbook  (all companies in one file)
- Per-company workbooks (one file per company, returned as list)
"""

from __future__ import annotations

import pandas as pd

from .legacy.reporter_adapter import generate_combined_report, generate_company_report


MIME_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class CostExporter:
    """
    Enterprise Export Runtime.

    Responsibilities
    ────────────────
    - Apply manual CC overrides to company data before export
    - Delegate to legacy reporter adapters (unchanged)
    - Return bytes ready for st.download_button()
    """

    def build_combined_export(
        self,
        results: dict,
        periods: list,
        overrides: list,
        net_pay_col: str,
    ) -> bytes:
        """
        Multi-period combined export adapter.

        Called by CostReportProcessor.execute() with the full all_results dict
        and the active overrides list.  Iterates periods and delegates each to
        build_combined(), then returns the bytes for the last period workbook.
        For single-period runs (the common case) this returns that period's file
        directly.  For multi-period files the caller receives the final period's
        combined workbook — consistent with legacy engine behaviour.

        Parameters
        ──────────
        results     : dict[period → legacy result dict]
        periods     : ordered list of periods (from CostReportProcessor)
        overrides   : list of manual CC override dicts
        net_pay_col : NETT WAGES column name
        """
        def _override_fn(df, company):
            """Apply overrides matching this company."""
            import pandas as _pd
            df = df.copy()
            co_overrides = [o for o in overrides if o.get("company") == company]
            if not co_overrides:
                return df
            num_cols = [
                c for c in df.columns
                if c not in ("Cost Center Code", "Cost Center Description",
                              "Head Count", "Grand Total", "Remarks")
            ]
            for ov in co_overrides:
                src  = ov["source_cc"].strip()
                tgt  = ov["target_cc"].strip()
                tgt_desc = ov.get("target_desc", f"Manual Override → {tgt}")
                pct  = float(ov.get("pct", 100)) / 100
                comp = ov.get("component", "ALL")
                note = ov.get("note", "Manual CC Override")
                src_mask  = df["Cost Center Code"].astype(str).str.strip() == src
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
                        df = _pd.concat([df, _pd.DataFrame([new_row])], ignore_index=True)
                df.loc[src_mask, "Remarks"] = (
                    df.loc[src_mask, "Remarks"].fillna("") + f"; Manual Override → {tgt}"
                ).str.lstrip("; ")
                if num_cols:
                    df["Grand Total"] = df[num_cols].sum(axis=1).round(2)
            return df

        last_bytes: bytes = b""
        for period in periods:
            result = results[period]
            last_bytes = self.build_combined(
                result      = result,
                override_fn = _override_fn,
                net_pay_col = net_pay_col,
                period      = str(period),
            )
            print("\n========== EXPORTER DEBUG ==========")
            print("EXPORT BYTES GENERATED:", len(last_bytes))
            print("====================================\n")
        return last_bytes

    def build_combined(
        self,
        result: dict,
        override_fn,
        net_pay_col: str,
        period: str,
    ) -> bytes:
        """
        Build the combined period workbook (all companies, all sheets).

        override_fn: callable(df, company) → df  — applies manual CC overrides.
        """
        final_company_data = {
            co: override_fn(df, co)
            for co, df in result["company_data"].items()
        }
        return generate_combined_report(
            company_data     = final_company_data,
            grand_summary    = result["grand_summary"],
            reconciliation   = result["reconciliation"],
            nett_recon       = result["nett_recon"],
            payroll_report   = result["payroll_report"],
            flag_df          = result["flag_df"],
            accruals_df      = result.get("accruals", pd.DataFrame()),
            accrual_formulas = result.get("accrual_formulas", {}),
            period           = str(period),
            net_pay_col      = net_pay_col,
            report_type      = result.get("report_type", "Full Month"),
        )

    def build_per_company(
        self,
        result: dict,
        override_fn,
        net_pay_col: str,
        period: str,
    ) -> list[tuple[str, str, bytes]]:
        """
        Build individual company workbooks.

        Returns list of (company_name, filename, bytes).
        """
        outputs = []
        final_company_data = {
            co: override_fn(df, co)
            for co, df in result["company_data"].items()
        }

        for company, cost_df in sorted(final_company_data.items()):
            pr_df = result["payroll_report"]
            fl_df = result["flag_df"]
            nr_df = result["nett_recon"]
            ac_df = result.get("accruals", pd.DataFrame())

            co_pr = (
                pr_df[pr_df["Company"] == company].copy()
                if not pr_df.empty else pr_df
            )
            co_fl = (
                fl_df[fl_df["Company"] == company].copy()
                if not fl_df.empty else fl_df
            )
            co_nr = nr_df[nr_df["Company"].isin([company, "** TOTAL **"])]
            co_ac = (
                ac_df[ac_df["Company"] == company]
                if not ac_df.empty else ac_df
            )

            fname, fbytes = generate_company_report(
                company          = company,
                cost_df          = cost_df,
                nett_recon       = co_nr,
                payroll_report   = co_pr,
                flag_df          = co_fl,
                accruals_df      = co_ac,
                accrual_formulas = result.get("accrual_formulas", {}),
                period           = str(period),
                net_pay_col      = net_pay_col,
                report_type      = result.get("report_type", "Full Month"),
            )
            outputs.append((company, fname, fbytes))

        return outputs

    @staticmethod
    def combined_filename(period: str) -> str:
        return f"Cost_Report_{period}.xlsx"