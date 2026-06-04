"""
shared/models/__init__.py
──────────────────────────
Centralised export layer — backward-compatibility guarantee.

All symbols that existed in the original shared/models.py are
re-exported here so that every existing import continues to work
without modification:

    from shared.models import EmployeeRecord        # ✓ still works
    from shared.models import PayrollRecord         # ✓ still works
    from shared.models import EmploymentStatus      # ✓ still works
    from shared.models import LeaveType             # ✓ still works
    ... etc.

New code should prefer domain-scoped imports:

    from shared.models.employee import EmployeeRecord, EmploymentStatus
    from shared.models.payroll  import PayrollRecord, PayrollStatus
    from shared.models.leave    import LeaveRecord, LeaveType, LeaveStatus
    from shared.models.workflow import WorkflowRecord
    from shared.models.upload   import UploadRecord, UploadStatus
    from shared.models.variance import VarianceRecord, VarianceType

Both styles are permanently supported.
"""

from __future__ import annotations

# ── Employee domain ───────────────────────────────────────────────
from shared.models.employee import (
    EmploymentStatus,
    EmploymentType,
    EmployeeRecord,
)

# ── Payroll domain ────────────────────────────────────────────────
from shared.models.payroll import (
    PayrollStatus,
    PayrollRecord,
)

# ── Leave domain ──────────────────────────────────────────────────
from shared.models.leave import (
    LeaveType,
    LeaveStatus,
    LeaveRecord,
)

# ── Workflow domain ───────────────────────────────────────────────
from shared.models.workflow import (
    WorkflowRecord,
)

# ── Upload domain ─────────────────────────────────────────────────
from shared.models.upload import (
    UploadStatus,
    UploadRecord,
)

# ── Variance domain ───────────────────────────────────────────────
from shared.models.variance import (
    VarianceType,
    VarianceRecord,
)


# ════════════════════════════════════════════════════════════════════
# PUBLIC API  — explicit surface for star-imports and tooling
# ════════════════════════════════════════════════════════════════════

__all__ = [
    # Employee
    "EmploymentStatus",
    "EmploymentType",
    "EmployeeRecord",
    # Payroll
    "PayrollStatus",
    "PayrollRecord",
    # Leave
    "LeaveType",
    "LeaveStatus",
    "LeaveRecord",
    # Workflow
    "WorkflowRecord",
    # Upload
    "UploadStatus",
    "UploadRecord",
    # Variance
    "VarianceType",
    "VarianceRecord",
]
