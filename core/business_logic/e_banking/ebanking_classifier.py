"""
core/business_logic/e_banking/ebanking_classifier.py
──────────────────────────────────────────────────────
Currency classification for E-Banking transactions.

Current business rule
─────────────────────
Employees whose name contains RAJESH + (RANAWAT | RANAVAT) → USD.
All other employees → SGD.

Architecture
────────────
CurrencyClassifier is designed for future extensibility:
- Employee Master Mapping (override by employee ID)
- Company Mapping (override by COMPANYDESC)
- Country Mapping (override by entity country)

Adding a new rule requires only a new entry in constants.CURRENCY_OVERRIDE_RULES
or implementing an additional _resolve_* method — no changes to the processor.
"""

from __future__ import annotations

from .constants import CURRENCY_OVERRIDE_RULES, DEFAULT_CURRENCY
from .ebanking_parser import normalize


class CurrencyClassifier:
    """
    Classifies the payment currency for a single employee.

    Usage
    -----
    classifier = CurrencyClassifier()
    currency = classifier.classify(employee_name="RAJESH RANAWAT", company="ABC Pte Ltd")
    """

    def classify(
        self,
        *,
        employee_name: str,
        company: str = "",
    ) -> str:
        """
        Return the ISO currency code for the given employee.

        Parameters
        ----------
        employee_name : str
            Raw employee name string from the PAYHISTORY workbook.
        company : str
            Company description (reserved for future company-level overrides).

        Returns
        -------
        str — e.g. "SGD" or "USD"
        """
        currency = self._resolve_employee_override(employee_name)
        if currency:
            return currency

        # Future extension points (not yet wired to data):
        # currency = self._resolve_company_override(company)
        # if currency:
        #     return currency

        return DEFAULT_CURRENCY

    # ── Override resolution ────────────────────────────────────────

    def _resolve_employee_override(self, name: str) -> str | None:
        """
        Check the employee name against CURRENCY_OVERRIDE_RULES.
        Returns the override currency, or None if no rule matches.
        """
        clean = normalize(name)
        for rule in CURRENCY_OVERRIDE_RULES:
            first_fragment  = rule["first_name_fragment"].upper()
            surname_matches = any(
                s.upper() in clean for s in rule["surname_fragments"]
            )
            if first_fragment in clean and surname_matches:
                return rule["currency"]
        return None

    def _resolve_company_override(self, company: str) -> str | None:
        """
        Reserved for future company-level currency mapping.
        Returns None until a company master mapping is integrated.
        """
        return None

    def _resolve_country_override(self, country_code: str) -> str | None:
        """
        Reserved for future country-level currency mapping.
        Returns None until a country master is integrated.
        """
        return None
