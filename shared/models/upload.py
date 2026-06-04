"""
shared/models/upload.py
────────────────────────
Upload domain model.

Contains upload status enum and the canonical UploadRecord —
the internal tracking record for every file ingested by the platform.

NO business logic. Pure data container.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


# ════════════════════════════════════════════════════════════════════
# UPLOAD ENUMS
# ════════════════════════════════════════════════════════════════════

class UploadStatus(str, Enum):
    PENDING    = "pending"
    PROCESSING = "processing"
    VALIDATED  = "validated"
    FAILED     = "failed"
    ARCHIVED   = "archived"


# ════════════════════════════════════════════════════════════════════
# UPLOAD RECORD
# ════════════════════════════════════════════════════════════════════

@dataclass
class UploadRecord:
    """Canonical internal upload tracking record."""

    upload_id:          str                         = field(default_factory=lambda: str(uuid.uuid4()))
    filename:           str                         = ""
    original_filename:  str                         = ""
    file_type:          str                         = ""    # csv / xlsx / etc.
    file_size_bytes:    int                         = 0
    upload_status:      UploadStatus                = UploadStatus.PENDING
    workflow_id:        str                         = ""
    country:            str                         = ""
    payroll_cycle:      Optional[str]               = None
    company_id:         str                         = ""
    payroll_provider:   str                         = ""
    upload_time:        datetime                    = field(default_factory=lambda: datetime.now(timezone.utc))
    validated_at:       Optional[datetime]          = None
    row_count:          Optional[int]               = None
    error_count:        int                         = 0
    uploaded_by:        str                         = ""
    schema_version:     str                         = "1.0"
    metadata:           dict                        = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "upload_id":            self.upload_id,
            "filename":             self.filename,
            "original_filename":    self.original_filename,
            "file_type":            self.file_type,
            "file_size_bytes":      self.file_size_bytes,
            "upload_status":        self.upload_status.value,
            "workflow_id":          self.workflow_id,
            "country":              self.country,
            "payroll_cycle":        self.payroll_cycle,
            "company_id":           self.company_id,
            "payroll_provider":     self.payroll_provider,
            "upload_time":          self.upload_time.isoformat(),
            "validated_at":         self.validated_at.isoformat() if self.validated_at else None,
            "row_count":            self.row_count,
            "error_count":          self.error_count,
            "uploaded_by":          self.uploaded_by,
            "schema_version":       self.schema_version,
            "metadata":             self.metadata,
        }
