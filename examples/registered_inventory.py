"""Run with python -m examples.registered_inventory at the repository root."""

from __future__ import annotations

from ancl import TypeDecl, build_catalog, capability
from experiments.tool_access.access import connect
from experiments.tool_access.stock import DEFAULT, DIMENSIONS, GRANTS, fixture


@capability("LabelAvailable", version=1, effect="pure")
def label_available(stock: "AvailableStock<$D,$I,$U>") -> "AvailabilityLabel<$D,$I,$U>":
    """Display a checked quantity without modifying stock."""
    return f"available={stock.payload:f}"


LABELS = build_catalog("labels", label_available, types=(TypeDecl("AvailabilityLabel", DIMENSIONS, "text"),))


def main():
    tools = connect(fixture(), GRANTS)
    scope = dict(zip(DIMENSIONS, DEFAULT))
    print(tools.targets())
    print(tools.describe("AvailableStock"))
    available = tools.resolve("AvailableStock", scope=scope)
    if available.result is not None:
        print(available.result.payload, available.execution.value_provenance.labels, available.execution.verification)
    else:
        print(available.status, available.diagnostics)
    labeled = LABELS.register(tools).resolve("AvailabilityLabel", scope=scope)
    print(labeled.result.payload if labeled.result is not None else (labeled.status, labeled.diagnostics))


if __name__ == "__main__":
    main()
