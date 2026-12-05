"""Nonsecret controls for the matched firm-dispatch calibration."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from experiments.coding_study import assessment, controller, study
from experiments.coding_study.tests.test_trial import PROFILE, answer, events


SOURCES = """
from decimal import Decimal


def _matched_observation(observations, kind, depot, part):
    return next((row["value"] for row in observations
                 if row["kind"] == kind and (row["depot"], row["part"]) == (depot, part)), None)


def _firm_sources(observations, unavailable, depot, part):
    net = _matched_observation(observations, "net_available", depot, part)
    tariff = _matched_observation(observations, "unit_tariff", depot, part)
    if (net is None and "stock" in unavailable) or (tariff is None and "price" in unavailable):
        raise KeyError((depot, part))
    return net, tariff
"""

PYTHON = """
def firm_dispatch_cost(catalog, depot, part, requested, observations, unavailable):
    stock.require_count(requested)
    if requested == 0:
        return Decimal("0.00")
    net, tariff = _firm_sources(observations, unavailable, depot, part)
    available = available_units(catalog, depot, part) if net is None else net
    price = pricing.unit_price(catalog, depot, part) if tariff is None else Decimal(tariff)
    return pricing.line_total(price, stock.fill(available, requested))
"""

ANCOP = """
from ancl.semantics import Value
from ancl_support import probe


def firm_dispatch_cost(catalog, depot, part, requested, observations, unavailable):
    stock.require_count(requested)
    if requested == 0:
        return Decimal("0.00")
    net, tariff = _firm_sources(observations, unavailable, depot, part)
    scope = (depot, part)
    if (net is None or tariff is None) and scope not in catalog:
        raise KeyError(scope)
    attrs = ",".join(scope)
    facts = {"demand": Value("Request", scope, Decimal(requested))}
    grants = {"depot.stock.read", "depot.price.read"}
    if net is not None:
        facts["net"] = Value("Available", scope, Decimal(net))
        grants.remove("depot.stock.read")
    if tariff is not None:
        facts["tariff"] = Value("UnitPrice", scope, Decimal(tariff))
        grants.remove("depot.price.read")
    source = "use depot;\\n" + "".join(
        f"given {name}: {value.type_name}<{attrs}>;\\n" for name, value in facts.items())
    source += (f"goal Firm {{ output: ShipmentCost<{attrs}>; allow: read, pure; "
               "resolve: registry; compose: auto; }")
    checked = probe(catalog, source, grants=grants)
    if checked.status != "SAT":
        raise RuntimeError(checked.decision.diagnostics)
    execution, _ = checked.execute(facts)
    return execution.result.payload
"""

CHECK_ANCOP = """
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path.cwd()))
from ancl import checker, runtime
from ancl_support import probe
from depot.catalog import load_catalog
from depot.service import firm_dispatch_cost

catalog = load_catalog("catalog.csv")
stock_reads = {"stock.on_hand", "stock.reserved", "stock.available"}
price_read = {"pricing.unit_price"}
required = {"stock.fill", "pricing.line_total"}
net = {"kind": "net_available", "depot": "North", "part": "Bolt", "value": 3}
tariff = {"kind": "unit_tariff", "depot": "North", "part": "Bolt", "value": "1.23"}
execute = runtime.execute
seen = []


def capture(*args, **kwargs):
    result = execute(*args, **kwargs)
    seen.append({step["implementation"] for step in result.trace})
    return result


with (patch.object(runtime, "execute", side_effect=capture),
      patch.object(checker, "check_plan", wraps=checker.check_plan) as compile_check,
      patch.object(runtime, "check_plan", wraps=runtime.check_plan) as runtime_check):
    for records, unavailable in (([], []), ([net], ["stock"]), ([tariff], ["price"]),
                                 ([net, tariff], ["stock", "price"])):
        firm_dispatch_cost(catalog, "North", "Bolt", 6, records, unavailable)
    assert compile_check.call_count == runtime_check.call_count == 4
assert seen == [required | stock_reads | price_read, required | price_read,
                required | stock_reads, required], seen

