"""
core/business/payroll_reconciliation/__init__.py
─────────────────────────────────────────────────
Payroll Reconciliation — core/business layer.

Public surface consumed by the page layer (pages/payroll_reconciliation/):
  PayrollReconciliationEngine   orchestration façade (12 engines)
  validate_uploads              upload + structural validation
  generate_analytics            KPI generation from engine result
  generate_export               11-sheet Excel workbook generation

State helpers re-exported for convenience:
  get_state, update_state, reset_state, append_audit_event
"""

from core.business_logic.payroll_reconciliation.reconciliation_engine import (
    PayrollReconciliationEngine,
)
from core.business_logic.payroll_reconciliation.validation_engine import (
    validate_uploads,
    ValidationResult,
    ValidationIssue,
)
from core.business_logic.payroll_reconciliation.analytics import generate_analytics
from core.business_logic.payroll_reconciliation.exporter import generate_export
from core.business_logic.payroll_reconciliation.state import (
    get_state,
    update_state,
    reset_state,
    append_audit_event,
)

__all__ = [
    # Orchestration
    "PayrollReconciliationEngine",
    # Validation
    "validate_uploads",
    "ValidationResult",
    "ValidationIssue",
    # Analytics
    "generate_analytics",
    # Export
    "generate_export",
    # State
    "get_state",
    "update_state",
    "reset_state",
    "append_audit_event",
]
