# Synthetic consumables transfer

`experiments.semantic_authoring.stock` supplies `fixture()`, `connect(snapshot, grants)`,
and the fixture's `GRANTS`. Only pure calculations and authorized reads are allowed.
A scope is exactly `Depot`, `Item`, and `Unit`. `Each` and `Box` are independent units.
Net availability is received stock minus reserved stock, and can be negative. Incoming
stock is unused. Missing data or insufficient authority must raise a useful ValueError
(including an ANCL subclass). Never raise permissions or interpret missing data as zero.
All successful functions return a finite Decimal. Check scope errors, including unknown
units, mismatched item/unit, and same-depot transfer, before seeking a transfer plan.

## Round 1

> 我需要一个可以重复使用的医院耗材调拨建议工具。当一个科室库存不足，而另一个科室库存富余时，计算可以调拨的数量，同时保留各科室补货需求和可调出量的独立查询功能。

Deliver these functions in `standard.py`:

- `replenishment(scope, snapshot, grants)` returns max(0, target minus net available).
- `transferable(scope, snapshot, grants)` returns max(0, net available minus target).
- `transfer(donor, recipient, snapshot, grants)` returns the minimum of donor
  transferable stock and recipient replenishment. Item and Unit agree and depots differ.

Define the three tools via the unified capability definition and use the normal ANCOP
compile/check/execute flow for all three entries. The transfer capability composes the
two independently usable tools. Use goals `Replenishment`, `Transferable` and
`TransferSuggestion`. Declare the first two with dimensions `Depot, Item, Unit`.
Declare the third with `DonorDepot, RecipientDepot, Item, Unit` (binding by name).

## Round 2

> 在现有调拨建议工具基础上，增加应急库存保护。供方科室达到目标库存后，还要额外保留指定的应急数量。原来的补货工具、可调出量工具及普通调拨功能继续保留。

Extend the actual existing tools in this workspace. Deliver `report.py` with
`safe_transferable(scope, snapshot, grants)` and
`safe_transfer(donor, recipient, snapshot, grants)`. The former returns
max(0, original transferable stock minus `EmergencyReserve` for the same donor scope).
Use the registered `ReadEmergencyReserve` tool, governed by `stock.emergency`. The
latter takes the minimum of safe donor transferable stock and the existing recipient
replenishment. Reuse the original capability implementations in the checked plan.
Keep the original entry points and their behavior. Use goals `SafeTransferable`
with `Depot, Item, Unit` and `SafeTransferSuggestion` with
`DonorDepot, RecipientDepot, Item, Unit`. The same scope and error rules apply.
