"""
core/business_logic/cost_report/cost_runtime_mapper.py
────────────────────────────────────────────────────────
Enterprise Runtime Mapper for Cost Report.

Responsibilities
────────────────
- Flatten nested period result dicts into UI-ready structures
- Standardize company and period access patterns
- Build PreviewPayload contracts for the preview runtime
- Extract reconciliation summary data
- Isolate the page runtime from raw legacy result dict shapes

NO Streamlit.  NO business logic.  NO rendering.
Reads from CostReportResult and legacy result dicts only.
"""

from __future__ import annotations

import pandas as pd

from .cost_models import CostReportResult
from .cost_ui_contracts import PreviewPayload
from .legacy.utils import period_label


_SENTINEL_COMPANIES = {"All Companies"}
_META_COLS = {
    "Cost Center Code", "Cost Center Description",
    "Head Count", "Grand Total", "Remarks",
}


class CostRuntimeMapper:
    """
    Normalises runtime result structures for UI consumption.

    Usage
    ─────
        mapper = CostRuntimeMapper()
        payload = mapper.build_runtime_payload(result, period, company)
    """

    # ── Period / company extraction ───────────────────────────────────────────

    def available_periods(self, result: CostReportResult) -> list:
        """Return sorted list of processed periods."""
        return sorted(result.period_results.keys())

    def available_companies(self, result: CostReportResult, period=None) -> list[str]:
        """Return sorted list of companies for a given period (or all periods)."""
        if period and period in result.period_results:
            raw = result.period_results[period].get("company_data", {})
        else:
            raw = result.company_data
        companies = sorted(
            [c for c in raw.keys() if c not in _SENTINEL_COMPANIES]
        )
        return ["All Companies"] + companies

    # ── Period result flattening ──────────────────────────────────────────────

    def map_period_result(self, result: CostReportResult, period) -> dict:
        """
        Return the raw legacy result dict for a given period,
        with safe defaults for all expected keys.
        """
        raw = result.period_results.get(period, {})
        return {
            "company_data":      raw.get("company_data", {}),
            "grand_summary":     raw.get("grand_summary", pd.DataFrame()),
            "reconciliation":    raw.get("reconciliation", pd.DataFrame()),
            "nett_recon":        raw.get("nett_recon", pd.DataFrame()),
            "payroll_report":    raw.get("payroll_report", pd.DataFrame()),
            "flag_df":           raw.get("flag_df", pd.DataFrame()),
            "accruals":          raw.get("accruals", pd.DataFrame()),
            "accrual_formulas":  raw.get("accrual_formulas", {}),
            "company_meta":      raw.get("company_meta", {}),
            "report_type":       raw.get("report_type", result.report_type),
        }

    # ── Company display DataFrame ─────────────────────────────────────────────

    def get_display_df(
        self,
        period_data: dict,
        company: str,
        override_fn=None,
    ) -> pd.DataFrame:
        """
        Return the display DataFrame for a company within a period result dict.
        Applies override_fn if provided.
        """
        if company == "All Companies":
            return period_data.get("grand_summary", pd.DataFrame())

        company_data = period_data.get("company_data", {})
        df = company_data.get(company, pd.DataFrame())
        if override_fn is not None and not df.empty:
            df = override_fn(df, company)
        return df

    # ── Preview payload ───────────────────────────────────────────────────────

    def build_preview_payload(
        self,
        result: CostReportResult,
        selected_period,
        selected_company: str,
    ) -> PreviewPayload:
        """Build a PreviewPayload contract for the preview runtime."""
        periods   = self.available_periods(result)
        companies = self.available_companies(result, selected_period)

        period_data = self.map_period_result(result, selected_period)
        meta        = period_data.get("company_meta", {}).get(selected_company, {})

        return PreviewPayload(
            period              = str(selected_period) if selected_period else "",
            company             = selected_company,
            available_periods   = [str(p) for p in periods],
            available_companies = companies,
            has_matrix          = bool(period_data.get("company_data")),
            has_recon           = not period_data.get("nett_recon", pd.DataFrame()).empty,
            has_flags           = not period_data.get("flag_df", pd.DataFrame()).empty,
            has_accruals        = not period_data.get("accruals", pd.DataFrame()).empty,
            meta_hc             = int(meta.get("true_hc", 0)),
            meta_cc_hc          = float(meta.get("cc_hc", 0.0)),
        )

    # ── Reconciliation summary ────────────────────────────────────────────────

    def extract_reconciliation_summary(
        self, period_data: dict
    ) -> dict[str, float]:
        """
        Return a flat dict of {company: difference} from the nett_recon frame.
        Excludes the totals row.
        """
        nr = period_data.get("nett_recon", pd.DataFrame())
        if nr.empty or "Difference" not in nr.columns:
            return {}

        subset = nr[~nr["Company"].isin(["** TOTAL **"])]
        return {
            str(row["Company"]): float(row.get("Difference", 0))
            for _, row in subset.iterrows()
        }

    # ── Company summary table ─────────────────────────────────────────────────

    def extract_company_summary(
        self, result: CostReportResult, period=None
    ) -> pd.DataFrame:
        """
        Return a summary DataFrame with one row per company showing
        Grand Total and Head Count — used for secondary display tables.
        """
        period_data = self.map_period_result(result, period) if period else {}
        company_data = period_data.get("company_data", result.company_data)

        rows = []
        for company, df in company_data.items():
            if df.empty:
                continue
            grand_total = (
                float(df["Grand Total"].sum()) if "Grand Total" in df.columns else 0.0
            )
            head_count = (
                float(df["Head Count"].sum()) if "Head Count" in df.columns else 0.0
            )
            rows.append({
                "Company":    company,
                "Grand Total": round(grand_total, 2),
                "Head Count":  round(head_count, 4),
            })

        return pd.DataFrame(rows).sort_values("Company").reset_index(drop=True)

    # ── Runtime payload (all-in-one) ──────────────────────────────────────────

    def build_runtime_payload(
        self,
        result: CostReportResult,
        selected_period,
        selected_company: str,
        override_fn=None,
    ) -> dict:
        """
        Single call that returns everything the page runtime needs for
        one render cycle.

        Returns
        ───────
        {
            "period_data":    dict       — flattened legacy result for the period
            "display_df":     DataFrame  — cost matrix for selected company
            "preview":        PreviewPayload
            "recon_summary":  dict[company → diff]
            "company_summary": DataFrame
            "period_label":   str        — human-readable period string
        }
        """
        period_data = self.map_period_result(result, selected_period)

        return {
            "period_data":     period_data,
            "display_df":      self.get_display_df(period_data, selected_company, override_fn),
            "preview":         self.build_preview_payload(result, selected_period, selected_company),
            "recon_summary":   self.extract_reconciliation_summary(period_data),
            "company_summary": self.extract_company_summary(result, selected_period),
            "period_label":    period_label(selected_period) if selected_period else "—",
        }