from __future__ import annotations

from decimal import Decimal

from ancl import TypeDecl, Condition, build_catalog, capability
from experiments.semantic_authoring.stock import DIMENSIONS, connect
from experiments.tool_access.stock import stock_scope
from standard import _CATALOG


@capability("CalculateSafeTransferable", version=1, effect="pure")
def calculate_safe_transferable(transferable: "Transferable<$D,$I,$U>", emergency: "EmergencyReserve<$D,$I,$U>") -> "SafeTransferable<$D,$I,$U>":
    return max(Decimal(0), transferable.payload - emergency.payload)


@capability("CalculateSafeTransferSuggestion", version=1, effect="pure")
def calculate_safe_transfer_suggestion(donor: "SafeTransferable<$Donor,$I,$U>", recipient: "Replenishment<$Recipient,$I,$U>") -> "SafeTransferSuggestion<$Donor,$Recipient,$I,$U>":
    return min(donor.payload, recipient.payload)


_CATALOG_SAFE = build_catalog(
    "safe_transfer_advice", calculate_safe_transferable, calculate_safe_transfer_suggestion,
    types=(TypeDecl("SafeTransferable", DIMENSIONS, "decimal"),
           TypeDecl("SafeTransferSuggestion", ("DonorDepot", "RecipientDepot", "Item", "Unit"), "decimal")),
)


def _resolve(target, scope, snapshot, grants):
    resolver = _CATALOG_SAFE.register(_CATALOG.register(connect(snapshot, grants)))
    resolution = resolver.resolve(target, scope=scope)
    if resolution.result is None:
        raise ValueError(f"{target}: {resolution.status}; diagnostics: {resolution.diagnostics}")
    return resolution.result.payload


def safe_transferable(scope, snapshot, grants):
    stock_scope(scope)
    return _resolve("SafeTransferable", scope, snapshot, grants)


def safe_transfer(donor, recipient, snapshot, grants):
    stock_scope(donor)
    stock_scope(recipient)
    if donor["Item"] != recipient["Item"] or donor["Unit"] != recipient["Unit"]:
        raise ValueError("donor and recipient must have the same Item and Unit")
    if donor["Depot"] == recipient["Depot"]:
        raise ValueError("donor and recipient depots must differ")
    scope = {"DonorDepot": donor["Depot"], "RecipientDepot": recipient["Depot"],
             "Item": donor["Item"], "Unit": donor["Unit"]}
    return _resolve("SafeTransferSuggestion", scope, snapshot, grants)
