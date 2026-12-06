"""Trusted fixture adapters for the unchanged v0.2.1 finance catalog."""

from dataclasses import replace
from functools import lru_cache

from ancl import demo
from ancl.semantic import Resolver
from ancl.syntax import Program

from .data import calculate_surplus


@lru_cache(maxsize=1)
def finance_catalog() -> Program:
    """Load the immutable finance declarations; clear before constructing hosts after a definition change."""
    return demo.catalog("finance")


def finance_resolver(feeds) -> Resolver:
    host = demo.demo(catalogs={"finance": finance_catalog()})
    reads = {
        "alpha.revenue": ("Revenue", "Accrual"),
        "alpha.expense": ("Expense", "Accrual"),
        "alpha.budget": ("BudgetSpend", "Budget"),
        "archive.close": ("Reference", "Accrual"),
    }

    def reader(kind, basis):
        def call(_, parameters):
            return feeds.read(kind, demo.finance_key(parameters, basis))
        return call

    implementations = host.implementations
    implementations.pop("beta.expense", None)
    for name, (kind, basis) in reads.items():
        if name in implementations:
            implementations[name] = replace(implementations[name], call=reader(kind, basis))
    if "finance.subtract" in implementations:
        implementations["finance.subtract"] = replace(
            implementations["finance.subtract"],
            call=lambda inputs, _: calculate_surplus(inputs["revenue"], inputs["expense"]),
        )
    host = replace(host, source_origins=dict(feeds.origins))
    return Resolver(host, ("finance",), frozenset({"finance.ledger", "finance.reference"}),
                    frozenset({"pure", "read"}))
