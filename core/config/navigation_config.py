"""
core/config/navigation_config.py
─────────────────────────────────
Single source of truth for ALL navigation structure.

NAV_TREE   — full recursive menu hierarchy
NAV_META   — per-item metadata (icon, badge, disabled, etc.)
SECTION_LABELS — human-readable section header overrides
ROUTE_MAP  — label → route slug mapping (auto-generated + overrides)

ADDED in this revision
──────────────────────
make_group_id()         — produces scoped accordion IDs free of collisions
get_ancestor_group_ids()— returns ordered list of group IDs that are
                          ancestors of a given page label, used by
                          session_manager to auto-expand deep links

To add a country or module: edit NAV_TREE only.
No other file needs to change.
"""

from __future__ import annotations

# ════════════════════════════════════════════════════════════════════
# PRIMARY NAVIGATION TREE
# ════════════════════════════════════════════════════════════════════

NAV_TREE: dict = {
    "Overview": {},

    "Singapore": {
        "Employee Data Reconciliation": {},
        "Head Count Report from MPC": {},
        "Payroll": {
            "Payroll Report Reconciliation": {},
            "Payroll Input Creation": {},
            "E Banking File Creation": {},
            "Payroll Variance Runtime": {}, 
            "Payroll Summary Reconciliation": {},
            "Cost Report Generation": {},
            "Head Count Report for Payroll": {},
            "EDB Report Creation": {},
        },
        "Transaction Data": {},
        "Leave Management": {},
    },

    "Indonesia": {
        "Employee Data Reconciliation": {},
        "Payroll": {
            "Payroll Input Creation": {},
            "E Banking File Creation": {},
            "Variation Report Creation": {},
            "Payroll Summary Reconciliation": {},
            "Cost Report Generation": {},
            "Head Count Report for Payroll": {},
            "EDB Report Creation": {},
        },
        "Transaction Data": {},
        "Leave Management": {},
    },
}


# ════════════════════════════════════════════════════════════════════
# PER-ITEM METADATA
# ════════════════════════════════════════════════════════════════════

NAV_META: dict[str, dict] = {
    "Overview":                        {"icon": "📊", "badge": None,  "disabled": False},
    "Singapore":                       {"icon": "🇸🇬", "badge": None,  "disabled": False},
    "Indonesia":                       {"icon": "🇮🇩", "badge": None,  "disabled": False},
    "Employee Data Reconciliation":    {"icon": "📋", "badge": None,  "disabled": False},
    "Head Count Report from MPC":      {"icon": "👥", "badge": None,  "disabled": False},
    "Payroll":                         {"icon": "💰", "badge": None,  "disabled": False},
    "Payroll Report Reconciliation":   {"icon": "📄", "badge": None,  "disabled": False},
    "Payroll Input Creation":          {"icon": "✏️",  "badge": None,  "disabled": False},
    "E Banking File Creation":         {"icon": "🏦", "badge": None,  "disabled": False},
    "Payroll Summary Reconciliation":  {"icon": "🔍", "badge": None,  "disabled": False},
    "Cost Report Generation":          {"icon": "💹", "badge": None,  "disabled": False},
    "Head Count Report for Payroll":   {"icon": "👤", "badge": None,  "disabled": False},
    "EDB Report Creation":             {"icon": "🗃️",  "badge": None,  "disabled": False},
    "Payroll Variance Runtime":        {"icon": "⚡",  "badge": None,  "disabled": False},  # ← ADDED
    "Transaction Data":                {"icon": "💳", "badge": None,  "disabled": False},
    "Leave Management":                {"icon": "🏖️",  "badge": None,  "disabled": False},
    "Payroll Headcount Runtime":       {"icon": "👥",  "badge": None,  "disabled": False},  # ← ADDED
}


# ════════════════════════════════════════════════════════════════════
# SECTION HEADER LABEL OVERRIDES
# ════════════════════════════════════════════════════════════════════

SECTION_LABELS: dict[str, str] = {
    "Overview":   "MAIN",
    "Singapore":  "SINGAPORE",
    "Indonesia":  "INDONESIA",
}


# ════════════════════════════════════════════════════════════════════
# ROUTE MAP
# ════════════════════════════════════════════════════════════════════

def _slugify(label: str) -> str:
    return label.strip().lower().replace(" ", "_").replace("/", "_")


