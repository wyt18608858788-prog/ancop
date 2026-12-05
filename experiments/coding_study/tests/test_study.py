import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from experiments.coding_study import study


PROFILE = {
    "model": "self-test placeholder",
    "reasoning": {"effort": "fixed"},
    "sampling": {"seed": 17},
    "budget": {"wall_seconds": 60, "tokens": 2000, "tool_calls": 12},
    "grader_timeout_seconds": 15,
}


class StudyTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(dir=os.environ.get("ANCOP_STUDY_TMP"))
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def prepare(self, arm, task):
        target = self.root / f"{arm}-{task}"
        manifest = study.prepare(arm, task, target, PROFILE)
        return target, manifest

    def test_only_the_treatment_varies_for_all_six_tasks(self):
        for task in study.TASKS:
            starts = {arm: self.prepare(arm, task) for arm in "ABC"}
            manifests = [manifest for _, manifest in starts.values()]
            self.assertEqual(len({m["fixture_sha256"] for m in manifests}), 1)
            self.assertEqual(len({m["task_sha256"] for m in manifests}), 1)
            self.assertEqual(len({m["profile_sha256"] for m in manifests}), 1)
            self.assertIsNone(manifests[0]["contract_sha256"])
            self.assertEqual(manifests[1]["contract_sha256"], manifests[2]["contract_sha256"])
            workspaces = {arm: root / "workspace" for arm, (root, _) in starts.items()}
            self.assertEqual((workspaces["B"] / "CAPABILITIES.ancl").read_bytes(),
                             (workspaces["C"] / "CAPABILITIES.ancl").read_bytes())
            for arm, (root, manifest) in starts.items():
                workspace = root / "workspace"
                self.assertEqual((workspace / "CAPABILITIES.ancl").exists(), arm != "A")
                self.assertEqual((workspace / "ancl").exists(), arm == "C")
                self.assertEqual((workspace / "ancl_support.py").exists(), arm == "C")
                self.assertEqual((workspace / "ANCOP.md").exists(), arm == "C")
                self.assertEqual((workspace / "ancop_example.py").exists(), arm == "C")
                self.assertTrue((workspace / "DELIVERY.md").is_file())
                fixture = study.ROOT / "fixture"
                for shared in fixture.rglob("*"):
                    relative = shared.relative_to(fixture)
                    if shared.is_file() and "__pycache__" not in relative.parts:
                        self.assertEqual((workspace / relative).read_bytes(), shared.read_bytes())
                self.assertEqual(hashlib.sha256((workspace / "TASK.md").read_bytes()).hexdigest(),
                                 manifest["task_sha256"])
                self.assertFalse((workspace / ".git").exists())
                self.assertFalse((workspace / "rehearsal_judge.py").exists())
                process = subprocess.run(
                    [sys.executable, "-E", "-B", "-m", "unittest", "discover", "-s", "tests", "-q"],
                    cwd=workspace, capture_output=True, text=True)
                self.assertEqual(process.returncode, 0, process.stderr)
            baseline = study.grade(starts["A"][0], study.ROOT / "rehearsal_judge.py", "first")
            self.assertEqual(baseline["verdict"], "functional_error", baseline)
            self.assertFalse(baseline["feature"]["passed"])
            self.assertTrue(baseline["regression"]["passed"])

    def test_existing_destination_and_embedded_grader_are_rejected(self):
        run, _ = self.prepare("A", "stock-summary")
        with self.assertRaises(FileExistsError):
            study.prepare("A", "stock-summary", run, PROFILE)
        judge = run / "workspace" / "grader.py"
        judge.touch()
        result = study.grade(run, judge, "final")
        self.assertEqual(result["verdict"], "grader_error")
        self.assertIn("outside", result["error"])

    def test_grader_error_is_distinct_from_candidate_failure(self):
        run, _ = self.prepare("B", "stock-summary")
        judge = self.root / "invalid.py"
        judge.write_text('print("broken evaluator output")\n', encoding="utf-8")
        report = study.grade(run, judge, "final")
        self.assertEqual(report["verdict"], "grader_error")
        self.assertIsNone(report["feature"])
        self.assertGreaterEqual(report["grader_wall_ns"], 0)

    def test_workspace_example_runs_and_catalog_source_is_diagnosed(self):
        run, _ = self.prepare("C", "dispatch-cost")
        workspace = run / "workspace"
        self.assertTrue((workspace / "ancop_example.py").is_file())
        example = subprocess.run([sys.executable, "-E", "-B", "ancop_example.py"],
                                 cwd=workspace, capture_output=True, text=True)
        self.assertEqual(example.returncode, 0, example.stderr)
        self.assertEqual(example.stdout.splitlines(), ["SAT", "11"])
        wrong_source = """
from pathlib import Path
from ancl.semantics import CompileError
from ancl_support import probe
try:
    probe({}, Path('CAPABILITIES.ancl').read_text(encoding='utf-8'))
except CompileError as error:
    assert 'one goal' in str(error) and 'use depot;' in str(error), error
else:
    raise AssertionError('accepted a capability catalog as goal source')
"""
        diagnostic = subprocess.run([sys.executable, "-E", "-B", "-c", wrong_source],
                                    cwd=workspace, capture_output=True, text=True)
        self.assertEqual(diagnostic.returncode, 0, diagnostic.stderr)

    def test_pinned_engine_reuses_shared_functions_and_keeps_unknown(self):
        run, _ = self.prepare("C", "dispatch-cost")
        probe = """
from decimal import Decimal
from depot.catalog import load_catalog
from ancl.semantics import Value, RuntimeErrorANCL
from ancl.core import SearchLimits
from ancl_support import probe
data = load_catalog('catalog.csv')
source = '''
use depot;
given demand: Request<North,Bolt>;
goal G { output: ShipmentCost<North,Bolt>; allow: read, pure; resolve: registry; compose: auto; }
'''
checked = probe(data, source)
assert checked.status == 'SAT', checked.decision
facts = {'demand': Value('Request', ('North', 'Bolt'), Decimal(12))}
outcome, elapsed = checked.execute(facts)
assert outcome.result.payload == Decimal('16.45'), outcome.result
assert elapsed >= 0 and checked.compile_wall_ns >= 0
assert {step['implementation'] for step in outcome.trace} == {
    'stock.on_hand', 'stock.reserved', 'stock.available', 'stock.fill',
    'pricing.unit_price', 'pricing.line_total'}
limited = probe(data, source, limits=SearchLimits(max_visits=1))
assert limited.status == 'UNKNOWN' and limited.observation == 'search_incomplete'
try:
    limited.execute(facts)
except ValueError:
    pass
else:
    raise AssertionError('execution without a plan')
denied = probe(data, source, grants=frozenset({'depot.stock.read'}))
assert denied.status == 'UNSAT' and denied.observation == 'review_catalog_and_constraints'
assert any('missing permission' in d for d in denied.decision.diagnostics)
mismatch = probe(data, source.replace('Request<North,Bolt>', 'Request<South,Bolt>'))
assert mismatch.status == 'UNSAT' and mismatch.observation == 'review_catalog_and_constraints'
absent = probe(data, source.replace('given demand: Request<North,Bolt>;', 'type NewUnits<D,P>: decimal;')
                 .replace('ShipmentCost<North,Bolt>', 'NewUnits<North,Bolt>'))
assert absent.status == 'UNSAT' and absent.observation == 'no_declared_producer'
try:
    checked.execute({'demand': Value('Request', ('North', 'Bolt'), Decimal(-1))})
except RuntimeErrorANCL as e:
    assert 'nonnegative' in str(e)
else:
    raise AssertionError('missing value constraint')
"""
        process = subprocess.run([sys.executable, "-E", "-B", "-c", probe],
                                 cwd=run / "workspace", capture_output=True, text=True)
        self.assertEqual(process.returncode, 0, process.stderr)
