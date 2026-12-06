"""Measure source spans and equal-work runtime for the 015 and 016A definitions."""

import argparse
import ast
from importlib.metadata import version
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

from ancl.syntax import parse
from experiments.semantic_finance.host import finance_resolver
from experiments.standard_tools.registration import extend

from . import finance

LEGACY = Path(__file__).resolve().parents[1] / "standard_tools/submissions/B"


def source_counts(legacy_controller):
    import tiktoken

    encoding = tiktoken.get_encoding("o200k_base")

    def counts(blocks):
        return {"lines": sum(len(block.splitlines()) for block in blocks),
                "tokens": sum(len(encoding.encode(block)) for block in blocks)}

    def parts(path):
        source = path.read_text(encoding="utf-8")
        return source, {node.name: node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef)}

    def lines(source, first, last):
        return "".join(source.splitlines(keepends=True)[first - 1:last])

    old_standard, standard_defs = parts(LEGACY / "standard.py")
    old_report, report_defs = parts(LEGACY / "report.py")
    old_ancl = [(LEGACY / name).read_text(encoding="utf-8") for name in ("standard.ancl", "report.ancl")]
    new, new_defs = parts(Path(finance.__file__))
    new_authoring = new.split('\nif __name__ == "__main__":', 1)[0].rstrip() + "\n"
    callbacks = ((old_standard, standard_defs["_compare"]), (old_report, report_defs["_format_report"]))
    new_callbacks = (new_defs["compare_surplus"], new_defs["format_report"])
    report_body = report_defs["operations_report"].body
    old_types = ["".join(line for line in source.splitlines(keepends=True) if not line.startswith("implement "))
                 for source in old_ancl]
    new_types = [lines(new, node.decorator_list[0].lineno, node.body[0].lineno - 1) for node in new_callbacks]
    new_types.extend(line for line in new.splitlines(keepends=True) if " = TypeDecl(" in line)
    old_binding = [line for source in old_ancl for line in source.splitlines(keepends=True) if line.startswith("implement ")]
    old_binding.extend((lines(old_standard, standard_defs["standard_resolver"].lineno,
                              standard_defs["standard_resolver"].end_lineno),
                        lines(old_report, report_body[1].lineno, report_body[2].end_lineno)))
    new_binding = [line for line in new.splitlines(keepends=True) if " = build_catalog(" in line]
    new_binding.extend(lines(new, new_defs[name].lineno, new_defs[name].end_lineno)
                       for name in ("standard_resolver", "report_resolver"))
    new_guide = Path(__file__).with_name("README.md").read_text(encoding="utf-8").split("## Authoring\n", 1)[1]
    new_guide = new_guide.split("\n## ", 1)[0].strip() + "\n"
    result = {
        "encoding": encoding.name, "tiktoken": version("tiktoken"),
        "whole_authoring": [counts([old_standard, old_report, *old_ancl]), counts([new_authoring])],
        "callback_bodies": [counts([lines(source, node.body[0].lineno, node.end_lineno) for source, node in callbacks]),
                            counts([lines(new, node.body[0].lineno, node.end_lineno) for node in new_callbacks])],
        "semantic_declarations": [counts(old_types), counts(new_types)],
        "binding_and_registration": [counts(old_binding), counts(new_binding)],
        "framework": [counts([(LEGACY.parents[1] / "registration.py").read_text(encoding="utf-8")]),
                      counts([(LEGACY.parents[3] / "ancl/capability_definition.py").read_text(encoding="utf-8")])],
        "new_authoring_guide": counts([new_guide]),
    }
    if legacy_controller:
        module = ast.parse(legacy_controller.read_text(encoding="utf-8"))
        guide, = (node.value.value for node in module.body if isinstance(node, ast.Assign)
                  and any(isinstance(target, ast.Name) and target.id == "INTERFACE" for target in node.targets))
        result["old_authoring_guide"] = counts([guide])
    return result


def median_pair(legacy, current):
    expected = legacy()
    pairs = (("015", legacy), ("016A", current))
    samples = {label: [] for label, _ in pairs}
    for idx in range(105):
        for label, call in (pairs if idx % 2 == 0 else reversed(pairs)):
            start = perf_counter_ns()
            actual = call()
            elapsed = perf_counter_ns() - start
            if actual != expected:
                raise ValueError(f"{label}: output changed during measurement")
            if idx >= 5:
                samples[label].append(elapsed)
    return {label: round(median(durations) / 1000, 2) for label, durations in samples.items()}


def runtime_counts():
    sys.path.insert(0, str(LEGACY))
    import standard as old_standard
    import report as old_report
    sys.path.pop(0)

    scope, feeds = dict(zip(finance.DIMENSIONS, finance.DEFAULT)), finance.fixture()
    standard_program = parse((LEGACY / "standard.ancl").read_text(encoding="utf-8"))
    report_program = parse((LEGACY / "report.ancl").read_text(encoding="utf-8"))
    old_std = extend(finance_resolver(feeds), "standard", standard_program, {"standard.compare": old_standard._compare})
    old_rep = extend(old_std, "operations_report", report_program, {"report.format": old_report._format_report})
    new_std, new_rep = finance.standard_resolver(feeds), finance.report_resolver(feeds)
    return {
        "standard_entry_us": median_pair(lambda: old_standard.surplus_change(scope, feeds),
                                         lambda: finance.surplus_change(scope, feeds)),
        "report_entry_us": median_pair(lambda: old_report.operations_report(scope, feeds),
                                       lambda: finance.operations_report(scope, feeds)),
        "standard_registered_us": median_pair(lambda: finance._run(old_std, "SurplusChange", scope),
                                              lambda: finance._run(new_std, "SurplusChange", scope)),
        "report_registered_us": median_pair(lambda: finance._run(old_rep, "OperationsReport", scope),
                                            lambda: finance._run(new_rep, "OperationsReport", scope)),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tokens", action="store_true", help="count source lines and o200k_base tokens")
    parser.add_argument("--legacy-controller", type=Path, help="optional sealed 015 trial.py for the old interface guide")
    args = parser.parse_args()
    report = source_counts(args.legacy_controller) if args.tokens else runtime_counts()
    print(json.dumps(report, indent=2))
