from __future__ import annotations

from decimal import Decimal

from ancl import TypeDecl, Condition, build_catalog, capability
from experiments.semantic_authoring.stock import DIMENSIONS, connect
from experiments.tool_access.stock import stock_scope


@capability("CalculateReplenishment", version=1, effect="pure")
def calculate_replenishment(available: "AvailableStock<$D,$I,$U>", target: "TargetStock<$D,$I,$U>") -> "Replenishment<$D,$I,$U>":
    return max(Decimal(0), target.payload - available.payload)


@capability("CalculateTransferable", version=1, effect="pure")
def calculate_transferable(available: "AvailableStock<$D,$I,$U>", target: "TargetStock<$D,$I,$U>") -> "Transferable<$D,$I,$U>":
    return max(Decimal(0), available.payload - target.payload)


@capability("CalculateTransferSuggestion", version=1, effect="pure")
def calculate_transfer_suggestion(donor: "Transferable<$Donor,$I,$U>", recipient: "Replenishment<$Recipient,$I,$U>") -> "TransferSuggestion<$Donor,$Recipient,$I,$U>":
    return min(donor.payload, recipient.payload)


_CATALOG = build_catalog(
    "transfer_advice", calculate_replenishment, calculate_transferable, calculate_transfer_suggestion,
    types=(TypeDecl("Replenishment", DIMENSIONS, "decimal"),
           TypeDecl("Transferable", DIMENSIONS, "decimal"),
           TypeDecl("TransferSuggestion", ("DonorDepot", "RecipientDepot", "Item", "Unit"), "decimal")),
)


def _resolve(target, scope, snapshot, grants):
    resolver = _CATALOG.register(connect(snapshot, grants))
    resolution = resolver.resolve(target, scope=scope)
    if resolution.result is None:
        raise ValueError(f"{target}: {resolution.status}; diagnostics: {resolution.diagnostics}")
    return resolution.result.payload


def replenishment(scope, snapshot, grants):
    stock_scope(scope)
    return _resolve("Replenishment", scope, snapshot, grants)


def transferable(scope, snapshot, grants):
    stock_scope(scope)
    return _resolve("Transferable", scope, snapshot, grants)


def transfer(donor, recipient, snapshot, grants):
    stock_scope(donor)
    stock_scope(recipient)
    if donor["Item"] != recipient["Item"] or donor["Unit"] != recipient["Unit"]:
        raise ValueError("donor and recipient must have the same Item and Unit")
    if donor["Depot"] == recipient["Depot"]:
        raise ValueError("donor and recipient depots must differ")
    scope = {"DonorDepot": donor["Depot"], "RecipientDepot": recipient["Depot"],
             "Item": donor["Item"], "Unit": donor["Unit"]}
    return _resolve("TransferSuggestion", scope, snapshot, grants)
