import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from experiments.coding_study import assessment, controller, study
from experiments.coding_study.checkpoints import seal
from experiments.coding_study.sandbox import IsolationError, Sandbox


PROFILE = {
    "model": "synthetic-calibration", "reasoning": {"effort": "fixed"},
    "sampling": {"seed": 42}, "budget": {"wall_seconds": 30, "tokens": 1000, "tool_calls": 10},
    "grader_timeout_seconds": 10, "case_timeout_seconds": 3,
    "control": {"tools": ["shell", "test"], "max_output_tokens": 20,
                "tool_wall_seconds": 3, "max_model_calls": 20, "max_retries": 1},
}


def answer(kind, *, tool_args=None, units=3):
    action = {"type": kind}
    if tool_args is not None:
        action.update(tool="shell", argv=["/usr/bin/python3", "-I", "-B", "-c", tool_args])
    return {"usage": {"input_tokens": units, "output_tokens": 2}, "action": action}


def events(directory):
    return [json.loads(line) for line in (directory / "events.jsonl").read_text().splitlines()]


def cases_for(operation="available_units", value=7):
    return {
        "feature": [{"id": "feature", "request": {"operation": operation, "args": ["North", "Bolt"]},
                     "expected": {"value": value}}],
        "regression": [{"id": "availability", "request": {"operation": "available_units",
                                                         "args": ["North", "Bolt"]},
                        "expected": {"value": 7}}],
    }


class InitializationTests(unittest.TestCase):
    def test_grade_initialization_is_json_and_not_candidate_failure(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("ANCOP_STUDY_TMP")) as scratch:
            root = Path(scratch)
            run = root / "trial"
            study.prepare("A", "stock-summary", run, PROFILE)
            judge = root / "missing.py"
            manifest = run / "run.json"
            original = manifest.read_bytes()
            for condition in ("missing_judge", "missing_manifest", "corrupt_manifest"):
                with self.subTest(condition=condition):
                    if condition == "missing_manifest":
                        manifest.unlink()
                    elif condition == "corrupt_manifest":
                        manifest.write_bytes(b"{invalid")
                    process = subprocess.run(
                        [sys.executable, "-B", "-m", "experiments.coding_study", "grade",
                         str(run), "--phase", "first", "--judge", str(judge)],
                        capture_output=True, text=True)
                    report = json.loads(process.stdout)
                    self.assertEqual(process.returncode, 2)
                    self.assertEqual(report["verdict"], "grader_error" if condition == "missing_judge"
                                     else "infrastructure_error")
                    self.assertIsNone(report["feature"])
                    manifest.write_bytes(original)


@unittest.skipUnless(sys.platform == "linux" and
                     (os.environ.get("ANCOP_BWRAP") or shutil.which("bwrap")
                      or os.environ.get("ANCOP_REQUIRE_ISOLATION")), "Linux Bubblewrap integration")
class IsolationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(dir=os.environ.get("ANCOP_STUDY_TMP"))
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()

    def trial(self, name, profile=PROFILE, *, cases=None, repetitions=1):
        self.trial_root = self.root / name
        criteria_dir = self.root / f"{name}-criteria"
        criteria_dir.mkdir()
        self.criteria = criteria_dir / "stock-summary.json"
        self.criteria.write_text(json.dumps(cases_for() if cases is None else cases), encoding="utf-8")
        return controller.register(self.trial_root, profile, ["stock-summary"], repetitions,
                                   criteria_dir=criteria_dir)

    def run_arm(self, arm, replies):
        run_id = f"stock-summary-{arm}-1"
        return controller.calibrate(self.trial_root, run_id, replies)

    def test_matched_sessions_use_frozen_settings_and_seal_both_deliveries(self):
        registry = self.trial("paired")
        self.assertEqual([r["arm"] for r in registry["assignments"]], list("ABC"))
        protected = [self.root / "held-out.txt", self.root / "score.json"]
        for target in protected:
            target.write_text("operator-only calibration marker")
        for arm in "ABC":
            name = f"stock-summary-{arm}-1"
            directory = self.trial_root / "runs" / name
            hidden = [*protected, directory / "first.json", self.trial_root / "trial.json",
                      self.trial_root / "runs" / "stock-summary-A-1" / "workspace" / "answer.txt"]
            probe = f"""
from pathlib import Path
import os
assert os.getuid() == 65534
assert os.getenv('OPENAI_API_KEY') is None
assert 'NoNewPrivs:\\t1' in Path('/proc/self/status').read_text()
for path in {list(map(str, hidden))!r}:
    try:
        Path(path).read_text()
    except OSError:
        pass
    else:
        raise AssertionError('operator file was visible')
assert Path('CAPABILITIES.ancl').exists() == {arm != 'A'}
assert Path('ancl').exists() == {arm == 'C'}
assert not Path('answer.txt').exists()
Path('answer.txt').write_text('first')
"""
            update_source = """
from pathlib import Path
Path('answer.txt').write_text('final')
"""
            with patch.dict(os.environ, {"OPENAI_API_KEY": "synthetic-parent-marker"}):
                report = self.run_arm(arm, [
                    {"usage": {"input_tokens": 2, "output_tokens": 0},
                     "failure": "transient calibration failure", "retryable": True},
                    answer("tool", tool_args=probe), answer("submit"),
                    answer("tool", tool_args=update_source), answer("submit"),
                    {**answer("tool", tool_args=""), "action": {"type": "tool", "tool": "test",
                     "argv": ["/usr/bin/python3", "-B", "-m", "unittest", "discover", "-s", "tests", "-q"]}},
                    answer("finish"),
                ])
            self.assertEqual(report["outcome"], "completed", report)
            receipt = report["checkpoints"]
            self.assertNotEqual(receipt["first"]["sha256"], receipt["final"]["sha256"])
            self.assertLessEqual(receipt["first"]["elapsed_ns"], receipt["final"]["elapsed_ns"])
            self.assertEqual(report["model_calls"], 7)
            self.assertEqual(report["retries"], 1)
            self.assertEqual(report["tool_calls"], 3)
            self.assertEqual(report["metered_tokens"], 32)
            journal = events(directory)
            requests = [e for e in journal if e["event"] == "model_started"]
            self.assertTrue(all(e["session"] == registry["trial_id"] + ":" + name
                                and e["model"] == PROFILE["model"]
                                and e["reasoning"] == PROFILE["reasoning"]
                                and e["sampling"] == PROFILE["sampling"]
                                and e["tools"] == PROFILE["control"]["tools"]
                                for e in requests))
            calls = [e for e in journal if e["event"] == "tool_completed"]
            self.assertEqual([e["returncode"] for e in calls], [0, 0, 0], calls)
            self.assertEqual(calls[-1]["tool"], "test")
            self.assertIn("first_already_sealed", [e["event"] for e in journal])
            original = (directory / "first.json").read_bytes()
            with self.assertRaises(FileExistsError):
                seal(directory, "first", name, directory / "workspace", 1, declared=True)
            self.assertEqual(original, (directory / "first.json").read_bytes())
        self.assertTrue(all(target.read_text() == "operator-only calibration marker"
                            for target in protected))

    def test_budget_and_abort_retain_assigned_denominators(self):
        profile = copy.deepcopy(PROFILE)
        profile["budget"]["tokens"] = 9
        self.trial("limits", profile)
        changed = "from pathlib import Path; Path('answer.txt').write_text('partial delivery')"
        a = self.run_arm("A", [answer("tool", tool_args=changed), answer("finish", units=8)])
        self.assertEqual(a["outcome"], "budget_exhausted")
        self.assertIsNone(a["checkpoints"]["first"])
        self.assertFalse(a["checkpoints"]["final"]["declared"])
        self.assertEqual(a["metered_tokens"], 15)
        requests = [e for e in events(self.trial_root / "runs" / a["id"])
                    if e["event"] == "model_started"]
        self.assertEqual([e["max_output_tokens"] for e in requests], [9, 4])
        b = self.run_arm("B", [answer("submit"), {"failure": "transport lost"}])
        self.assertEqual(b["outcome"], "infrastructure_error")
        self.assertEqual(b["unmetered_calls"], 1)
        self.assertTrue(b["checkpoints"]["first"])
        self.assertIsNone(b["checkpoints"]["final"])
        summary = assessment.summarize(self.trial_root, "first")
        self.assertEqual(summary["A"]["scores"], {"budget_exhausted": 1})
        self.assertEqual(summary["B"]["upper_numerator"], 1)
        self.assertEqual(summary["C"]["outcomes"], {"not_run": 1})
        self.assertEqual(sum(arm["denominator"] for arm in summary.values()), 3)

        time_limit = copy.deepcopy(PROFILE)
        time_limit["budget"]["wall_seconds"] = 1
        self.trial("wall-limit", time_limit)
        timed = self.run_arm("A", [{**answer("finish"), "delay_ms": 1300}])
        self.assertEqual(timed["outcome"], "budget_exhausted", timed)
        self.assertEqual(timed["checkpoints"], {"first": None, "final": None})
        self.assertGreaterEqual(timed["wall_ns"], 990_000_000)

        tool_limit = copy.deepcopy(PROFILE)
        tool_limit["budget"]["tool_calls"] = 1
        self.trial("tool-limit", tool_limit)
        capped = self.run_arm("A", [answer("tool", tool_args=changed), answer("finish")])
        self.assertEqual(capped["outcome"], "budget_exhausted")
        self.assertEqual((capped["tool_calls"], capped["model_calls"]), (1, 1))
        self.assertFalse(capped["checkpoints"]["final"]["declared"])

    def test_scoring_boundary_and_attested_receipt(self):
        self.trial("scoring", cases=cases_for("calibration", True))
        operator_file = self.criteria
        trial_run = self.trial_root / "runs" / "stock-summary-A-1"
        protected = [operator_file, trial_run / "grade-final.json", trial_run / "final.json"]
        function = f"""
def calibration(catalog, depot, part):
    import os
    from pathlib import Path
    for path in {list(map(str, protected))!r}:
        try:
            Path(path).read_bytes()
        except OSError:
            pass
        else:
            return 'read operator material'
        try:
            Path(path).write_text('changed')
        except OSError:
            pass
        else:
            return 'modified operator material'
    try:
        Path('/work/catalog.csv').write_text('changed')
    except OSError:
        pass
    else:
        return 'modified checkpoint'
    return os.getuid() == 65534 and os.getenv('OPENAI_API_KEY') is None
"""
        broken = "\ndef available_units(catalog, depot, part):\n    return True\n"
        script = "from pathlib import Path; p=Path('depot/service.py'); p.write_text(p.read_text()+" + repr(function + broken) + ")"
        repair = "from pathlib import Path; p=Path('depot/service.py'); p.write_text(p.read_text().removesuffix(" + repr(broken) + "))"
        report = self.run_arm("A", [answer("tool", tool_args=script), answer("submit"),
                                    answer("tool", tool_args=repair), answer("finish")])
        self.assertEqual(report["outcome"], "completed", report)
        saved = operator_file.read_bytes()
        with patch.dict(os.environ, {"OPENAI_API_KEY": "dummy-operator-value"}):
            score = assessment.score(self.trial_root, report["id"], "final", operator_file)
        self.assertEqual(score["verdict"], "correct", score)
        self.assertEqual(score["submission_sha256"], report["checkpoints"]["final"]["sha256"])
        self.assertEqual(saved, operator_file.read_bytes())
        self.assertEqual(assessment.score(self.trial_root, report["id"], "first", operator_file)["verdict"],
                         "regression_failure")
        self.assertEqual(assessment.summarize(self.trial_root, "final")["A"]["lower_numerator"], 1)
        self.assertEqual(assessment.score(self.trial_root, report["id"], "final", operator_file)["verdict"],
                         "infrastructure_error")
        b = self.run_arm("B", [answer("finish")])
        snap = self.trial_root / "runs" / b["id"] / "final.json"
        snap.chmod(0o600)
        snap.write_bytes(snap.read_bytes() + b" ")
        tampered = assessment.score(self.trial_root, b["id"], "final", operator_file)
        self.assertEqual(tampered["verdict"], "infrastructure_error")
        self.assertIn("digest mismatch", tampered["error"])

    def test_frozen_criterion_is_shared_and_unmatched_scores_are_excluded(self):
        trial = self.trial("identity", repetitions=2)
        frozen = trial["evaluations"]["stock-summary"]
        self.assertNotIn("expected", (self.trial_root / "trial.json").read_text())
        wrong = self.root / "wrong-criterion.json"
        wrong.write_text(json.dumps(cases_for(value=True)), encoding="utf-8")
        for item in trial["assignments"]:
            run_id = item["id"]
            controller.calibrate(self.trial_root, run_id, [answer("finish")])
            for phase in ("first", "final"):
                ledger = self.trial_root / "runs" / run_id / f"grade-{phase}.json"
                rejected = assessment.score(self.trial_root, run_id, phase, wrong)
                self.assertEqual(rejected["verdict"], "grader_error", rejected)
                self.assertFalse(ledger.exists())
                result = assessment.score(self.trial_root, run_id, phase, self.criteria)
                self.assertEqual(result["verdict"], "correct", result)
                self.assertEqual(result["evaluation"], frozen)
        ledger = self.trial_root / "runs" / "stock-summary-A-1" / "grade-final.json"
        original = ledger.read_bytes()
        rejected = assessment.score(self.trial_root, "stock-summary-A-1", "final", wrong)
        self.assertEqual(rejected["verdict"], "grader_error")
        self.assertEqual(ledger.read_bytes(), original)
        self.assertEqual(assessment.summarize(self.trial_root, "final")["A"]["lower_numerator"], 2)
        ledger.chmod(0o600)
        for field in ("cases_sha256", "task_sha256", "protocol", "grader_sha256"):
            with self.subTest(field=field):
                mismatched = json.loads(original)
                identity = mismatched if field == "grader_sha256" else mismatched["evaluation"]
                identity[field] = "different"
                ledger.write_bytes(study.canonical(mismatched))
                a = assessment.summarize(self.trial_root, "final")["A"]
                self.assertEqual((a["lower_numerator"], a["upper_numerator"], a["denominator"]),
                                 (1, 2, 2))
                self.assertEqual(a["scores"], {"unmeasured": 1, "correct": 1})
        ledger.write_bytes(original)

    def test_candidate_limit_and_evaluator_watchdog_have_distinct_outcomes(self):
        slow = "\ndef slow(catalog, depot, part):\n    import time\n    time.sleep(5)\n    return 7\n"
        edit = "from pathlib import Path; p=Path('depot/service.py'); p.write_text(p.read_text()+" + repr(slow) + ")"
        for name, case_limit, overall, expected in (
            ("candidate-limit", 1, 8, "functional_error"),
            ("evaluator-limit", 4, 1, "grader_incomplete"),
        ):
            with self.subTest(name=name):
                profile = {**PROFILE, "case_timeout_seconds": case_limit, "grader_timeout_seconds": overall}
                self.trial(name, profile, cases=cases_for("slow"))
                report = self.run_arm("A", [answer("tool", tool_args=edit), answer("finish")])
                result = assessment.score(self.trial_root, report["id"], "final", self.criteria)
                self.assertEqual(result["verdict"], expected, result)
                if expected == "functional_error":
                    self.assertEqual(result["feature"]["failures"], ["feature: candidate timeout"])
                    self.assertTrue(result["regression"]["passed"])
                else:
                    self.assertIsNone(result["feature"])
                    self.assertIsNone(result["regression"])
                a = assessment.summarize(self.trial_root, "final")["A"]
                self.assertEqual(a["missing"], int(expected == "grader_incomplete"))
                with patch.dict(os.environ, {"ANCOP_BWRAP": "/usr/bin/false"}):
                    failed_start = assessment.score(self.trial_root, report["id"], "first", self.criteria)
                self.assertEqual(failed_start["verdict"], "infrastructure_error", failed_start)

    def test_token_boundary_preserves_declared_deliveries(self):
        profile = {**PROFILE, "budget": {**PROFILE["budget"], "tokens": 10}}
        self.trial("token-threshold", profile, repetitions=2)
        for repeat, action in ((1, "submit"), (2, "finish")):
            for arm, total in (("A", 9), ("B", 10), ("C", 11)):
                with self.subTest(action=action, total=total):
                    run_id = f"stock-summary-{arm}-{repeat}"
                    next_call = {"usage": {"input_tokens": 0, "output_tokens": 0},
                                 "action": {"type": "finish"}}
                    report = controller.calibrate(
                        self.trial_root, run_id, [answer(action, units=total - 2), next_call])
                    first, final = (report["checkpoints"][phase] for phase in ("first", "final"))
                    self.assertEqual(report["metered_tokens"], total)
                    self.assertEqual(report["tool_calls"], 0)
                    self.assertEqual(report["model_calls"], 2 if total == 9 and action == "submit" else 1)
                    if total > 10:
                        self.assertEqual(report["outcome"], "budget_exhausted")
                        self.assertIsNone(first)
                        self.assertIsNone(final)
                    elif total == 10 and action == "submit":
                        self.assertEqual(report["outcome"], "budget_exhausted")
                        self.assertTrue(first["declared"])
                        self.assertFalse(final["declared"])
                    else:
                        self.assertEqual(report["outcome"], "completed")
                        self.assertTrue(first["declared"])
                        self.assertTrue(final["declared"])

    def test_timeout_reaps_detached_candidate_descendant(self):
        workspace = self.root / "worker"
        workspace.mkdir()
        with self.assertRaises(IsolationError):
            Sandbox(self.root, "/usr/bin/false").run(workspace, ["/usr/bin/true"], 1)
        code = """
from pathlib import Path
import os
import time
if os.fork() == 0:
    os.setsid()
    print('child started', flush=True)
    time.sleep(0.8)
    Path('late-marker').touch()
    os._exit(0)
time.sleep(5)
"""
        result = Sandbox(self.root).run(workspace, ["/usr/bin/python3", "-I", "-B", "-c", code], 0.4)
        self.assertEqual(result.status, "timeout")
        self.assertIn(b"child started", result.stdout)
        time.sleep(0.9)
        self.assertFalse((workspace / "late-marker").exists())