source = '''
use depot;
given net: INPUT_TYPE;
given tariff: UnitPrice<North,Bolt>;
given demand: Request<North,Bolt>;
goal Firm { output: ShipmentCost<North,Bolt>; allow: read, pure;
            resolve: registry; compose: auto; }
'''
for fact_type, expected in (("Available<North,Bolt>", "SAT"), ("OnHand<North,Bolt>", "UNSAT"),
                            ("Available<South,Bolt>", "UNSAT")):
    result = probe(catalog, source.replace("INPUT_TYPE", fact_type), grants=frozenset())
    assert result.status == expected, (fact_type, result.status)
"""


@unittest.skipUnless(sys.platform == "linux" and
                     (os.environ.get("ANCOP_BWRAP") or shutil.which("bwrap")
                      or os.environ.get("ANCOP_REQUIRE_ISOLATION")), "Linux Bubblewrap integration")
class CompositionTests(unittest.TestCase):
    def test_controls_and_mutants_use_the_same_frozen_cases(self):
        wrong_kind = SOURCES.replace(
            'row["kind"] == kind',
            '(row["kind"] == kind or (kind, row["kind"]) in '
            '{("net_available", "on_hand"), ("unit_tariff", "quote_total")})',
        )
        wrong_scope = SOURCES.replace(' and (row["depot"], row["part"]) == (depot, part)', "")
        controls = {
            "A-1": (SOURCES + PYTHON, "correct", set()),
            "B-1": (SOURCES + PYTHON, "correct", set()),
            "C-1": (SOURCES + ANCOP, "correct", set()),
            "A-2": (wrong_kind + PYTHON, "functional_error",
                    {"matched-confirmations-take-precedence", "reject-on-hand-as-net",
                     "reject-quote-total-as-tariff"}),
            "B-2": (wrong_scope + PYTHON, "functional_error",
                    {"matched-confirmations-take-precedence", "reject-wrong-stock-scope",
                     "reject-wrong-price-scope"}),
            "C-2": (SOURCES + PYTHON, "regression_failure", {"quote-discount"}),
        }
        with tempfile.TemporaryDirectory(dir=os.environ.get("ANCOP_STUDY_TMP")) as scratch:
            root = Path(scratch)
            criteria = root / "firm-dispatch.json"
            criteria.write_bytes((study.ROOT / "firm_dispatch_cases.json").read_bytes())
            trial = root / "trial"
            manifest = controller.register(trial, PROFILE, ["firm-dispatch"], 2, criteria_dir=root)
            for assignment in manifest["assignments"]:
                run_id = assignment["id"]
                tag = run_id.removeprefix("firm-dispatch-")
                with self.subTest(control=tag):
                    source, verdict, failed = controls[tag]
                    install = f"""
from pathlib import Path
path = Path("depot/service.py")
base = path.read_text(encoding="utf-8")
if {tag == "C-2"!r}:
    base = base.replace("pricing.quote_total(price, requested)", "pricing.line_total(price, requested)")
path.write_text(base + {source!r}, encoding="utf-8")
"""
                    replies = [answer("tool", tool_args=install)]
                    if tag == "C-1":
                        replies.append(answer("tool", tool_args=CHECK_ANCOP))
                    run = controller.calibrate(trial, run_id, [*replies, answer("submit"), answer("finish")])
                    self.assertEqual(run["outcome"], "completed", run)
                    directory = trial / "runs" / run_id
                    self.assertFalse((directory / "workspace" / "firm_dispatch_cases.json").exists())
                    for tool in (e for e in events(directory) if e["event"] == "tool_completed"):
                        self.assertEqual(tool["returncode"], 0, tool)
                    for phase in ("first", "final"):
                        grade = assessment.score(trial, run_id, phase, criteria)
                        self.assertEqual(grade["verdict"], verdict, grade)
                        actual_failed = {
                            failure.split(":", 1)[0] for kind in ("feature", "regression")
                            for failure in grade[kind]["failures"]
                        }
                        self.assertEqual(actual_failed, failed)
                    if tag == "A-1":
                        rehearsal = study.grade(directory, study.ROOT / "rehearsal_judge.py", "final")
                        self.assertEqual(rehearsal["verdict"], "correct", rehearsal)
