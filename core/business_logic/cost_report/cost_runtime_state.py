"""
core/business_logic/cost_report/cost_runtime_state.py
──────────────────────────────────────────────────────
Enterprise runtime session-state manager for Cost Report.

Centralises all st.session_state access.  No other file should read/write
session keys directly — all access goes through CostRuntimeState.

Pattern follows the platform convention established by EDB and Payroll Variance.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from .cost_constants import (
    SK_RESULT,
    SK_SELECTED_PERIOD,
    SK_SELECTED_COMPANY,
    SK_OVERRIDES,
    SK_PROCESSING,
    SK_UPLOAD_PAYLOAD,
    SK_REVIEW_FILTER,
)


class CostRuntimeState:
    """
    Enterprise session state gateway for the Cost Report module.

    All reads and writes to st.session_state go through this class.
    Instantiate once per page render (cheap — no state is stored on the instance).
    """

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def initialize(self) -> None:
        """Initialise all session keys with safe defaults if not already set."""
        defaults: dict[str, Any] = {
            SK_RESULT:           None,
            SK_SELECTED_PERIOD:  None,
            SK_SELECTED_COMPANY: "All Companies",
            SK_OVERRIDES:        [],
            SK_PROCESSING:       False,
            SK_UPLOAD_PAYLOAD:   None,
            SK_REVIEW_FILTER:    "all",
        }
        for key, default in defaults.items():
            if key not in st.session_state:
                st.session_state[key] = default

    def clear(self) -> None:
        """Full state reset — clears all Cost Report session keys."""
        for key in (
            SK_RESULT, SK_SELECTED_PERIOD, SK_SELECTED_COMPANY,
            SK_OVERRIDES, SK_PROCESSING, SK_UPLOAD_PAYLOAD, SK_REVIEW_FILTER,
        ):
            if key in st.session_state:
                del st.session_state[key]
        self.initialize()

    # ── Result ────────────────────────────────────────────────────────────────

    def set_result(self, result: Any) -> None:
        st.session_state[SK_RESULT] = result

    def get_result(self) -> Any | None:
        return st.session_state.get(SK_RESULT)

    def has_result(self) -> bool:
        return st.session_state.get(SK_RESULT) is not None

    # ── Period selection ──────────────────────────────────────────────────────

    def set_selected_period(self, period: Any) -> None:
        st.session_state[SK_SELECTED_PERIOD] = period

    def get_selected_period(self) -> Any | None:
        return st.session_state.get(SK_SELECTED_PERIOD)

    def resolve_period(self, available_periods: list) -> Any | None:
        """Return the current selected period, defaulting to the last available."""
        stored = self.get_selected_period()
        if stored and stored in available_periods:
            return stored
        if available_periods:
            default = available_periods[-1]
            self.set_selected_period(default)
            return default
        return None

    # ── Company selection ─────────────────────────────────────────────────────

    def set_selected_company(self, company: str) -> None:
        st.session_state[SK_SELECTED_COMPANY] = company

    def get_selected_company(self) -> str:
        return st.session_state.get(SK_SELECTED_COMPANY, "All Companies")

    # ── Overrides ─────────────────────────────────────────────────────────────

    def get_overrides(self) -> list:
        return st.session_state.get(SK_OVERRIDES, [])

    def add_override(self, override: dict) -> None:
        overrides = self.get_overrides()
        overrides.append(override)
        st.session_state[SK_OVERRIDES] = overrides

    def clear_overrides(self) -> None:
        st.session_state[SK_OVERRIDES] = []

    # ── Processing flag ───────────────────────────────────────────────────────

    def set_processing(self, flag: bool) -> None:
        st.session_state[SK_PROCESSING] = flag

    def is_processing(self) -> bool:
        return bool(st.session_state.get(SK_PROCESSING, False))

    # ── Upload payload ────────────────────────────────────────────────────────

    def set_upload_payload(self, payload: Any) -> None:
        st.session_state[SK_UPLOAD_PAYLOAD] = payload

    def get_upload_payload(self) -> Any | None:
        return st.session_state.get(SK_UPLOAD_PAYLOAD)

    # ── Review filter ─────────────────────────────────────────────────────────

    def set_review_filter(self, filter_value: str) -> None:
        st.session_state[SK_REVIEW_FILTER] = filter_value

    def get_review_filter(self) -> str:
        return st.session_state.get(SK_REVIEW_FILTER, "all")