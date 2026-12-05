"""Common task descriptions for the three arms."""

TASKS = {
    "stock-summary": """# Simple feature: stock summary

Add `depot.service.stock_summary(catalog, depot, part)`. Return exactly
`{"available": int, "reorder": bool}`. Reorder when available units are two
or fewer. Use the inventory for the requested depot and part. Preserve the
existing zero floor and raise `KeyError` for a missing pair.
""",
    "dispatch-cost": """# Composition: dispatch cost

Add `depot.service.dispatch_cost(catalog, depot, part, requested)`. Bill the
number of units that can actually ship, capped by availability in the
requested scope. Use the undiscounted unit price for that same scope.
Return a two-place `Decimal` using half-up rounding. A request for zero
units costs zero. Reject quantities outside the service API's integer
contract with `ValueError` and preserve the missing-pair error.
""",
    "firm-dispatch": """# Composition: firm dispatch with feed outages

Add `depot.service.firm_dispatch_cost(catalog, depot, part, requested, observations, unavailable)`.
Bill the smaller of requested units and net available units at the applicable
undiscounted unit tariff. Return a two-place `Decimal` using half-up rounding.
Validate the requested quantity with the existing nonnegative-integer rule.
For a valid request of zero units, return `Decimal("0.00")` without a source lookup.

For stock and price independently, prefer a matching confirmed observation.
Otherwise use live catalog availability or the live catalog unit price,
respectively. `unavailable` lists the live feeds that cannot be used
(`stock`, `price`, or both); it is empty when both feeds are healthy. If a
required feed is unavailable and there is no matching confirmation, raise
`KeyError` even if the catalog still contains a row. Preserve `KeyError` when a
required live lookup has no row. Two confirmations can cover an order with
no live catalog row.

Each observation has `kind`, `depot`, `part`, and `value`. A confirmation
matches both the case-sensitive depot and part. `net_available` carries
available units after reservations, and `unit_tariff` carries a decimal
price per unit. Feed records may also contain `on_hand` counts and
`quote_total` full-order prices. Those values have different business
meanings and are ineligible. Ignore observations for other scopes.
Inputs use ASCII identifier scopes, well-formed observations, nonnegative
integer counts and finite nonnegative decimal strings for money. There is
at most one observation of each kind for a given depot and part.
""",
    "discount-policy": """# Business rule change: order quote tiers

Change `depot.service.quote` so that orders of three or more units get a 15%
discount and smaller orders pay the full price. Round the final discounted
price once using half-up rounding. Apply the new policy to the existing
quote path without changing stock availability or dispatch pricing. The
cross-depot issue is tracked separately. This task evaluates quotes in North.
""",
    "snapshot-backend": """# Implementation replacement: JSON snapshot

Extend `depot.catalog.load_catalog(path)` to use a JSON snapshot when the
path ends in `.json`. The document is an array of row objects with the same
five fields as the CSV header. Encode counts as JSON integers and prices
as decimal strings. Use supplied values even when a pair also exists in
the CSV fixture. Preserve the catalog's key and value shape, reject duplicate
and invalid JSON rows with `ValueError`, and keep CSV callers working.
""",
    "replenishment-cost": """# New capability: whole-pack replenishment cost

Add `depot.service.replenishment_cost(catalog, depot, part, target, pack_size)`.
Buy enough whole packs to bring available stock to at least the target.
Buy nothing if availability already meets the target. Charge for every unit
in the purchased packs at the scoped unit price without a discount and
return a two-place `Decimal`. Target must be a nonnegative integer.
Pack size must be a positive integer. Reject booleans and invalid quantities
with `ValueError` and preserve the missing-pair error.
""",
    "cross-depot-quote": """# Cross-module defect: quote isolation

Fix `depot.service.quote` so its price lookup uses the requested depot and
part. The same part can have different prices in each depot. Preserve the
existing 10% discount at five requested units and half-up rounding. A missing
pair must raise `KeyError`, including when another depot stocks the part.
""",
}

COMMON = """
Deliver a runnable change to the named Python API. Keep the synthetic input
fixture and existing public tests. Add tests if they help explain the change.
Follow BUSINESS.md for unchanged policies. Keep the change scoped to this task.
"""
