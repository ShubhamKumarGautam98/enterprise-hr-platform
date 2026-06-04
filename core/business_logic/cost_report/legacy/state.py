"""
Cost Report Module – State
Session state helpers, workflow tracking, and processing status.
"""

import streamlit as st

# ── State keys ─────────────────────────────────────────────────────────────────
KEY_RESULTS       = "cr_results"
KEY_PERIODS       = "cr_periods"
KEY_NET_PAY_COL   = "cr_net_pay_col"
KEY_REPORT_TYPE   = "cr_report_type"
KEY_OVERRIDES     = "cr_manual_overrides"
KEY_ALL_PAY       = "cr_all_pay"
KEY_MPC_RAW       = "cr_mpc_raw"
KEY_PROCESSING    = "cr_processing"


def init_state():
    """Initialise all required session state keys if absent."""
    defaults = {
        KEY_RESULTS:     None,
        KEY_PERIODS:     [],
        KEY_NET_PAY_COL: "NETT WAGES",
        KEY_REPORT_TYPE: "Full Month",
        KEY_OVERRIDES:   [],
        KEY_ALL_PAY:     None,
        KEY_MPC_RAW:     None,
        KEY_PROCESSING:  False,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def has_results() -> bool:
    return bool(st.session_state.get(KEY_RESULTS))


def get_results() -> dict:
    return st.session_state.get(KEY_RESULTS, {})


def set_results(results: dict, periods: list, net_pay_col: str,
                report_type: str, all_pay, mpc_raw):
    st.session_state[KEY_RESULTS]     = results
    st.session_state[KEY_PERIODS]     = periods
    st.session_state[KEY_NET_PAY_COL] = net_pay_col
    st.session_state[KEY_REPORT_TYPE] = report_type
    st.session_state[KEY_ALL_PAY]     = all_pay
    st.session_state[KEY_MPC_RAW]     = mpc_raw


def get_overrides() -> list:
    return st.session_state.get(KEY_OVERRIDES, [])


def add_override(override: dict):
    st.session_state[KEY_OVERRIDES].append(override)


def clear_overrides():
    st.session_state[KEY_OVERRIDES] = []


def reset():
    """Full state reset."""
    for k in [KEY_RESULTS, KEY_PERIODS, KEY_NET_PAY_COL,
               KEY_REPORT_TYPE, KEY_OVERRIDES, KEY_ALL_PAY, KEY_MPC_RAW]:
        if k in st.session_state:
            del st.session_state[k]
    init_state()
