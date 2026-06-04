"""
core/orchestration/upload_runtime.py
──────────────────────────────────────
Upload orchestration runtime.

Manages the full upload intake lifecycle:
  - File ingestion and UploadRecord creation
  - Metadata extraction (row count, file type, size)
  - Workflow linkage
  - Adapter routing (country + provider → adapter class)
  - Row normalization via the adapter layer
  - Session persistence of UploadRecord

Integration points
──────────────────
- adapter_registry    : routes (country, provider) → BasePayrollAdapter
- shared.models.upload: UploadRecord data model
- WorkflowRuntime     : provides workflow_id context
- ValidationRuntime   : receives normalized rows for pipeline execution

Design rules
────────────
- NO payroll calculations.
- NO business logic.
- NO permanent persistence — all state via Streamlit session_state.
- Returns structured result dicts (plain dicts, no object coupling).
"""

from __future__ import annotations

import io
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from shared.models.upload import UploadRecord, UploadStatus


# ════════════════════════════════════════════════════════════════════
# SESSION STORE  — in-process UploadRecord registry
# ════════════════════════════════════════════════════════════════════

class UploadSessionStore:
    """
    In-process registry of UploadRecord instances for the current session.

    Held in Streamlit session_state by UploadRuntime.
    Provides indexed lookup by upload_id, workflow_id, and payroll_cycle.
    """

    def __init__(self) -> None:
        self._records: dict[str, UploadRecord] = {}
        self._by_workflow: dict[str, list[str]] = {}   # workflow_id → [upload_ids]

    def add(self, record: UploadRecord) -> None:
        self._records[record.upload_id] = record
        wf = record.workflow_id
        if wf:
            self._by_workflow.setdefault(wf, []).append(record.upload_id)

    def get(self, upload_id: str) -> Optional[UploadRecord]:
        return self._records.get(upload_id)

    def get_by_workflow(self, workflow_id: str) -> list[UploadRecord]:
        ids = self._by_workflow.get(workflow_id, [])
        return [self._records[uid] for uid in ids if uid in self._records]

    def update_status(self, upload_id: str, status: UploadStatus) -> None:
        rec = self._records.get(upload_id)
        if rec:
            rec.upload_status = status

    def all_records(self) -> list[UploadRecord]:
        return list(self._records.values())

    def clear(self) -> None:
        self._records.clear()
        self._by_workflow.clear()


# ════════════════════════════════════════════════════════════════════
# UPLOAD RESULT  — returned from every UploadRuntime operation
# ════════════════════════════════════════════════════════════════════

@dataclass
class UploadResult:
    """
    Structured result returned by UploadRuntime.ingest().

    Always returned — check .success before consuming .normalized_rows.
    """
    success:          bool
    upload_id:        str                       = ""
    upload_record:    Optional[UploadRecord]    = None

    # File metadata extracted during ingestion
    filename:         str                       = ""
    file_extension:   str                       = ""
    file_size_bytes:  int                       = 0
    row_count:        int                       = 0
    column_names:     list[str]                 = field(default_factory=list)

    # Raw rows (list of header→value dicts)
    raw_rows:         list[dict[str, Any]]      = field(default_factory=list)

    # Normalized domain model instances (adapter output)
    normalized_rows:  list[Any]                 = field(default_factory=list)

    # Adapter metadata
    adapter_class:    str                       = ""
    country_code:     str                       = ""
    provider_name:    str                       = ""

    # Error state
    error_message:    str                       = ""

    def to_dict(self) -> dict:
        return {
            "success":         self.success,
            "upload_id":       self.upload_id,
            "filename":        self.filename,
            "file_extension":  self.file_extension,
            "file_size_bytes": self.file_size_bytes,
            "row_count":       self.row_count,
            "column_names":    self.column_names,
            "adapter_class":   self.adapter_class,
            "country_code":    self.country_code,
            "provider_name":   self.provider_name,
            "error_message":   self.error_message,
            "upload_record":   self.upload_record.to_dict() if self.upload_record else None,
        }


# ════════════════════════════════════════════════════════════════════
# UPLOAD RUNTIME
# ════════════════════════════════════════════════════════════════════

