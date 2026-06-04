"""
pages/singapore/payroll/payroll_report_reconciliation.py
─────────────────────────────────────────────────────────
Payroll Report Reconciliation — Page Layer.

Registered in core/routing/page_registry.py under:
  route_key : "payroll_report_reconciliation"
  renderer  : render_payroll_report_reconciliation_page

Architecture compliance
───────────────────────
✅ Zero business logic — all computation delegated to
   core/business/payroll_reconciliation/.
✅ Page layer responsibilities only:
   upload → call services → render KPIs → render results → export.
✅ Fully sequential st.html() / st.* rendering — no placeholders.
✅ get_topbar_html() injected first via st.html();
   shell duplicate hidden via CSS (.app-shell display:none).
✅ Returns "" — consumed by render_page_layout (html string ignored).
✅ Structurally identical to:
   cost_report_generation.py · e_banking_file_creation.py ·
   edb_report_creation.py · headcount_runtime.py ·
   payroll_input_creation.py · variance_runtime.py ·
   head_count_report_from_mpc.py
"""

from __future__ import annotations

import streamlit as st

from components.topbar.topbar             import get_topbar_html
from components.layout.section_header    import render_page_header, render_section_header
from components.layout.content_container import render_content_container
from components.cards.kpi_card           import render_kpi_grid

from core.business_logic.payroll_reconciliation import (
    PayrollReconciliationEngine,
    validate_uploads,
    generate_analytics,
    generate_export,
    get_state,
    update_state,
    reset_state,
    append_audit_event,
)
from core.business_logic.payroll_reconciliation.constants import (
    DEFAULT_COUNTRY,
    WORKFLOW_ID,
)
from core.business_logic.payroll_reconciliation.styles import PAGE_CSS


# ════════════════════════════════════════════════════════════════════
# PAGE RENDERER  (registered entry point)
# ════════════════════════════════════════════════════════════════════

def render_payroll_report_reconciliation_page(ctx: dict | None = None) -> str:
    """
    Payroll Report Reconciliation — Enterprise Operational Workspace.

    Entry point registered in core/routing/page_registry.py.

    Renders sequentially using direct st.html() / st.* calls.
    The render_page_layout shell is suppressed via CSS
    (.app-shell display:none).

    Workflow
    ────────
    1. Inject PAGE_CSS + topbar.
    2. Render page header + Upload Runtime widgets.
    3. On "Run Reconciliation":
         validate_uploads → PayrollReconciliationEngine.run →
         generate_analytics → generate_export
    4. Render governance panel, KPI groups, bridge, exception register,
       audit timeline, and export button.
    """
    country_code: str = (ctx or {}).get("country_code", DEFAULT_COUNTRY)

    # ── 1. CSS + topbar ──────────────────────────────────────────────
    st.html(PAGE_CSS)
    st.html(get_topbar_html())

    # ── 2. Page header ───────────────────────────────────────────────
    st.html(render_page_header(
        title="Payroll Report Reconciliation",
        subtitle=(
            "Period-over-period payroll reconciliation · "
            "Headcount, gross, net, CPF, treasury & proration validation"
        ),
        breadcrumbs=[
            ("Payroll",                       "payroll"),
            ("Payroll Report Reconciliation", "payroll_report_reconciliation"),
        ],
        icon="🔍",
    ))

    # ── 3. Upload Runtime ────────────────────────────────────────────
    st.html(render_section_header(
        "Upload Runtime",
        "Upload the prior and current period payroll exports",
    ))

    col1, col2 = st.columns(2)
    with col1:
        prior_file = st.file_uploader(
            "📂 Previous Payroll Period",
            type=["xlsx", "xls", "csv"],
            key=f"{WORKFLOW_ID}_prior",
            help="PAY HISTORY BY EMPLOYEE export — prior period",
        )
    with col2:
        current_file = st.file_uploader(
            "📂 Current Payroll Period",
            type=["xlsx", "xls", "csv"],
            key=f"{WORKFLOW_ID}_current",
            help="PAY HISTORY BY EMPLOYEE export — current period",
        )

    # Detect new uploads → reset state to prevent stale results
    state        = get_state()
    prior_name   = getattr(prior_file,   "name", "")
    current_name = getattr(current_file, "name", "")

    if prior_name != state.prior_filename or current_name != state.current_filename:
        reset_state()
        update_state(
            prior_file=prior_file,
            current_file=current_file,
            prior_filename=prior_name,
            current_filename=current_name,
            country_code=country_code,
        )
        if prior_file or current_file:
            append_audit_event(
                "UPLOAD",
                f"Prior: {prior_name or '—'} · Current: {current_name or '—'}",
                "INFO",
            )

    state = get_state()

    # ── 4. Run button ────────────────────────────────────────────────
    run_reconciliation = False
    if prior_file and current_file:
        run_reconciliation = st.button(
            "▶ Run Reconciliation",
            key=f"{WORKFLOW_ID}_run",
            type="primary",
        )

    # ── 5. Validation + Reconciliation Runtime ───────────────────────
    if run_reconciliation or (
        state.reconciliation_result is not None and not run_reconciliation
    ):
        if run_reconciliation:
            with st.spinner("Running validation and reconciliation engines…"):

                # ── Validation Runtime ────────────────────────────────
                val_result, prior_df, current_df = validate_uploads(
                    state.prior_file, state.current_file
                )
                update_state(
                    validation_result=val_result.as_dict(),
                    validation_passed=val_result.passed,
                )

                if val_result.passed and prior_df is not None and current_df is not None:

                    # ── Reconciliation Runtime (12 engines) ───────────
                    engine = PayrollReconciliationEngine(country_code=country_code)
                    recon  = engine.run(prior_df, current_df)
                    update_state(
                        reconciliation_result=recon,
                        workflow_state="RECONCILED",
                    )

                    # ── Analytics Runtime ─────────────────────────────
                    analytics = generate_analytics(recon)
                    update_state(analytics_result=analytics)

                    # ── Export Runtime (pre-generate workbook) ────────
                    period = (
                        str(current_df["PERIOD"].iloc[0]).strip()[:6]
                        if "PERIOD" in current_df.columns else ""
                    )
                    exp_bytes, exp_filename = generate_export(
                        recon, period, country_code
                    )
                    update_state(
                        export_bytes=exp_bytes,
                        export_filename=exp_filename,
                    )

                else:
                    update_state(workflow_state="VALIDATION_FAILED")

            state = get_state()

        # ── Render panels ─────────────────────────────────────────────
        _render_governance_panel(state)

        if state.analytics_result:
            _render_analytics(state)

        if state.reconciliation_result:
            _render_bridge(state)
            _render_exception_register(state)

        _render_audit_timeline(state)

        if state.export_bytes:
            _render_export(state)

    elif not (prior_file and current_file):
        # Idle state — no files uploaded yet
        st.html(render_content_container(
            """
<div style="text-align:center;padding:2rem;color:#94a3b8;">
    <div style="font-size:2.5rem;margin-bottom:12px;">🔍</div>
    <div style="font-size:15px;font-weight:700;color:#64748b;margin-bottom:6px;">
        Upload Required
    </div>
    <div style="font-size:13px;">
        Upload both payroll period files above to begin reconciliation.
    </div>
</div>""",
            title="Reconciliation Runtime",
            subtitle="Awaiting upload",
        ))

    return ""


