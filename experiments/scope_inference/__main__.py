"""Replay four synthetic scope examples or measure their exact Python source."""

from __future__ import annotations

import argparse
import ast
import json
from dataclasses import replace
from decimal import Decimal
from importlib.metadata import version
from pathlib import Path

from ancl import Condition, TypeDecl, build_catalog, capability
from experiments.semantic_finance import data as monthly
from experiments.semantic_finance.host import finance_resolver
from experiments.standard_tools import data as prior_year
from experiments.tool_access import stock
from experiments.tool_access.access import connect
from experiments.unified_definition.finance import standard_resolver


@capability("Replenish", version=1, effect="pure")
def replenish_explicit(available: "AvailableStock<$Depot,$Item,$Unit>",
                       target: "TargetStock<$Depot,$Item,$Unit>") -> "Replenishment<$Depot,$Item,$Unit>":
    return max(Decimal(0), target.payload - available.payload)


@capability("Replenish", version=1, effect="pure", same_scope=("Depot", "Item", "Unit"))
def replenish_shared(available: "AvailableStock", target: "TargetStock") -> "Replenishment":
    return max(Decimal(0), target.payload - available.payload)


AMOUNT_REQUIREMENTS = (Condition("nonnegative", ("revenue",)), Condition("nonnegative", ("expense",)))


@capability("CalculateSurplus", version=1, effect="pure", requires=AMOUNT_REQUIREMENTS)
def surplus_explicit(revenue: "Revenue<$Org,$Period,Accrual,$Currency>",
                     expense: "Expense<$Org,$Period,Accrual,$Currency>") -> "Surplus<$Org,$Period,Accrual,$Currency>":
    return monthly.calculate_surplus(revenue, expense)


@capability("CalculateSurplus", version=1, effect="pure", requires=AMOUNT_REQUIREMENTS,
            same_scope=("Org", "Period", "Currency"), fixed={"Basis": "Accrual"})
def surplus_shared(revenue: "Revenue", expense: "Expense") -> "Surplus":
    return monthly.calculate_surplus(revenue, expense)


@capability("ConvertGloveBoxes", version=1, effect="pure")
def convert_boxes(boxes: "AvailableStock<$Depot,Gloves,Box>") -> "ConvertedStock<$Depot,Gloves,Each>":
    """Convert the fixture's glove packaging of ten items per box."""
    return boxes.payload * Decimal(10)


REPLENISHMENT = TypeDecl("Replenishment", stock.DIMENSIONS, "decimal")
CONVERTED = TypeDecl("ConvertedStock", stock.DIMENSIONS, "decimal")


def inventory(definition, grants=stock.GRANTS):
    return build_catalog("restock", definition, types=(REPLENISHMENT,)).register(connect(stock.fixture(), grants))


def finance(definition, feeds):
    resolver = finance_resolver(feeds)
    host = resolver.host
    catalog = host.catalogs["finance"]
    catalog = replace(catalog,
                      capabilities=tuple(cap for cap in catalog.capabilities if cap.name != "CalculateSurplus"),
                      bindings=tuple(binding for binding in catalog.bindings if binding.capability != "CalculateSurplus"))
    implementations = {key: impl for key, impl in host.implementations.items() if key != "finance.subtract"}
    start = replace(resolver, host=replace(host, catalogs={"finance": catalog}, implementations=implementations))
    return build_catalog("monthly", definition).register(start)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tokens", action="store_true", help="count exact source using tiktoken 0.12.0")
    if parser.parse_args().tokens:
        measure()
        return

    stock_scope = dict(zip(stock.DIMENSIONS, stock.DEFAULT))
    finance_scope = dict(zip(monthly.DIMENSIONS, monthly.DEFAULT))
    yoy_scope = dict(zip(prior_year.DIMENSIONS, prior_year.DEFAULT))
    for label, resolver, target, scope in (
        ("replenish / explicit", inventory(replenish_explicit), "Replenishment", stock_scope),
        ("replenish / shared", inventory(replenish_shared), "Replenishment", stock_scope),
        ("surplus / explicit", finance(surplus_explicit, monthly.fixture()), "CheckedSurplus", finance_scope),
        ("surplus / shared", finance(surplus_shared, monthly.fixture()), "CheckedSurplus", finance_scope),
        ("prior-year / explicit", standard_resolver(prior_year.fixture()), "SurplusChange", yoy_scope),
        ("box-to-each / explicit", build_catalog("conversion", convert_boxes, types=(CONVERTED,)).register(
            connect(stock.fixture(), stock.GRANTS)), "ConvertedStock", stock_scope),
    ):
        outcome = resolver.resolve(target, scope=scope)
        print(label, outcome.status, outcome.result, outcome.execution.whole_verification if outcome.execution else
              outcome.diagnostics)


