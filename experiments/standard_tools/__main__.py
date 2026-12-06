"""Run or time one submitted tool in its own module namespace."""

import argparse
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

from .data import DEFAULT, DIMENSIONS, fixture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=("A", "B"))
    parser.add_argument("feature", choices=("standard", "report"))
    parser.add_argument("--measure", action="store_true", help="measure 100 warm calls to the submitted feature")
    args = parser.parse_args()
    source = Path(__file__).with_name("submissions") / args.arm
    if not (source / f"{args.feature}.py").is_file():
        parser.error("no source submission for this arm and feature")
    # Each invocation imports the sealed submission under its original module names.
    sys.path.insert(0, str(source))
    if args.feature == "standard":
        from standard import surplus_change as execute
    else:
        from report import operations_report as execute
    scope, feeds = dict(zip(DIMENSIONS, DEFAULT)), fixture()
    if not args.measure:
        print(execute(scope, feeds))
        return
    for _ in range(5):
        expected = execute(scope, feeds)
    samples = []
    for _ in range(100):
        start = perf_counter_ns()
        result = execute(scope, feeds)
        samples.append(perf_counter_ns() - start)
        if result != expected:
            raise ValueError("in-memory fixture returned inconsistent outputs")
    print(json.dumps({"arm": args.arm, "feature": args.feature, "samples": len(samples),
                      "median_us": median(samples) / 1000}))


if __name__ == "__main__":
    main()
