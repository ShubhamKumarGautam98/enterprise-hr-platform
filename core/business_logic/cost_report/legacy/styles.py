"""
Cost Report Module — styles.py
================================
All CSS and HTML rendering helpers for the Cost Report module.

Design system: inherits 100% of Reconciliation visual DNA via .cr-* CSS classes.
No logic here — presentation only.

Public API (imported by ui.py and preview.py):
    inject_css()
    banner(msg, kind)
    divider()
    empty_state(title, body)
    export_panel(title)
    hero_header(icon, title, subtitle, pills)
    insight_card(title, body, severity)
    kpi_row(metrics)
    override_note(msg)
    period_badge(label)
    review_card(title, subtitle, tag, money_lines)
    section_label(text)
    sidebar_header()
    smart_review_intro(n_insights, summary)
"""
from __future__ import annotations

import streamlit as st

# ── Banner kind → colours ─────────────────────────────────────────────────────
_BANNER_STYLES: dict[str, dict] = {
    "ok": {
        "bg":     "#F0FDF4",
        "border": "#16A34A",
        "color":  "#14532D",
    },
    "err": {
        "bg":     "#FEF2F2",
        "border": "#DC2626",
        "color":  "#7F1D1D",
    },
    "flag": {
        "bg":     "#FFFBEB",
        "border": "#D97706",
        "color":  "#78350F",
    },
    "warn": {
        "bg":     "#FFFBEB",
        "border": "#D97706",
        "color":  "#78350F",
    },
    "info": {
        "bg":     "#EFF6FF",
        "border": "#2563EB",
        "color":  "#1E3A8A",
    },
}

# ── Insight severity → colours ────────────────────────────────────────────────
_INSIGHT_STYLES: dict[str, dict] = {
    "high": {
        "bg":        "#FEF2F2",
        "border":    "#DC2626",
        "tag_bg":    "#FEE2E2",
        "tag_color": "#991B1B",
        "tag_label": "HIGH",
    },
    "medium": {
        "bg":        "#FFFBEB",
        "border":    "#D97706",
        "tag_bg":    "#FEF3C7",
        "tag_color": "#78350F",
        "tag_label": "MEDIUM",
    },
    "low": {
        "bg":        "#EFF6FF",
        "border":    "#2563EB",
        "tag_bg":    "#DBEAFE",
        "tag_color": "#1E3A8A",
        "tag_label": "LOW",
    },
}