def _build_route_map(tree: dict) -> dict[str, str]:
    routes: dict[str, str] = {}
    for label, children in tree.items():
        routes[label] = _slugify(label)
        if isinstance(children, dict) and children:
            routes.update(_build_route_map(children))
    return routes


ROUTE_MAP: dict[str, str] = _build_route_map(NAV_TREE)
ROUTE_MAP.update({
    # ── Explicit overrides — these must never be auto-slugged differently ──
    "Overview":                  "overview",
    "Payroll Variance Runtime":  "payroll_variance_runtime",    # ← exact, immutable
    "Payroll Headcount Runtime": "payroll_headcount_runtime",   # ← ADDED
})


# ════════════════════════════════════════════════════════════════════
# SCOPED GROUP ID HELPERS
# ════════════════════════════════════════════════════════════════════

def make_group_id(ancestry: list[str]) -> str:
    """
    Build a scoped group ID from an ordered ancestry list.

    Parameters
    ----------
    ancestry : list[str]
        Ordered list of labels from the tree root to this group,
        inclusive of the group itself.
        e.g. ["Singapore", "Payroll"]

    Returns
    -------
    str
        e.g. "singapore__payroll"
    """
    return "__".join(_slugify(a) for a in ancestry)


def get_ancestor_group_ids(
    target_label: str,
    preferred_country: str | None = None,
) -> list[str]:
    """
    Return the ordered list of scoped group IDs that are ancestors
    of target_label in NAV_TREE.

    Used by session_manager to auto-expand ancestor groups when
    navigating directly to a nested leaf page.

    Parameters
    ----------
    target_label       : The nav label to search for (e.g. "Payroll Input Creation").
    preferred_country  : Optional country label (e.g. "Singapore" / "Indonesia").
                         When supplied, only the path inside that country is returned.
                         This prevents shared leaf labels (e.g. "Payroll Input Creation"
                         appearing in both Singapore and Indonesia) from always expanding
                         the first country's groups regardless of the active country.

    Returns an empty list if the label is not found or is at root level.

    Implementation note
    -------------------
    Labels are NOT unique across countries -- "Payroll Input Creation" exists under
    both Singapore -> Payroll and Indonesia -> Payroll.  A depth-first search without
    a country filter always returns the first country's path (Singapore), causing
    Indonesia's Payroll group to never auto-open.

    We now collect ALL matching paths and select the best one:
      1. If preferred_country is given -> return that country's path.
      2. If only one match exists -> return it (unambiguous).
      3. If multiple matches and no preference -> return the first (safe fallback).
    """
    def _search_all(tree: dict, target: str, path: list[str]) -> list[list[str]]:
        """Collect every ancestry path that leads to target_label."""
        results: list[list[str]] = []
        for label, children in tree.items():
            current_path = path + [label]
            if label == target:
                # Record the group IDs of ancestors (not the leaf itself)
                results.append([make_group_id(path[:i+1]) for i in range(len(path))])
            if isinstance(children, dict) and children:
                results.extend(_search_all(children, target, current_path))
        return results

    all_paths = _search_all(NAV_TREE, target_label, [])

    if not all_paths:
        return []

    if len(all_paths) == 1:
        return all_paths[0]

    # Multiple countries share this leaf label -- pick by preferred_country
    if preferred_country:
        country_slug = _slugify(preferred_country)
        for path in all_paths:
            # path[0] is the top-level country group ID (e.g. "singapore")
            if path and path[0] == country_slug:
                return path

    # No preference or no match found -- fall back to first result
    return all_paths[0]


# ════════════════════════════════════════════════════════════════════
# CONVENIENCE HELPERS
# ════════════════════════════════════════════════════════════════════

def get_all_leaf_labels() -> list[str]:
    def _collect(tree: dict) -> list[str]:
        labels = []
        for label, children in tree.items():
            if isinstance(children, dict) and children:
                labels.extend(_collect(children))
            else:
                labels.append(label)
        return labels
    return _collect(NAV_TREE)


def get_route_for_label(label: str) -> str:
    return ROUTE_MAP.get(label, _slugify(label))


def get_label_for_route(route: str) -> str | None:
    for label, slug in ROUTE_MAP.items():
        if slug == route:
            return label
    return None


def get_meta(label: str) -> dict:
    return NAV_META.get(label, {"icon": None, "badge": None, "disabled": False})