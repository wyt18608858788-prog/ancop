"""Trusted inventory catalog and host bindings shared by both ANCOP arms."""

from ancl.semantics import Host, Implementation
from ancl.syntax import parse

from .stock import net_stock, read_quantity, stock_scope

STOCK = parse("""type OnHandStock<Depot,Item,Unit>: decimal;
type ReservedStock<Depot,Item,Unit>: decimal;
type AvailableStock<Depot,Item,Unit>: decimal;
type TargetStock<Depot,Item,Unit>: decimal;
type InTransitStock<Depot,Item,Unit>: decimal;

capability ReadOnHand<D,I,U>@1 {
    input {} output result: OnHandStock<$D,$I,$U>; effect: read; permission: stock.read;
}
implement ReadOnHand@1 = warehouse.onhand;
capability ReadReserved<D,I,U>@1 {
    input {} output result: ReservedStock<$D,$I,$U>; effect: read; permission: stock.read;
}
implement ReadReserved@1 = warehouse.reserved;
capability ReadTarget<D,I,U>@1 {
    input {} output result: TargetStock<$D,$I,$U>; effect: read; permission: stock.target;
}
implement ReadTarget@1 = warehouse.target;
capability ReadInTransit<D,I,U>@1 {
    input {} output result: InTransitStock<$D,$I,$U>; effect: read; permission: stock.read;
}
implement ReadInTransit@1 = warehouse.transit;
capability CountAvailable<D,I,U>@1 {
    input { onhand: OnHandStock<$D,$I,$U>; reserved: ReservedStock<$D,$I,$U>; }
    output result: AvailableStock<$D,$I,$U>; effect: pure;
    require nonnegative(onhand); require nonnegative(reserved);
}
implement CountAvailable@1 = warehouse.available;
""")

TOOL_DOCS = {
    ("ReadOnHand", 1): "Read physically received inventory for exactly one depot, item and unit.",
    ("ReadReserved", 1): "Read commitments against the same physical inventory scope.",
    ("ReadTarget", 1): "Read the configured desired available stock in its exact scope and unit.",
    ("ReadInTransit", 1): "Read incoming stock that has not been received into on-hand inventory.",
    ("CountAvailable", 1): "Subtract reserved units from physically received units. Backorders may give a negative count.",
}


def inventory_host(stock):
    def reader(kind):
        def read(_, p):
            attrs = stock_scope({"Depot": p["D"], "Item": p["I"], "Unit": p["U"]})
            return read_quantity(stock, kind, attrs)
        return read

    contracts = {cap.key: cap for cap in STOCK.capabilities}
    implementations, origins = {}, {}
    for binding in STOCK.bindings:
        contract = contracts[binding.capability, binding.version]
        if contract.effect == "read":
            source = binding.implementation
            callback = reader(contract.output.type.name)
            origins[source] = frozenset({f"synthetic:{source}"})
        else:
            source = None
            callback = lambda values, _: net_stock(values["onhand"], values["reserved"])
        implementations[binding.implementation] = Implementation(binding.implementation, contract, callback, source,
                                                                     deterministic=contract.effect == "pure")
    return Host({"stock": STOCK}, implementations, origins)
