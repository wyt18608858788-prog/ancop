"""Run an observed 016B feature in the submitted module namespace."""

import argparse
import json
import sys
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from .data import ALL_GRANTS, DEFAULT, DIMENSIONS, fixture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=("A", "B"))
    parser.add_argument("feature", choices=("standard", "report", "detached"))
    parser.add_argument("--measure", action="store_true")
    args = parser.parse_args()
    source = Path(__file__).with_name("submissions") / args.arm
    module = "ancop" if args.feature == "detached" else args.feature
    if not (source / f"{module}.py").is_file():
        parser.error("no submitted source for this arm and feature")
    sys.path.insert(0, str(source))
    if args.feature == "standard":
        from standard import analyze as execute
    elif module == "report":
        from report import operations_report as execute
    else:
        from ancop import analyze as execute
    inputs = (dict(zip(DIMENSIONS, DEFAULT)), fixture(), ALL_GRANTS)
    if not args.measure:
        result = execute(*inputs)
        if isinstance(result, dict):
            for key, value in result.items():
                print(key, value.amount, value.status, value.sources, value.verification)
        else:
            print(result)
        return
    for _ in range(5):
        expected = execute(*inputs)
    samples = []
    for _ in range(100):
        start = perf_counter_ns()
        result = execute(*inputs)
        samples.append(perf_counter_ns() - start)
        if result != expected:
            raise ValueError("in-memory fixture returned inconsistent outputs")
    print(json.dumps({"arm": args.arm, "feature": args.feature, "samples": len(samples),
                      "median_us": median(samples) / 1000}))


if __name__ == "__main__":
    main()
