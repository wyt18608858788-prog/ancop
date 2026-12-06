"""Run a sealed 017 submission and optionally verify its normal entry path."""

import argparse
import sys
from decimal import Decimal
from pathlib import Path

from .stock import DEFAULT, DIMENSIONS, GRANTS, fixture


def check_python(entry, args):
    from .python_tools import Inventory

    original = Inventory.available

    def shifted(inventory, scope):
        return original(inventory, scope) + Decimal(7)

    Inventory.available = shifted
    try:
        assert entry(*args) == Decimal(13)
    finally:
        Inventory.available = original


def check_ancop(entry, args):
    from ancl import runtime

    original = runtime.execute
    plans = []

    def capture(plan, host, grants, **kwargs):
        plans.append(plan)
        return original(plan, host, grants, **kwargs)

    runtime.execute = capture
    try:
        assert entry(*args) == Decimal(20)
    finally:
        runtime.execute = original
    assert any(plan.goal.output.name == "Replenishment" and
               {"CountAvailable", "ReadTarget"} <= {step.contract.name for step in plan.steps} for plan in plans)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=("A", "B", "C"))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    source = Path(__file__).with_name("submissions") / args.arm
    sys.path.insert(0, str(source))
    from standard import replenishment

    inputs = dict(zip(DIMENSIONS, DEFAULT)), fixture(), GRANTS
    quantity = replenishment(*inputs)
    print(quantity)
    if args.check:
        assert quantity == Decimal(20)
        check = check_python if args.arm == "A" else check_ancop
        check(replenishment, inputs)
        print("ENTRY_COMPOSITION_OK")


if __name__ == "__main__":
    main()
