"""
core/business/payroll_reconciliation/styles.py
─────────────────────────────────────────
Page-scoped CSS for the Payroll Reconciliation module.

Matches the visual language of e_banking_file_creation.py and
edb_report_creation.py exactly. Inject via st.html() at the top
of the page render sequence.
"""

from __future__ import annotations


PAGE_CSS: str = """
<style>

/* ── Collapse the shell rendered by render_page_layout ────────────── */
.app-shell {
    display: none !important;
}

/* ── File uploader ─────────────────────────────────────────────────── */
.stFileUploader {
    background: transparent !important;
    border: none !important;
    padding: 0 !important;
    margin-bottom: 1rem !important;
}

/* ── Uploader label — title text above the dropzone box ───────────── */
.stFileUploader label,
.stFileUploader label *,
.stFileUploader [data-testid="stWidgetLabel"],
.stFileUploader [data-testid="stWidgetLabel"] *,
.stFileUploader > div > label,
.stFileUploader > div > label p,
.stFileUploader > div > label span {
    color: #1e293b !important;
    font-weight: 600 !important;
    font-size: 0.95rem !important;
}

[data-testid="stFileUploaderDropzone"] {
    background: linear-gradient(180deg, #f8fbff 0%, #eef5ff 100%) !important;
    border: 2px dashed #93c5fd !important;
    border-radius: 14px !important;
    padding: 1.25rem 1.5rem !important;
    min-height: 110px !important;
    transition: all 0.2s ease !important;
    display: flex !important;
    align-items: center !important;
    justify-content: space-between !important;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04) !important;
}

[data-testid="stFileUploaderDropzone"]:hover {
    border-color: #3b82f6 !important;
    background: linear-gradient(180deg, #eff6ff 0%, #dbeafe 100%) !important;
    box-shadow: 0 6px 18px rgba(37, 99, 235, 0.08) !important;
}

/* ── Dropzone text visibility ─────────────────────────────────────── */

/* Broad catch-all: override any near-white/transparent inherited colours */
[data-testid="stFileUploaderDropzone"] * {
    color: #334155 !important;
}

/* Primary instruction text — all block/inline elements */
[data-testid="stFileUploaderDropzone"] p,
[data-testid="stFileUploaderDropzone"] span,
[data-testid="stFileUploaderDropzone"] div {
    color: #334155 !important;
    font-weight: 600 !important;
}

/* "Drag and drop file here" — largest, boldest */
[data-testid="stFileUploaderDropzoneInstructions"] > div > span {
    color: #334155 !important;
    font-weight: 700 !important;
    font-size: 15px !important;
}

/* Secondary line: size limit / format hint */
[data-testid="stFileUploaderDropzone"] small,
[data-testid="stFileUploaderDropzoneInstructions"] small {
    color: #64748b !important;
    font-weight: 500 !important;
}

/* File-type / format text */
[data-testid="stFileUploaderDropzone"] em {
    color: #475569 !important;
    font-weight: 500 !important;
}

/* Hover state — slightly darker so contrast is maintained */
[data-testid="stFileUploaderDropzone"]:hover *  { color: #1e293b !important; }
[data-testid="stFileUploaderDropzone"]:hover small { color: #475569 !important; }

[data-testid="stFileUploaderDropzone"] svg {
    fill: #2563eb !important;
    color: #2563eb !important;
    width: 42px !important;
    height: 42px !important;
    margin-right: 1rem !important;
}

[data-testid="stBaseButton-secondary"] {
    background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%) !important;
    color: white !important;
    border: none !important;
    border-radius: 12px !important;
    font-weight: 600 !important;
    font-size: 0.92rem !important;
    padding: 0.7rem 1.25rem !important;
    min-height: 44px !important;
    box-shadow: 0 4px 14px rgba(37, 99, 235, 0.22) !important;
    transition: all 0.2s ease !important;
}

[data-testid="stBaseButton-secondary"]:hover {
    background: linear-gradient(135deg, #1d4ed8 0%, #1e40af 100%) !important;
    transform: translateY(-1px);
    box-shadow: 0 6px 18px rgba(37, 99, 235, 0.30) !important;
}

[data-testid="stFileUploaderFile"] {
    background: #f8fafc !important;
    border: 1px solid #dbe3ef !important;
    border-radius: 14px !important;
    padding: 0.85rem 1rem !important;
    margin-top: 0.75rem !important;
    box-shadow: 0 1px 4px rgba(15, 23, 42, 0.03) !important;
}

[data-testid="stDownloadButton"] > button {
    background: linear-gradient(135deg, #059669 0%, #047857 100%) !important;
    color: white !important;
    border: none !important;
    border-radius: 12px !important;
    font-weight: 600 !important;
    font-size: 0.92rem !important;
    padding: 0.7rem 1.5rem !important;
    min-height: 44px !important;
    box-shadow: 0 4px 14px rgba(5, 150, 105, 0.25) !important;
    transition: all 0.2s ease !important;
}

[data-testid="stDownloadButton"] > button:hover {
    background: linear-gradient(135deg, #047857 0%, #065f46 100%) !important;
    transform: translateY(-1px);
    box-shadow: 0 6px 18px rgba(5, 150, 105, 0.35) !important;
}

/* ── Workflow state pills ─────────────────────────────────────────── */
.workflow-state-pill {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 6px 18px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.3px;
}
.workflow-state-pill.failed   { background:#fef2f2; color:#b91c1c; border:1px solid #fecaca; }
.workflow-state-pill.review   { background:#fffbeb; color:#92400e; border:1px solid #fde68a; }
.workflow-state-pill.approved { background:#ecfdf5; color:#065f46; border:1px solid #6ee7b7; }

/* ── Issue rows ──────────────────────────────────────────────────── */
.issue-row {
    padding: 10px 14px;
    border-radius: 10px;
    margin-bottom: 8px;
    font-size: 13px;
    line-height: 1.55;
}
.issue-row.blocker  { background:#fef2f2; border-left:4px solid #ef4444; }
.issue-row.error    { background:#fff7ed; border-left:4px solid #f97316; }
.issue-row.warning  { background:#fffbeb; border-left:4px solid #f59e0b; }
.issue-row.info     { background:#eff6ff; border-left:4px solid #3b82f6; }
.issue-row-title    { font-weight:700; margin-bottom:3px; }
.issue-row-action   { font-size:12px; color:#6b7280; margin-top:4px; }

/* ── Success / error banners ─────────────────────────────────────── */
.success-banner {
    padding:1rem 1.25rem; border-radius:14px;
    background:#ecfdf3; border:1px solid #b7ebc6;
    color:#067647; font-weight:600;
}
.error-banner {
    padding:1rem 1.25rem; border-radius:14px;
    background:#fef3f2; border:1px solid #f7c3c0;
    color:#b42318; font-weight:600;
}

/* ── Audit timeline ──────────────────────────────────────────────── */
.audit-entry {
    display:flex; gap:14px; padding:8px 0;
    border-bottom:1px solid #f1f5f9; font-size:12.5px;
}
.audit-ts     { color:#94a3b8; font-family:monospace; min-width:80px; }
.audit-event  { color:#2563eb; font-weight:700; min-width:140px; }
.audit-detail { color:#475569; }

/* ── Bridge table ────────────────────────────────────────────────── */
.bridge-row {
    display:flex; justify-content:space-between;
    padding:6px 12px; border-radius:8px; font-size:13px;
}
.bridge-row:nth-child(odd)  { background:#f8fafc; }
.bridge-row.total-row       { border-top:2px solid #1d4ed8; font-weight:700; margin-top:4px; }
.bridge-amount.positive     { color:#065f46; font-weight:600; }
.bridge-amount.negative     { color:#991b1b; font-weight:600; }

/* ── Audit placeholder ───────────────────────────────────────────── */
.audit-placeholder {
    padding:2.5rem; border-radius:14px;
    border:2px dashed #e2e8f0;
    text-align:center; color:#94a3b8; font-size:13px;
}
.audit-placeholder-title {
    font-size:15px; font-weight:700; color:#64748b; margin-bottom:6px;
}

</style>
"""