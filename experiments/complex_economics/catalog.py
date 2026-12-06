"""Existing finance tools and scoped read bindings for the ANCOP arm."""

from dataclasses import replace

from ancl.demo import demo
from ancl.semantic import Resolver
from ancl.semantics import Implementation, RuntimeErrorANCL, Value
from ancl.syntax import Binding, Capability, Port, Program, TypeDecl, TypeRef
from experiments.semantic_finance.host import finance_catalog

from .data import DIMENSIONS, SOURCES, observations, scope_key

READS = {
    "hrp": "ReadHRPRevenue", "ledger": "ReadLedgerRevenue", "expense": "ReadActualExpense",
    "charge": "ReadHISCharge", "refund": "ReadHISRefund", "budget": "ReadBudgetSpend",
}
FIELDS = {"hrp": "revenue", "ledger": "revenue", "expense": "expense", "charge": "charge",
          "refund": "refund", "budget": "budget"}
CONTRACTS = {
    source: Capability(READS[source], 1, ("O", "P", "C"), (),
                       Port("result", TypeRef(kind, ("$O", "$P", basis, "$C"))), "read", permission, (), ())
    for source, (kind, basis, permission) in SOURCES.items()
}
OBSERVATIONS = Program((), tuple(TypeDecl(kind, DIMENSIONS, "decimal") for kind in ("HISCharge", "HISRefund")),
                       tuple(CONTRACTS.values()),
                       tuple(Binding(contract.name, contract.version, f"economics.{source}")
                             for source, contract in CONTRACTS.items()), (), ())
FINANCE = finance_catalog()
SURPLUS = replace(FINANCE, capabilities=tuple(c for c in FINANCE.capabilities if c.name == "CalculateSurplus"),
                  bindings=tuple(b for b in FINANCE.bindings if b.capability == "CalculateSurplus"))


def _reader(metric, key, kind, basis):
    def read(_, parameters):
        actual = (parameters["O"], parameters["P"], basis, parameters["C"])
        if actual != (key[0], key[1], basis, key[3]):
            raise RuntimeErrorANCL("read is outside the admitted scope")
        return Value(kind, actual, metric.amount)
    return read


def planning_context(scope, feeds, grants):
    """Register the admitted raw observations, without constructing any analysis goal."""
    grants = frozenset(grants)
    key, available = scope_key(scope), observations(scope, feeds, grants)
    host = demo(catalogs={"finance": SURPLUS})
    implementations = dict(host.implementations)
    for source, (kind, basis, _) in SOURCES.items():
        metric = available[FIELDS[source]]
        if metric.sources == (source,):
            name = f"economics.{source}"
            implementations[name] = Implementation(name, CONTRACTS[source], _reader(metric, key, kind, basis), source)
    host = replace(host, catalogs={**host.catalogs, "economics": OBSERVATIONS}, implementations=implementations,
                   source_origins={source: frozenset({f"synthetic:{source}"}) for source in SOURCES})
    return Resolver(host, ("finance", "economics"), grants, frozenset({"pure", "read"})), available