class UploadRuntime:
    """
    Orchestrates the upload intake pipeline.

    Responsibilities:
      1. Create and register an UploadRecord in session.
      2. Parse raw file bytes into column names + row dicts.
      3. Route to the correct country adapter and normalize rows.
      4. Return a structured UploadResult for downstream runtimes.

    Instantiated by RuntimeController. Stateless between calls;
    all session state held in the injected UploadSessionStore.
    """

    def __init__(self, store: UploadSessionStore) -> None:
        self._store = store

    # ════════════════════════════════════════════════════════════════
    # PRIMARY ENTRY POINT
    # ════════════════════════════════════════════════════════════════

    def ingest(
        self,
        *,
        file_bytes:      bytes,
        filename:        str,
        workflow_id:     str,
        country_code:    str,
        provider_name:   str,
        record_type:     str              = "payroll",   # payroll | employee | leave
        payroll_cycle:   Optional[str]    = None,
        company_id:      str              = "",
        uploaded_by:     str              = "",
        schema_version:  str              = "1.0",
    ) -> UploadResult:
        """
        Ingest a raw uploaded file and normalize its records.

        Parameters
        ----------
        file_bytes    : Raw file content as bytes.
        filename      : Original filename (e.g. "payroll_july.csv").
        workflow_id   : Active workflow this upload belongs to.
        country_code  : ISO 3166-1 alpha-3 (e.g. "SGP", "IDN").
        provider_name : Payroll provider name (e.g. "Talenox", "Gadjian").
        record_type   : Type of records in the file.
        payroll_cycle : YYYY-MM string if applicable.
        company_id    : Legal entity identifier.
        uploaded_by   : User identifier for audit trail.
        schema_version: Contract schema version.

        Returns
        -------
        UploadResult — always returned; check .success flag.
        """
        upload_id     = str(uuid.uuid4())
        file_ext      = _extract_extension(filename)
        file_size     = len(file_bytes)

        # ── Create UploadRecord immediately (pending state) ────────
        record = UploadRecord(
            upload_id        = upload_id,
            filename         = filename,
            original_filename= filename,
            file_type        = file_ext,
            file_size_bytes  = file_size,
            upload_status    = UploadStatus.PROCESSING,
            workflow_id      = workflow_id,
            country          = country_code,
            payroll_cycle    = payroll_cycle,
            company_id       = company_id,
            payroll_provider = provider_name,
            upload_time      = datetime.now(timezone.utc),
            uploaded_by      = uploaded_by,
            schema_version   = schema_version,
        )
        self._store.add(record)

        # ── Parse file into raw rows ───────────────────────────────
        try:
            columns, raw_rows = _parse_file(file_bytes, file_ext, filename)
        except Exception as exc:
            self._store.update_status(upload_id, UploadStatus.FAILED)
            return UploadResult(
                success       = False,
                upload_id     = upload_id,
                upload_record = record,
                filename      = filename,
                file_extension= file_ext,
                file_size_bytes= file_size,
                error_message = f"File parsing failed: {exc}",
            )

        record.row_count = len(raw_rows)

        # ── Route to adapter and normalize ─────────────────────────
        try:
            adapter, normalized = _normalize_via_adapter(
                raw_rows, country_code, provider_name, record_type
            )
            adapter_class = adapter.__class__.__name__
            
        except KeyError as exc:
            # Adapter not registered — still usable as raw rows
            adapter_class = "none"
            normalized    = []
            # Non-fatal: raw rows are still returned for validation
        except Exception as exc:
            self._store.update_status(upload_id, UploadStatus.FAILED)
            return UploadResult(
                success        = False,
                upload_id      = upload_id,
                upload_record  = record,
                filename       = filename,
                file_extension = file_ext,
                file_size_bytes= file_size,
                row_count      = len(raw_rows),
                column_names   = columns,
                raw_rows       = raw_rows,
                error_message  = f"Adapter normalization failed: {exc}",
            )

        # ── Mark VALIDATED (structurally ingested) ─────────────────
        # Full validation status set downstream by ValidationRuntime
        self._store.update_status(upload_id, UploadStatus.VALIDATED)
        record.validated_at = datetime.now(timezone.utc)

        

        return UploadResult(
            success         = True,
            upload_id       = upload_id,
            upload_record   = record,
            filename        = filename,
            file_extension  = file_ext,
            file_size_bytes = file_size,
            row_count       = len(raw_rows),
            column_names    = columns,
            raw_rows        = raw_rows,
            normalized_rows = normalized,
            adapter_class   = adapter_class,
            country_code    = country_code,
            provider_name   = provider_name,
        )

    # ════════════════════════════════════════════════════════════════
    # RECORD MANAGEMENT
    # ════════════════════════════════════════════════════════════════

    def get_record(self, upload_id: str) -> Optional[UploadRecord]:
        """Return an UploadRecord by ID, or None."""
        return self._store.get(upload_id)

    def get_records_for_workflow(self, workflow_id: str) -> list[UploadRecord]:
        """Return all upload records for a workflow."""
        return self._store.get_by_workflow(workflow_id)

    def get_upload_dicts_for_workflow(self, workflow_id: str) -> list[dict]:
        """Return serialised UploadRecord dicts for a workflow (for preview)."""
        return [r.to_dict() for r in self.get_records_for_workflow(workflow_id)]

    def mark_failed(self, upload_id: str) -> None:
        self._store.update_status(upload_id, UploadStatus.FAILED)

    def all_records(self) -> list[UploadRecord]:
        return self._store.all_records()

    def all_dicts(self) -> list[dict]:
        return [r.to_dict() for r in self.all_records()]


# ════════════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ════════════════════════════════════════════════════════════════════

def _extract_extension(filename: str) -> str:
    """Return lowercase extension without dot."""
    if "." in filename:
        return filename.rsplit(".", 1)[-1].lower()
    return ""


