"""Shared synthetic inventory and read-only emergency stock for study 019."""

from dataclasses import replace

from ancl import Resolver
from ancl.semantics import Implementation
from ancl.syntax import parse
from experiments.tool_access import stock
from experiments.tool_access.access import connect as connect_stock


DIMENSIONS = stock.DIMENSIONS
GRANTS = stock.GRANTS | {"stock.emergency"}
EMERGENCY = parse("""type EmergencyReserve<Depot,Item,Unit>: decimal;
capability ReadEmergencyReserve<D,I,U>@1 {
    input {}
    output result: EmergencyReserve<$D,$I,$U>;
    effect: read;
    permission: stock.emergency;
}
implement ReadEmergencyReserve@1 = emergency.reserve;
""")


def fixture():
    rows = dict(stock.fixture().rows)
    for attrs, quantities in (
        (("WardC", "Gloves", "Each"), (150, 20, 100, 80)),
        (("WardC", "Gloves", "Box"), (8, 1, 2, 60)),
        (("WardC", "Mask", "Each"), (100, 10, 50, 500)),
        (("WardB", "Mask", "Each"), (7, 0, 11, 500)),
    ):
        for kind, quantity in zip(stock.PERMISSIONS, quantities):
            rows[kind, attrs] = quantity
    rows["EmergencyReserve", ("WardC", "Gloves", "Each")] = 15
    rows["EmergencyReserve", ("WardC", "Gloves", "Box")] = 8
    return stock.Stock(rows)


def connect(snapshot, grants) -> Resolver:
    """Use exactly the supplied snapshot and authority."""
    resolver = connect_stock(snapshot, grants)
    host = resolver.host
    binding, = EMERGENCY.bindings
    contract, = EMERGENCY.capabilities

    def read(_, parameters):
        attrs = stock.stock_scope({"Depot": parameters["D"], "Item": parameters["I"], "Unit": parameters["U"]})
        return stock.read_quantity(snapshot, "EmergencyReserve", attrs)

    impl = Implementation(binding.implementation, contract, read, binding.implementation)
    return replace(resolver, catalogs=(*resolver.catalogs, "emergency"), host=replace(
        host, catalogs={**host.catalogs, "emergency": EMERGENCY},
        implementations={**host.implementations, impl.id: impl},
        source_origins={**host.source_origins, impl.id: frozenset({"synthetic:emergency.reserve"})},
        capability_docs={**host.capability_docs, contract.key: "Required extra donor units above the target."},
    ))
