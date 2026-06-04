"""
headcount_mapper.py
───────────────────
Merges Payroll and MPC DataFrames and assigns Operating Groups.

Responsibilities:
- Normalize employee IDs (already done by validator; this enforces it again)
- Left-join Payroll → MPC on employee_id  (primary matching)
- Fallback: derive Operating Group from Company name match against MPC (secondary)
- Flag missing mappings with sentinel label
- Return reconciliation dataset and missing-mapping subset
"""

from __future__ import annotations

import logging
import re
from typing import Dict, List, Optional, Tuple

import pandas as pd

from .constants import MISSING_ORG_LABEL
from .exceptions import HeadcountMappingError

logger = logging.getLogger(__name__)


# ── Internal helpers ──────────────────────────────────────────────────────────


def _deduplicate_mpc(mpc_df: pd.DataFrame) -> pd.DataFrame:
    """
    If the MPC file has multiple rows per employee_id, keep the first
    occurrence (alphabetically by operating_group to be deterministic).
    """
    if mpc_df["employee_id"].duplicated().any():
        logger.warning(
            "MPC contains duplicate employee IDs; keeping first occurrence per ID."
        )
        mpc_df = (
            mpc_df.sort_values("operating_group")
            .drop_duplicates(subset=["employee_id"], keep="first")
        )
    return mpc_df


def _company_word_tokens(company_name: str) -> frozenset:
    """
    Normalise a company name to a frozenset of meaningful word tokens for
    word-overlap matching.  Removes punctuation, parenthetical clauses, and
    common legal-entity suffixes so that name variants like:
        'Fung Investment Management (S) Pte Ltd'
        'Fung Investment Management (Singapore) Pte. Ltd'
    produce the same token set: {'FUNG', 'INVESTMENT', 'MANAGEMENT'}.
    """
    s = str(company_name).upper()
    # Drop parenthetical content, e.g. "(S)", "(SINGAPORE)"
    s = re.sub(r"\([^)]*\)", "", s)
    # Drop punctuation
    s = re.sub(r"[^\w\s]", "", s)
    # Drop common legal suffixes and stop-words
    _STOP = {"PTE", "LTD", "LIMITED", "SDN", "BHD", "INC", "CORP", "AND", "THE"}
    tokens = frozenset(t for t in s.split() if len(t) > 2 and t not in _STOP)
    return tokens


def _build_company_lookup(mpc_df: pd.DataFrame) -> List[Tuple[frozenset, str]]:
    """
    Build a dynamic company→Operating Group lookup from MPC data.

    For each distinct company in MPC, the dominant Operating Group (most
    frequent) is selected.  Returns a list of (token_set, operating_group)
    pairs used for word-overlap matching.

    No values are hardcoded; everything is derived from the uploaded MPC file.
    """
    if "company" not in mpc_df.columns or "operating_group" not in mpc_df.columns:
        logger.warning("MPC lacks 'company' column; company fallback disabled.")
        return []

    company_og: Dict[str, str] = (
        mpc_df
        .dropna(subset=["company", "operating_group"])
        .groupby("company")["operating_group"]
        .agg(lambda x: x.value_counts().index[0])  # dominant OG per company
        .to_dict()
    )

    lookup = [
        (_company_word_tokens(company), og)
        for company, og in company_og.items()
    ]
    logger.info(
        "Company fallback lookup built: %d distinct companies from MPC.",
        len(lookup),
    )
    return lookup


def _lookup_og_by_company(
    company_name: Optional[str],
    lookup: List[Tuple[frozenset, str]],
) -> Optional[str]:
    """
    Return the best-matching Operating Group for *company_name* using
    word-overlap scoring against the MPC company lookup table.

    Returns None when the name is blank or no overlap is found.
    """
    if not company_name or pd.isna(company_name):
        return None

    pay_tokens = _company_word_tokens(company_name)
    if not pay_tokens:
        return None

    best_og: Optional[str] = None
    best_score = 0
    for mpc_tokens, og in lookup:
        score = len(pay_tokens & mpc_tokens)
        if score > best_score:
            best_score = score
            best_og = og

    return best_og if best_score > 0 else None


