"""
core/styling/css_loader.py
───────────────────────────
Centralised CSS loader.

Reads every CSS file in the assets/css/ directory (in load order)
and returns a single concatenated string for injection into the iframe.

Load order matters — later files may override earlier ones:
  1. tokens.css        — design tokens (CSS variables)
  2. reset.css         — browser reset
  3. layout.css        — app shell, workspace, page headings
  4. sidebar.css       — sidebar / nav
  5. topbar.css        — top navigation bar
  6. cards.css         — base card + KPI grid + badges
  7. components.css    — reusable component library (extends cards + layout)
  8. utilities.css     — helpers (optional)
"""

from __future__ import annotations

import os
import streamlit as st
from core.config.theme_config import get_css_variables

# Resolve path to assets/css/ relative to this file
_CSS_DIR = os.path.join(
    os.path.dirname(__file__),  # core/styling/
    "..", "..",                 # project root
    "assets", "css",
)

# Explicit load order — controls cascade priority
_LOAD_ORDER = [
    "base.css",
    "typography.css",
    "layout.css",
    "sidebar.css",
    "topbar.css",
    "cards.css",
    "components.css",
    "responsive.css",
    "utilities.css",
]


def _read_css_file(filename: str) -> str:
    path = os.path.normpath(os.path.join(_CSS_DIR, filename))
    if not os.path.isfile(path):
        print(f"CSS FILE MISSING: {path}")
        return f"/* {filename} not found — skipped */\n"
    with open(path, "r", encoding="utf-8") as f:
        return f.read() + "\n"


def get_all_styles() -> str:
    """
    Return all CSS as a single concatenated string.
    Used by page_layout.py to inject into the <style> block.
    """

    parts = [_read_css_file(name) for name in _LOAD_ORDER]

    # Also pick up any extra files not in explicit list
    try:
        all_files = set(os.listdir(os.path.normpath(_CSS_DIR)))
        listed = set(_LOAD_ORDER)

        extras = sorted(
            f for f in all_files
            if f.endswith(".css") and f not in listed
        )

        for extra in extras:
            parts.append(_read_css_file(extra))

    except FileNotFoundError:
        pass

    variables = get_css_variables()

    return f"""
{variables}

{"".join(parts)}
"""

def load_all_css() -> None:
    """
    Inject all CSS into the Streamlit host page (hides Streamlit chrome).
    Call once from app.py before rendering the iframe shell.
    """
    css = get_all_styles()
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)