def measure():
    import tiktoken

    encoding = tiktoken.get_encoding("o200k_base")
    sources = {}
    here = Path(__file__)
    yoy = here.parents[1] / "unified_definition" / "finance.py"
    for path, names in ((here, ("replenish_explicit", "replenish_shared", "surplus_explicit", "surplus_shared",
                                "convert_boxes")), (yoy, ("compare_surplus",))):
        source = path.read_text(encoding="utf-8")
        lines = source.splitlines(keepends=True)
        for node in ast.parse(source).body:
            if isinstance(node, ast.FunctionDef) and node.name in names:
                sources[node.name] = "".join(lines[node.decorator_list[0].lineno - 1:node.end_lineno])
    for name in ("replenish", "surplus"):
        for form in ("explicit", "shared"):
            key = f"{name}_{form}"
            sources[key] = sources[key].replace(f"def {key}(", f"def {name}(", 1)
    for name, substitutions in (("replenish_explicit", {"Depot": "D", "Item": "I", "Unit": "U"}),
                                ("surplus_explicit", {"Org": "O", "Period": "P", "Currency": "C"})):
        snippet = sources[name]
        for dimension, letter in substitutions.items():
            snippet = snippet.replace(f"${dimension}", f"${letter}")
        sources[f"{name}_short_params"] = snippet

    # Count a complete addition to an already configured resolver as well.
    imports = "from __future__ import annotations\n\n"
    stock_prefix = imports + "from decimal import Decimal\nfrom ancl import TypeDecl, build_catalog, capability\n\n"
    stock_suffix = ('\nquantity = TypeDecl("Replenishment", ("Depot", "Item", "Unit"), "decimal")\n'
                    'resolver = build_catalog("restock", replenish, types=(quantity,)).register(resolver)\n')
    finance_prefix = (imports + "from ancl import Condition, build_catalog, capability\n"
                      "from experiments.semantic_finance import data as monthly\n\n"
                      'AMOUNT_REQUIREMENTS = (Condition("nonnegative", ("revenue",)), Condition("nonnegative", ("expense",)))\n\n')
    finance_suffix = '\nresolver = build_catalog("monthly", surplus).register(resolver)\n'
    for name, prefix, suffix in (("replenish", stock_prefix, stock_suffix), ("surplus", finance_prefix, finance_suffix)):
        for form in ("explicit", "explicit_short_params", "shared"):
            key = f"{name}_{form}"
            sources[f"{key}_with_registration"] = prefix + sources[key] + suffix

    guide = here.with_name("README.md").read_text(encoding="utf-8")
    sources["shared_scope_authoring_guide"] = guide.split("## Authoring\n", 1)[1].split("\n## ", 1)[0].strip() + "\n"
    print(json.dumps({
        "tiktoken": version("tiktoken"), "encoding": encoding.name,
        "counts": {name: {"characters": len(text), "tokens": len(encoding.encode(text))}
                   for name, text in sources.items()},
    }, indent=2))


if __name__ == "__main__":
    main()
