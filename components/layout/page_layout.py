"""
components/layout/page_layout.py
─────────────────────────────────
Enterprise workspace shell renderer.

Assembles:
- topbar
- runtime widget region
- workspace HTML

Sidebar is rendered separately via native Streamlit.

Rendering transport:
- st.html() for Streamlit >= 1.31
- components.html() fallback for older versions

All CSS is sourced from core/styling/css_loader.
"""

from __future__ import annotations

from typing import Callable

import streamlit as st

from components.topbar.topbar import get_topbar_html
from core.styling.css_loader import get_all_styles


# ════════════════════════════════════════════════════════════════════
# MAIN LAYOUT RENDERER
# ════════════════════════════════════════════════════════════════════

def render_page_layout(
    content_renderer: Callable[[], str],
    render_runtime_widgets: Callable[[], None] | None = None,
) -> None:
    """
    Build and render the enterprise workspace shell.

    Parameters
    ----------
    content_renderer : Callable[[], str]
        Zero-arg function that returns workspace HTML.

    render_runtime_widgets : Callable[[], None] | None
        Optional Streamlit-native runtime widget renderer.
        Used for uploads, buttons, dialogs, etc.
    """

    # ───────────────────────────────────────────────────────────────
    # RUNTIME WIDGET REGION
    # Native Streamlit widgets render ABOVE the HTML shell
    # but inside the same layout flow.
    # ───────────────────────────────────────────────────────────────

    if render_runtime_widgets:

        runtime_container = st.container()

        with runtime_container:
            render_runtime_widgets()

    # ───────────────────────────────────────────────────────────────
    # WORKSPACE RENDERING
    # ───────────────────────────────────────────────────────────────

    try:
        workspace_html = content_renderer()

    except Exception:

        import traceback

        workspace_html = f"""
        <div class="placeholder-box">
            <h2>Workspace Rendering Error</h2>

            <pre style="
                padding:16px;
                font-size:14px;
                overflow:auto;
                white-space:pre-wrap;
            ">
{traceback.format_exc()}
            </pre>
        </div>
        """

    # ───────────────────────────────────────────────────────────────
    # FULL HTML SHELL
    # ───────────────────────────────────────────────────────────────

    full_html = f"""
<style>
{get_all_styles()}
</style>

<div class="app-shell">

    <div class="enterprise-main" style="padding-left:32px;">

        {get_topbar_html()}

        <div class="workspace" style="flex:1;overflow-y:auto;padding:24px 40px 32px 0;scroll-behavior:smooth;">
            <div class="workspace-inner" style="width:100%;max-width:1600px;margin:0 auto;">
                {workspace_html}
            </div>
        </div>

    </div>

</div>
"""

    # ───────────────────────────────────────────────────────────────
    # HTML RENDER TRANSPORT
    # ───────────────────────────────────────────────────────────────

    if hasattr(st, "html"):

        st.html(full_html)

    else:

        import streamlit.components.v1 as components

        components.html(
            full_html,
            height=900,
            scrolling=True,
        )