"""Trusted fixture adapters for the unchanged v0.2.1 finance catalog."""

from dataclasses import replace

from ancl.demo import demo, finance_key
from ancl.semantic import Resolver


def finance_resolver(feeds) -> Resolver:
    host = demo()
    reads = {
        "alpha.revenue": ("Revenue", "Accrual"),
        "alpha.expense": ("Expense", "Accrual"),
        "alpha.budget": ("BudgetSpend", "Budget"),
        "archive.close": ("Reference", "Accrual"),
    }

    def reader(kind, basis):
        def call(_, parameters):
            return feeds.read(kind, finance_key(parameters, basis))
        return call

    finance_bindings = {binding.implementation for binding in host.catalogs["finance"].bindings}
    implementations = {name: host.implementations[name] for name in finance_bindings - {"beta.expense"}}
    for name, (kind, basis) in reads.items():
        implementations[name] = replace(implementations[name], call=reader(kind, basis))
    host = replace(host, implementations=implementations, source_origins=dict(feeds.origins))
    return Resolver(host, ("finance",), frozenset({"finance.ledger", "finance.reference"}),
                    frozenset({"pure", "read"}))