# ── CSS ───────────────────────────────────────────────────────────────────────
_CR_CSS = """
/* ═══════════════════════════════════════════════════════════════════════
   COST REPORT MODULE — CSS
   All .cr-* classes mirror Reconciliation proportions 1:1.
   Tokens shared with platform :root block in the global styles.py.
═══════════════════════════════════════════════════════════════════════ */


/* ── Hero Banner ─────────────────────────────────────────────────────── */
.cr-hero {
    background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 45%, #2563eb 100%);
    border-radius: 24px;
    padding: 38px 48px 36px 48px;
    margin-bottom: 28px;
    position: relative;
    overflow: hidden;
    box-shadow: 0 20px 45px rgba(15,23,42,0.10), 0 0 0 1px rgba(255,255,255,0.06) inset;
}
.cr-hero::before {
    content: '';
    position: absolute;
    top: -60px; right: -60px;
    width: min(320px, 28vw);
    height: min(320px, 28vw);
    background: radial-gradient(circle, rgba(99,179,237,0.14) 0%, transparent 70%);
    border-radius: 50%;
    pointer-events: none;
}
.cr-hero::after {
    content: '';
    position: absolute;
    bottom: -80px; left: 30%;
    width: min(280px, 24vw);
    height: min(280px, 24vw);
    background: radial-gradient(circle, rgba(37,99,235,0.18) 0%, transparent 70%);
    border-radius: 50%;
    pointer-events: none;
}

/* ── Hero Eyebrow ────────────────────────────────────────────────────── */
.cr-hero-eyebrow {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    background: rgba(255,255,255,0.12);
    border: 1px solid rgba(255,255,255,0.18);
    border-radius: 999px;
    padding: 5px 14px 5px 10px;
    font-size: 11px;
    font-weight: 700;
    color: rgba(255,255,255,0.88);
    letter-spacing: 0.8px;
    text-transform: uppercase;
    margin-bottom: 18px;
    backdrop-filter: blur(8px);
}
.cr-hero-eyebrow-dot {
    width: 7px; height: 7px;
    background: #60A5FA;
    border-radius: 50%;
    display: inline-block;
}

/* ── Hero Title ──────────────────────────────────────────────────────── */
.cr-hero-title {
    font-size: clamp(28px, 2vw, 42px);
    font-weight: 800;
    color: #FFFFFF;
    letter-spacing: -0.7px;
    line-height: 1.1;
    margin: 0 0 10px 0;
}

/* ── Hero Subtitle ───────────────────────────────────────────────────── */
.cr-hero-subtitle {
    font-size: 15px;
    color: rgba(255,255,255,0.65);
    font-weight: 400;
    margin: 0 0 26px 0;
    letter-spacing: 0.1px;
}

/* ── Hero Pills ──────────────────────────────────────────────────────── */
.cr-hero-pills {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
}
.cr-hero-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    background: rgba(255,255,255,0.10);
    border: 1px solid rgba(255,255,255,0.18);
    border-radius: 999px;
    padding: 5px 13px;
    font-size: 12px;
    font-weight: 600;
    color: rgba(255,255,255,0.85);
    backdrop-filter: blur(6px);
}
.cr-hero-pill.ok   { background: rgba(22,163,74,0.22);  border-color: rgba(74,222,128,0.30); }
.cr-hero-pill.warn { background: rgba(217,119,6,0.22);  border-color: rgba(251,191,36,0.30); }
.cr-hero-pill.err  { background: rgba(220,38,38,0.22);  border-color: rgba(248,113,113,0.30); }

/* ── Section Label ───────────────────────────────────────────────────── */
.cr-section-label {
    font-size: 11px;
    font-weight: 700;
    color: #6B7280;
    text-transform: uppercase;
    letter-spacing: 0.9px;
    margin: 24px 0 12px 0;
}

/* ── Period Badge ────────────────────────────────────────────────────── */
.cr-period-badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    background: linear-gradient(135deg, #EEF2FF, #DBEAFE);
    border: 1px solid #C7D2FE;
    border-radius: 999px;
    padding: 5px 16px;
    font-size: 12px;
    font-weight: 700;
    color: #3730A3;
    letter-spacing: 0.3px;
    margin-bottom: 16px;
}

/* ── Divider ─────────────────────────────────────────────────────────── */
.cr-divider {
    height: 1px;
    background: #E5E7EB;
    margin: 20px 0;
    border: none;
}

/* ── Banner ──────────────────────────────────────────────────────────── */
.cr-banner {
    border-radius: 12px;
    border-left-width: 4px;
    border-left-style: solid;
    padding: 13px 18px;
    font-size: 14px;
    font-weight: 500;
    margin-bottom: 14px;
    line-height: 1.55;
}

/* ── Empty State ─────────────────────────────────────────────────────── */
.cr-empty-state {
    text-align: center;
    padding: 52px 32px;
    background: rgba(255,255,255,0.82);
    backdrop-filter: blur(14px);
    border: 1px solid rgba(255,255,255,0.55);
    border-radius: 16px;
    box-shadow: 0 2px 8px rgba(15,23,42,0.06);
    margin-bottom: 18px;
}
.cr-empty-state-icon  { font-size: 2.6rem; margin-bottom: 14px; line-height: 1; }
.cr-empty-state-title { font-size: 1.1rem; font-weight: 700; color: #111827; margin-bottom: 6px; }
.cr-empty-state-body  { font-size: 14px; color: #6B7280; line-height: 1.6; }

/* ── Export Panel ────────────────────────────────────────────────────── */
.cr-export-panel {
    background: rgba(255,255,255,0.82);
    backdrop-filter: blur(14px);
    border: 1px solid rgba(255,255,255,0.55);
    border-radius: 16px;
    padding: 22px 28px 26px 28px;
    margin-bottom: 18px;
    box-shadow: 0 2px 8px rgba(15,23,42,0.06);
}
.cr-export-panel-title {
    font-size: 11px;
    font-weight: 700;
    color: #6B7280;
    text-transform: uppercase;
    letter-spacing: 0.8px;
    margin-bottom: 18px;
    display: flex;
    align-items: center;
    gap: 8px;
}
.cr-export-panel-title::before {
    content: '';
    display: inline-block;
    width: 3px; height: 14px;
    background: #2563EB;
    border-radius: 2px;
}

/* ── Insight Card ────────────────────────────────────────────────────── */
.cr-insight-card {
    border-radius: 14px;
    border-left-width: 4px;
    border-left-style: solid;
    padding: 16px 20px;
    margin-bottom: 12px;
    transition: box-shadow 0.18s, transform 0.15s;
}
.cr-insight-card:hover {
    box-shadow: 0 8px 24px rgba(15,23,42,0.08);
    transform: translateY(-1px);
}
.cr-insight-tag {
    display: inline-block;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 0.6px;
    text-transform: uppercase;
    margin-bottom: 8px;
}
.cr-insight-title { font-size: 13px; font-weight: 700; color: #111827; margin-bottom: 4px; }
.cr-insight-body  { font-size: 13px; color: #374151; line-height: 1.55; }

/* ── Override Note ───────────────────────────────────────────────────── */
.cr-override-note {
    background: linear-gradient(135deg, #F5F3FF, #EDE9FE);
    border: 1px solid #C4B5FD;
    border-radius: 10px;
    padding: 10px 16px;
    font-size: 12px;
    color: #4C1D95;
    font-weight: 500;
    margin-bottom: 10px;
}

/* ── Review Card ─────────────────────────────────────────────────────── */
.cr-review-card {
    background: rgba(255,255,255,0.82);
    backdrop-filter: blur(14px);
    border: 1px solid rgba(255,255,255,0.55);
    border-radius: 16px;
    padding: 18px 22px;
    margin-bottom: 12px;
    min-height: auto;
    height: auto;
    box-shadow: 0 2px 8px rgba(15,23,42,0.06);
    transition: box-shadow 0.18s, transform 0.15s, border-color 0.15s;
    position: relative;
    overflow: hidden;
}
.cr-review-card::before {
    content: '';
    position: absolute;
    top: 0; left: 0;
    width: 100%; height: 3px;
    background: linear-gradient(90deg, #2563eb, #60a5fa);
    opacity: 0;
    transition: opacity 0.2s;
}
.cr-review-card:hover                { box-shadow: 0 8px 24px rgba(15,23,42,0.08); transform: translateY(-1px); border-color: rgba(37,99,235,0.20); }
.cr-review-card:hover::before        { opacity: 1; }
.cr-review-card-title    { font-weight: 700; font-size: 14px; color: #111827; margin-bottom: 4px; }
.cr-review-card-subtitle { color: #6B7280; font-size: 12px; margin-bottom: 10px; }
.cr-review-card-tag {
    display: inline-block;
    background: linear-gradient(135deg, #EEF2FF, #DBEAFE);
    color: #3730A3;
    border-radius: 999px;
    padding: 3px 12px;
    font-size: 11px;
    font-weight: 700;
    margin-bottom: 10px;
    letter-spacing: 0.2px;
    border: 1px solid #C7D2FE;
}
.cr-review-card-money { font-size: 13px; color: #111827; line-height: 1.7; font-variant-numeric: tabular-nums; }

/* ── Smart Review Intro ──────────────────────────────────────────────── */
.cr-smart-review-intro {
    background: rgba(255,255,255,0.82);
    backdrop-filter: blur(14px);
    border: 1px solid rgba(255,255,255,0.55);
    border-radius: 16px;
    padding: 22px 28px;
    margin-bottom: 20px;
    box-shadow: 0 2px 8px rgba(15,23,42,0.06);
    display: flex;
    align-items: flex-start;
    gap: 18px;
}
.cr-smart-review-intro-icon  { font-size: 2rem; line-height: 1; flex-shrink: 0; }
.cr-smart-review-intro-title { font-size: 14px; font-weight: 700; color: #111827; margin-bottom: 4px; }
.cr-smart-review-intro-body  { font-size: 13px; color: #6B7280; line-height: 1.55; }

/* ── Sidebar Header ──────────────────────────────────────────────────── */
.cr-sidebar-header {
    padding: 0 0 18px 0;
    margin-bottom: 4px;
    border-bottom: 1px solid #E5E7EB;
}
.cr-sidebar-header-title { font-size: 13px; font-weight: 800; color: #111827; letter-spacing: -0.2px; margin-bottom: 2px; }
.cr-sidebar-header-sub   { font-size: 11px; color: #6B7280; font-weight: 500; }

/* ── Upload status pills ─────────────────────────────────────────────── */
.cr-upload-status {
    display: inline-block;
    font-size: 12px;
    font-weight: 600;
    border-radius: 999px;
    padding: 3px 12px;
    margin-top: 4px;
    margin-bottom: 6px;
}
.cr-upload-status.ready { background: #F0FDF4; color: #16A34A; border: 1px solid #BBF7D0; }
.cr-upload-status.empty { background: #F9FAFB; color: #9CA3AF; border: 1px solid #E5E7EB; }

/* ── SIDEBAR UPLOADERS — RECONCILIATION STYLE ───────────────────────── */

section[data-testid="stSidebar"]
[data-testid="stFileUploaderDropzone"] {

    background:
        linear-gradient(
            135deg,
            #0F172A 0%,
            #1E3A8A 45%,
            #2563EB 100%
        ) !important;

    border: none !important;

    border-radius: 24px !important;

    min-height: clamp(160px, 18vw, 220px) !important;

    padding: 28px 24px !important;

    display: flex !important;

    align-items: center !important;

    justify-content: center !important;

    box-shadow:
        inset 0 1px 0 rgba(255,255,255,0.08),
        0 10px 30px rgba(37,99,235,0.22) !important;

    transition: all .25s ease !important;
}

/* HOVER */

section[data-testid="stSidebar"]
[data-testid="stFileUploaderDropzone"]:hover {

    transform: translateY(-2px);

    box-shadow:
        inset 0 1px 0 rgba(255,255,255,0.08),
        0 18px 40px rgba(37,99,235,0.32) !important;
}

/* TEXT */

section[data-testid="stSidebar"]
[data-testid="stFileUploaderDropzone"] * {

    color: white !important;

    opacity: 1 !important;

    font-weight: 600 !important;
}

/* BUTTON */

section[data-testid="stSidebar"]
[data-testid="stFileUploaderDropzone"]
[data-testid="stBaseButton-secondary"] {

    background: rgba(255,255,255,0.14) !important;

    border: 1px solid rgba(255,255,255,0.18) !important;

    color: white !important;

    border-radius: 18px !important;

    min-height: 56px !important;

    font-size: clamp(14px, 1vw, 18px) !important;

    font-weight: 700 !important;

    padding: 0 28px !important;

    backdrop-filter: blur(10px) !important;
}

/* BUTTON HOVER */

section[data-testid="stSidebar"]
[data-testid="stFileUploaderDropzone"]
[data-testid="stBaseButton-secondary"]:hover {

    background: rgba(255,255,255,0.22) !important;
}

/* =========================================================
   LAPTOP RESPONSIVENESS
========================================================= */

@media (max-width: 1366px) {

    .cr-hero {
        padding: 30px 32px;
    }

    .cr-hero-title {
        font-size: 34px !important;
    }

    .cr-hero-subtitle {
        font-size: 14px !important;
    }

    .cr-review-card {
        padding: 16px 18px;
    }
}

@media (max-width: 1180px) {

    .cr-hero {
        padding: 24px 24px;
        border-radius: 18px;
    }

    .cr-hero-title {
        font-size: 28px !important;
        line-height: 1.2;
    }

    .cr-hero-subtitle {
        font-size: 13px !important;
    }

    .cr-review-card-title {
        font-size: 13px !important;
    }

    .cr-review-card-subtitle {
        font-size: 11px !important;
    }

    .cr-smart-review-intro {
        padding: 18px 20px;
    }

    .cr-export-panel {
        padding: 18px 20px;
    }

    .cr-empty-state {
        padding: 40px 20px;
    }
}
"""