def _parse_file(
    file_bytes: bytes,
    file_ext:   str,
    filename:   str,
) -> tuple[list[str], list[dict[str, Any]]]:
    """
    Parse file bytes into (column_names, row_dicts).

    Supports CSV, XLS, and XLSX. Raises on unsupported types.
    Returns empty rows list for empty files without raising.
    """
    if file_ext == "csv":
        return _parse_csv(file_bytes)
    elif file_ext in ("xlsx", "xls"):
        return _parse_excel(file_bytes, file_ext)
    else:
        raise ValueError(
            f"Unsupported file type '.{file_ext}'. "
            "Supported: csv, xlsx, xls."
        )


def _parse_csv(
    file_bytes: bytes,
) -> tuple[list[str], list[dict[str, Any]]]:

    import csv

    # ─────────────────────────────────────────────
    # Decode
    # ─────────────────────────────────────────────
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            text = file_bytes.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = file_bytes.decode("latin-1", errors="replace")

    # ─────────────────────────────────────────────
    # Read all rows first
    # ─────────────────────────────────────────────
    raw_lines = list(csv.reader(io.StringIO(text)))

    # ─────────────────────────────────────────────
    # Detect actual header row
    # ─────────────────────────────────────────────
    header_row_idx = None

    expected_keywords = [
        "employee",
        "salary",
        "gross",
        "net",
        "cpf",
        "payment",
    ]

    for idx, row in enumerate(raw_lines):

        joined = " ".join(str(c).lower() for c in row if c)

        matches = sum(
            1 for keyword in expected_keywords
            if keyword in joined
        )

        if matches >= 2:
            header_row_idx = idx
            break

    if header_row_idx is None:
        raise ValueError(
            "Could not detect payroll header row."
        )

    # ─────────────────────────────────────────────
    # Build normalized table
    # ─────────────────────────────────────────────
    headers = [
        str(h).strip()
        for h in raw_lines[header_row_idx]
    ]

    data_rows = raw_lines[header_row_idx + 1:]

    records = []

    for row in data_rows:

        if not any(row):
            continue

        record = {
            headers[i]: row[i] if i < len(row) else None
            for i in range(len(headers))
        }

        records.append(record)

    return headers, records

def _parse_excel(
    file_bytes: bytes,
    file_ext: str,
) -> tuple[list[str], list[dict[str, Any]]]:

    try:
        import openpyxl

        wb = openpyxl.load_workbook(
            io.BytesIO(file_bytes),
            data_only=True,
        )

        ws = wb.active

        rows_raw = list(ws.iter_rows(values_only=True))

        if not rows_raw:
            return [], []

        # ═══════════════════════════════════════
        # Detect actual payroll header row
        # ═══════════════════════════════════════

        header_row_idx = None

        expected_columns = [
            "EMP NO",
            "EMP NAME",
            "BASIC SALARY",
            "GROSS WAGES",
            "NETT WAGES",
        ]

        for idx, row in enumerate(rows_raw):

            row_values = [
                str(cell).strip().upper()
                for cell in row
                if cell is not None
            ]

            matches = sum(
                1
                for col in expected_columns
                if col in row_values
            )

            if matches >= 3:
                header_row_idx = idx
                break

        if header_row_idx is None:
            raise ValueError(
                "Could not detect payroll header row."
            )

        # ═══════════════════════════════════════
        # Build headers
        # ═══════════════════════════════════════

        headers = [
            str(c).strip()
            if c is not None else ""
            for c in rows_raw[header_row_idx]
        ]

        # ═══════════════════════════════════════
        # Build records
        # ═══════════════════════════════════════

        records = []

        for row in rows_raw[header_row_idx + 1:]:

            # Skip fully empty rows
            if not any(cell is not None for cell in row):
                continue

            record = {
                headers[i]: row[i] if i < len(row) else None
                for i in range(len(headers))
                if headers[i]
            }

            records.append(record)

        return headers, records

    except ImportError:
        raise ImportError(
            "openpyxl is required for Excel file parsing. "
            "Install with: pip install openpyxl"
        )

def _normalize_via_adapter(
    raw_rows: list[dict[str, Any]],
    country_code: str,
    provider: str,
    record_type: str,
) -> tuple[Any, list[Any]]:
    """
    Route raw rows through the appropriate country adapter.

    Returns (adapter_instance, normalized_records).
    Raises KeyError if no adapter is registered.
    """

    from countries.adapter_registry import get_adapter

    adapter = get_adapter(country_code, provider)

    if record_type == "payroll":
        normalize_fn = adapter.normalize_payroll_batch

    elif record_type == "employee":
        normalize_fn = adapter.normalize_employee_batch

    elif record_type == "leave":
        normalize_fn = adapter.normalize_leave_batch

    else:
        raise ValueError(
            f"Unknown record_type '{record_type}'. "
            "Supported: payroll, employee, leave."
        )

    normalized = normalize_fn(raw_rows)

    return adapter, normalized