# ════════════════════════════════════════════════════════════════════
# PANEL RENDERERS
# Render only — no business logic, no formulas, no calculations.
# All data originates from state fields populated by the service layer.
# ════════════════════════════════════════════════════════════════════

def _render_governance_panel(state) -> None:
    """Render the Validation Governance panel from state.validation_result."""
    val = state.validation_result
    if val is None:
        return

    has_issues = val["blocker_errors"] or val["critical_errors"] or val["warnings"]

    if not has_issues:
        st.html(render_content_container(
            '<div class="success-banner">'
            "✅ All validation checks passed. No governance issues detected."
            "</div>",
            title="Validation Governance",
            subtitle="Enterprise validation pipeline",
        ))
        return

    rows_html = ""
    for issue in val["blocker_errors"]:
        rows_html += (
            f'<div class="issue-row blocker">'
            f'<div class="issue-row-title">'
            f"⛔ [{issue['category']}] {issue['message']}"
            f"</div>"
            f'<div class="issue-row-action">→ {issue.get("suggested_action", "")}</div>'
            f"</div>"
        )
    for issue in val["critical_errors"]:
        rows_html += (
            f'<div class="issue-row error">'
            f'<div class="issue-row-title">'
            f"⚠️ [{issue['category']}] {issue['message']}"
            f"</div>"
            f'<div class="issue-row-action">→ {issue.get("suggested_action", "")}</div>'
            f"</div>"
        )
    for issue in val["warnings"]:
        rows_html += (
            f'<div class="issue-row warning">'
            f'<div class="issue-row-title">'
            f"💡 [{issue['category']}] {issue['message']}"
            f"</div>"
            f'<div class="issue-row-action">→ {issue.get("suggested_action", "")}</div>'
            f"</div>"
        )

    parts: list[str] = []
    if val["blocker_errors"]:  parts.append(f"{len(val['blocker_errors'])} blocker(s)")
    if val["critical_errors"]: parts.append(f"{len(val['critical_errors'])} critical")
    if val["warnings"]:        parts.append(f"{len(val['warnings'])} warning(s)")

    st.html(render_content_container(
        rows_html,
        title="Validation Governance",
        subtitle=" · ".join(parts),
    ))