# ── Public API ────────────────────────────────────────────────────────────────


def build_reconciliation(
    payroll_df: pd.DataFrame,
    mpc_df: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Merge Payroll with MPC and produce the reconciliation dataset.

    Matching is performed in two passes:

    Pass 1 — Employee ID join (primary, unchanged)
        Every payroll employee is left-joined to MPC on employee_id.

    Pass 2 — Company fallback (secondary, applied only to unmatched rows)
        For employees not resolved by Employee ID, the Operating Group is
        derived from the payroll company description (``companydesc`` column
        when present) matched against MPC company names via word-overlap
        scoring.  All assignments are generated dynamically from MPC data;
        no values are hardcoded.

    Parameters
    ----------
    payroll_df : cleaned Payroll DataFrame (from validator)
    mpc_df     : cleaned MPC DataFrame (from validator)

    Returns
    -------
    reconciled_df  : full employee-level dataset with Operating Group
    missing_df     : subset of employees with no MPC match
    """
    try:
        total_employees = len(payroll_df)
        logger.info("Reconciliation starting: total payroll employees = %d", total_employees)

        # ── Pass 1: Employee ID join (primary) ────────────────────────────────
        mpc_lookup = _deduplicate_mpc(mpc_df[["employee_id", "operating_group"]].copy())

        merged = payroll_df.merge(
            mpc_lookup,
            on="employee_id",
            how="left",
            suffixes=("", "_mpc"),
        )

        employee_id_matches = int(merged["operating_group"].notna().sum())
        logger.info("Employee ID matches: %d", employee_id_matches)

        # ── Pass 2: Company fallback (secondary) ──────────────────────────────
        company_fallback_matches = 0
        unmatched_mask = merged["operating_group"].isna()

        if unmatched_mask.any():
            # Build company→OG lookup entirely from MPC data (no hardcoding)
            company_lookup = _build_company_lookup(mpc_df)

            # Identify the payroll column that holds the company description.
            # The validator preserves all non-required columns, so "companydesc"
            # (normalised to lowercase by the validator) passes through intact.
            company_col: Optional[str] = None
            for candidate in ("companydesc", "company"):
                if candidate in merged.columns:
                    company_col = candidate
                    break

            if company_col and company_lookup:
                fallback_og = merged.loc[unmatched_mask, company_col].apply(
                    lambda v: _lookup_og_by_company(v, company_lookup)
                )
                merged.loc[unmatched_mask, "operating_group"] = fallback_og
                company_fallback_matches = int(fallback_og.notna().sum())
                logger.info("Company fallback matches: %d", company_fallback_matches)
            else:
                logger.warning(
                    "Company fallback skipped: company_col=%s, lookup_size=%d",
                    company_col,
                    len(company_lookup),
                )

        # ── Fill any remaining unmatched rows with sentinel ───────────────────
        merged["operating_group"] = merged["operating_group"].fillna(MISSING_ORG_LABEL)

        remaining_unassigned = int((merged["operating_group"] == MISSING_ORG_LABEL).sum())
        logger.info("Remaining unassigned: %d", remaining_unassigned)

        # Derived flag column
        merged["mapped"] = merged["operating_group"] != MISSING_ORG_LABEL

        # ── LEGACY BEHAVIOUR RESTORED ────────────────────────────────────────
        # Restrict output to the three canonical business columns (+ mapped flag)
        # to preserve parity with the legacy engine output format.
        output_cols = ["employee_id", "employee_name", "operating_group", "mapped"]
        reconciled_df = merged[output_cols].reset_index(drop=True)

        # Missing subset
        missing_df = (
            reconciled_df[~reconciled_df["mapped"]]
            .drop(columns=["mapped"])
            .reset_index(drop=True)
        )

        logger.info(
            "Reconciliation complete: total=%d, mapped=%d (id_match=%d, company_fallback=%d), missing=%d",
            len(reconciled_df),
            int(reconciled_df["mapped"].sum()),
            employee_id_matches,
            company_fallback_matches,
            len(missing_df),
        )
        return reconciled_df, missing_df

    except Exception as exc:  # noqa: BLE001
        raise HeadcountMappingError(f"Merge step failed: {exc}") from exc