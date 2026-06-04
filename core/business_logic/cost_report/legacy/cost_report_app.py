"""
Cost Report Generator — App Entry Point
Enterprise Cost Allocation & Matrix Reporting

This file is the Streamlit entry point only.
All logic, rendering, and workbook generation lives in modules/cost_report/.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import streamlit as st

st.set_page_config(
    page_title="Cost Report Engine",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded",
)

from modules.cost_report.ui import render_cost_report_module

render_cost_report_module()