def _render_analytics(state) -> None:
    """Render the four KPI groups produced by generate_analytics()."""
    analytics = state.analytics_result

    st.html(render_section_header("Analytics Runtime", "KPI dashboard"))

    st.html(render_content_container(
        render_kpi_grid(analytics["headcount_kpis"]),
        title="Headcount KPIs",
        subtitle="Population movement — period over period",
    ))
    st.html(render_content_container(
        render_kpi_grid(analytics["payroll_kpis"]),
        title="Payroll KPIs",
        subtitle="Gross and net wage movement",
    ))
    st.html(render_content_container(
        render_kpi_grid(analytics["control_kpis"]),
        title="Control KPIs",
        subtitle="Reconciliation integrity checks",
    ))
    st.html(render_content_container(
        render_kpi_grid(analytics["risk_kpis"]),
        title="Risk KPIs",
        subtitle="Exception and variance risk indicators",
    ))


def _render_bridge(state) -> None:
    """Render the Payroll Movement Bridge waterfall from engine output."""
    bridge = state.reconciliation_result.get("bridge", [])
    if not bridge:
        return

    rows_html = ""
    last_idx  = len(bridge) - 1
    for i, (label, amount) in enumerate(bridge):
        is_total  = i == 0 or i == last_idx
        amt_class = "positive" if amount >= 0 else "negative"
        row_class = "bridge-row total-row" if is_total else "bridge-row"
        rows_html += (
            f'<div class="{row_class}">'
            f"<span>{label}</span>"
            f'<span class="bridge-amount {amt_class}">{amount:+,.2f}</span>'
            f"</div>"
        )

    st.html(render_content_container(
        rows_html,
        title="Payroll Movement Bridge",
        subtitle="Gross wages variance waterfall",
    ))


def _render_exception_register(state) -> None:
    """Render the Exception Register from the collated exceptions DataFrame."""
    recon = state.reconciliation_result
    exc   = recon.get("exceptions")

    if exc is None or exc.empty:
        st.html(render_content_container(
            '<div class="success-banner">'
            "✅ No reconciliation exceptions detected. All checks passed."
            "</div>",
            title="Exception Register",
            subtitle="Reconciliation quality summary",
        ))
        return

    rows_html = ""
    for _, row in exc.head(50).iterrows():
        sev  = row["Severity"]
        css  = "error" if sev == "ERROR" else "warning" if sev == "WARNING" else "info"
        icon = "⛔" if sev == "ERROR" else "⚠️" if sev == "WARNING" else "ℹ️"
        rows_html += (
            f'<div class="issue-row {css}">'
            f'<div class="issue-row-title">'
            f"{icon} [{row['Check']}] {row['Name']} ({row['Emp No']})"
            f"</div>"
            f'<div class="issue-row-action">{row["Detail"]}</div>'
            f"</div>"
        )

    total    = len(exc)
    shown    = min(50, total)
    subtitle = f"{total} exception(s) · Showing first {shown}"
    if total > shown:
        subtitle += " — full list in export"

    st.html(render_content_container(
        rows_html,
        title="Exception Register",
        subtitle=subtitle,
    ))


def _render_audit_timeline(state) -> None:
    """Render the immutable audit timeline from state.audit_events."""
    events = state.audit_events

    if not events:
        st.html(render_content_container(
            '<div class="audit-placeholder">'
            '<div class="audit-placeholder-title">Audit Timeline — Reserved</div>'
            "<div>Events will appear here after the reconciliation pipeline runs.</div>"
            "</div>",
            title="Audit Timeline",
            subtitle="Immutable runtime action history",
        ))
        return

    rows_html = "".join(
        f'<div class="audit-entry">'
        f'<span class="audit-ts">{e["timestamp"]}</span>'
        f'<span class="audit-event">{e["event"]}</span>'
        f'<span class="audit-detail">{e["detail"]}</span>'
        f"</div>"
        for e in events
    )
    st.html(render_content_container(
        rows_html,
        title="Audit Timeline",
        subtitle="Immutable runtime action history",
    ))


def _render_export(state) -> None:
    """Render the Export Runtime panel and st.download_button."""
    recon = state.reconciliation_result

    st.html(render_content_container(
        f"""
<div style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;">
    <div style="font-size:2.4rem;line-height:1;flex-shrink:0;">🔍</div>
    <div style="flex:1;min-width:220px;">
        <div style="font-size:15px;font-weight:700;color:#0f172a;margin-bottom:4px;">
            {state.export_filename}
        </div>
        <div style="font-size:12px;color:#64748b;line-height:1.55;">
            11-sheet workbook · Executive summary · Exception register ·
            CPF compliance audit · Control totals
        </div>
    </div>
    <div style="text-align:center;">
        <div style="font-size:18px;font-weight:800;color:#1d4ed8;">
            {recon["counts"]["closing"]:,}
        </div>
        <div style="font-size:10px;text-transform:uppercase;letter-spacing:.07em;color:#94a3b8;">
            Employees
        </div>
    </div>
</div>
""",
        title="Export Runtime",
        subtitle="Reconciliation workbook — ready for download",
    ))

    st.download_button(
        label="⬇ Download Reconciliation Workbook",
        data=state.export_bytes,
        file_name=state.export_filename,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=f"{WORKFLOW_ID}_download",
    )