# ═══════════════════════════════════════════════════════════════════════════════
# PUBLIC HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def inject_css() -> None:
    """Inject the Cost Report module CSS into the Streamlit app."""
    st.markdown(f"<style>{_CR_CSS}</style>", unsafe_allow_html=True)


def banner(msg: str, kind: str = "info") -> None:
    """
    Render a styled notification banner.

    Parameters
    ----------
    msg  : HTML-safe message string. Basic HTML tags (<b>, <br>) are supported.
    kind : "ok" | "err" | "flag" | "warn" | "info"
    """
    s = _BANNER_STYLES.get(kind, _BANNER_STYLES["info"])
    st.markdown(
        f'<div class="cr-banner" style="'
        f'background:{s["bg"]};border-left-color:{s["border"]};color:{s["color"]};">'
        f'{msg}</div>',
        unsafe_allow_html=True,
    )


def divider() -> None:
    """Render a subtle horizontal rule matching Reconciliation rhythm."""
    st.markdown('<hr class="cr-divider">', unsafe_allow_html=True)


def empty_state(title: str = "No data yet", body: str = "") -> None:
    """Full-width empty-state card."""
    st.markdown(
        f'<div class="cr-empty-state">'
        f'<div class="cr-empty-state-icon">📭</div>'
        f'<div class="cr-empty-state-title">{title}</div>'
        f'<div class="cr-empty-state-body">{body}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def export_panel(title: str = "Export") -> None:
    """
    Render the heading card for a download/export section.
    Place Streamlit download buttons directly below this call.
    """
    st.markdown(
        f'<div class="cr-export-panel">'
        f'<div class="cr-export-panel-title">{title}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def hero_header(
    icon: str,
    title: str,
    subtitle: str,
    pills: list[dict] | None = None,
) -> None:
    """
    Render the Cost Report hero banner — visually identical to Reconciliation.

    Parameters
    ----------
    icon     : emoji shown in the eyebrow pill
    title    : main headline text
    subtitle : sub-headline text
    pills    : list of {"label": str, "kind": ""/"ok"/"warn"/"err"}
    """
    pills = pills or []
    pill_html = "".join(
        f'<span class="cr-hero-pill {p.get("kind","")}">{p["label"]}</span>'
        for p in pills
    )
    st.markdown(
        f'<div class="cr-hero">'
        f'  <div class="cr-hero-eyebrow">'
        f'    <span class="cr-hero-eyebrow-dot"></span>'
        f'    {icon}&nbsp;&nbsp;Enterprise HR Operations'
        f'  </div>'
        f'  <div class="cr-hero-title">{title}</div>'
        f'  <div class="cr-hero-subtitle">{subtitle}</div>'
        f'  <div class="cr-hero-pills">{pill_html}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def insight_card(title: str, body: str, severity: str = "low") -> None:
    """
    Render a smart-insight card.

    Parameters
    ----------
    title    : short insight headline
    body     : detail text (HTML-safe)
    severity : "high" | "medium" | "low"
    """
    s = _INSIGHT_STYLES.get(severity, _INSIGHT_STYLES["low"])
    st.markdown(
        f'<div class="cr-insight-card" style="background:{s["bg"]};border-left-color:{s["border"]};">'
        f'  <span class="cr-insight-tag" style="background:{s["tag_bg"]};color:{s["tag_color"]};">'
        f'    {s["tag_label"]}'
        f'  </span>'
        f'  <div class="cr-insight-title">{title}</div>'
        f'  <div class="cr-insight-body">{body}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def kpi_row(metrics: list[tuple]) -> None:
    """
    Render a row of KPI metric cards using st.metric.

    Parameters
    ----------
    metrics : list of (label, value) or (label, value, delta).
              Pass delta=None to omit the delta indicator.
    """
    cols = st.columns(len(metrics))
    for col, item in zip(cols, metrics):
        label = item[0]
        value = item[1]
        delta = item[2] if len(item) > 2 else None
        with col:
            if delta is not None:
                st.metric(label=label, value=value, delta=delta)
            else:
                st.metric(label=label, value=value)


def override_note(msg: str) -> None:
    """Render a purple manual-override annotation note."""
    st.markdown(
        f'<div class="cr-override-note">🟣 {msg}</div>',
        unsafe_allow_html=True,
    )


def period_badge(label: str) -> None:
    """Render a pill badge for a payroll period heading."""
    st.markdown(
        f'<div class="cr-period-badge">📅 {label}</div>',
        unsafe_allow_html=True,
    )


def review_card(
    title: str,
    subtitle: str,
    tag: str,
    money_lines: list[str] | None = None,
) -> None:
    """
    Render a guided-review record card.

    Parameters
    ----------
    title       : employee name or primary identifier
    subtitle    : employee ID, company, cost centre, etc.
    tag         : category tag text (e.g. "Missing in MPC")
    money_lines : list of formatted currency strings shown in the card body
    """
    lines_html = "".join(f"<div>{ln}</div>" for ln in (money_lines or []))
    st.markdown(
        f'<div class="cr-review-card">'
        f'  <div class="cr-review-card-title">{title}</div>'
        f'  <div class="cr-review-card-subtitle">{subtitle}</div>'
        f'  <span class="cr-review-card-tag">{tag}</span>'
        f'  <div class="cr-review-card-money">{lines_html}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def section_label(text: str) -> None:
    """Render an uppercase section label matching Reconciliation hierarchy."""
    st.markdown(
        f'<div class="cr-section-label">{text}</div>',
        unsafe_allow_html=True,
    )


def sidebar_header() -> None:
    """Render the Cost Report sidebar module header."""
    st.markdown(
        '<div class="cr-sidebar-header">'
        '  <div class="cr-sidebar-header-title">📊 Cost Report</div>'
        '  <div class="cr-sidebar-header-sub">Cost Allocation Intelligence</div>'
        '</div>',
        unsafe_allow_html=True,
    )


def smart_review_intro(n_insights: int, summary: dict | None = None) -> None:
    """
    Render the Smart Review Engine introductory card.

    Parameters
    ----------
    n_insights : total number of insights generated
    summary    : dict with optional keys "high", "medium", "low" (counts)
    """
    summary = summary or {}
    high   = summary.get("high",   0)
    medium = summary.get("medium", 0)
    low    = summary.get("low",    0)
    breakdown = (
        f"{high} high &middot; {medium} medium &middot; {low} low"
        if any([high, medium, low])
        else f"{n_insights} insight(s) ready for review"
    )
    st.markdown(
        f'<div class="cr-smart-review-intro">'
        f'  <div class="cr-smart-review-intro-icon">🔍</div>'
        f'  <div>'
        f'    <div class="cr-smart-review-intro-title">'
        f'      Smart Review Engine &mdash; {n_insights} Insight(s) Detected'
        f'    </div>'
        f'    <div class="cr-smart-review-intro-body">'
        f'      {breakdown}<br>'
        f'      Step through each allocation anomaly below. '
        f'      Use the navigation buttons to approve or flag each item.'
        f'    </div>'
        f'  </div>'
        f'</div>',
        unsafe_allow_html=True,
    )