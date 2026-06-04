"""
countries/adapter_registry.py
──────────────────────────────
Central adapter registry.

Maps (country_code, provider_name) → adapter class.
All country adapters are registered here.

Usage
─────
    from countries.adapter_registry import get_adapter

    adapter = get_adapter("SGP", "Talenox")
    records = adapter.normalize_payroll_batch(raw_rows)
"""

from __future__ import annotations

from typing import Type

from countries.base_adapter import BasePayrollAdapter


# ════════════════════════════════════════════════════════════════════
# REGISTRY — lazy imports to avoid circular dependencies
# ════════════════════════════════════════════════════════════════════

def _load_adapters() -> dict[tuple[str, str], Type[BasePayrollAdapter]]:
    """Load all adapter classes. Called once on first use."""
    from countries.singapore.payroll.adapters.talenox_adapter import TalenoxAdapter
    from countries.indonesia.payroll.adapters.gadjian_adapter import GadjianAdapter

    return {
        ("SGP", "Talenox"):     TalenoxAdapter,
        ("SGP", "Payboy"):      TalenoxAdapter,   # Payboy uses same column format
        ("IDN", "Gadjian"):     GadjianAdapter,
        ("IDN", "Talenta"):     GadjianAdapter,   # Talenta uses same column format
    }


_REGISTRY: dict[tuple[str, str], Type[BasePayrollAdapter]] | None = None


def _registry() -> dict[tuple[str, str], Type[BasePayrollAdapter]]:
    global _REGISTRY
    if _REGISTRY is None:
        _REGISTRY = _load_adapters()
    return _REGISTRY


# ════════════════════════════════════════════════════════════════════
# PUBLIC API
# ════════════════════════════════════════════════════════════════════

def get_adapter(country_code: str, provider_name: str) -> BasePayrollAdapter:
    """
    Return an instantiated adapter for the given country + provider.

    Raises KeyError if the combination is not registered.
    """
    key = (country_code.upper(), provider_name)
    cls = _registry().get(key)
    if cls is None:
        raise KeyError(
            f"No adapter registered for country='{country_code}', "
            f"provider='{provider_name}'. "
            f"Registered: {list(_registry().keys())}"
        )
    return cls()


def list_adapters() -> list[dict]:
    """Return a list of all registered adapter metadata."""
    return [
        {"country_code": cc, "provider": pv, "adapter_class": cls.__name__}
        for (cc, pv), cls in _registry().items()
    ]


def get_supported_providers(country_code: str) -> list[str]:
    """Return all registered provider names for a country."""
    return [
        pv for (cc, pv) in _registry().keys()
        if cc == country_code.upper()
    ]


def get_supported_countries() -> list[str]:
    """Return all registered country codes."""
    return list({cc for (cc, _) in _registry().keys()})