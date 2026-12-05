"""Evaluate sealed artifacts with evaluator-side expectations and a worker RPC."""

import json
from pathlib import Path
import tempfile
from time import monotonic_ns

from .checkpoints import publish, restore
from .controller import evaluation_identity, load_trial, locate, read_json
from .sandbox import IsolationError, Sandbox
from .study import REPOSITORY, ROOT, canonical, digest, validate_cases, verdict


class GradingIncomplete(RuntimeError):
    """The evaluator's overall scoring window ended."""


SCORED = {"correct", "functional_error", "regression_failure"}
MISSING = {"unmeasured", "grader_error", "grader_incomplete", "infrastructure_error"}


def run_record(path, item, identity):
    record = read_json(path)
    if not isinstance(record, dict) or any(
        record.get(key) != value for key, value in {**item, **identity}.items()
    ):
        raise ValueError("run record does not match the frozen assignment")
    return record


def score(root, assignment, phase, cases_path):
    started = monotonic_ns()
    report = {"run_id": assignment, "phase": phase, "feature": None, "regression": None,
              "verdict": "infrastructure_error"}
    ledger = None
    try:
        if phase not in {"first", "final"}:
            raise ValueError("invalid checkpoint phase")
        root = Path(root).resolve(strict=True)
        trial = load_trial(root)
        item = locate(trial, assignment)
        identity = evaluation_identity(trial, item["task"])
        report.update(identity)
        directory = root / "runs" / assignment
        result = run_record(directory / "result.json", item, identity)
        receipt = result["checkpoints"][phase]
        if receipt is None:
            report["verdict"] = {
                "budget_exhausted": "budget_exhausted", "not_delivered": "not_delivered",
                "completed": "not_delivered", "infrastructure_error": "infrastructure_error",
            }[result["outcome"]]
            report["grader_wall_ns"] = monotonic_ns() - started
            return report
        report["submission_sha256"] = receipt["sha256"]

        report["verdict"] = "grader_error"
        path = Path(cases_path).resolve(strict=True)
        if path.is_relative_to(root / "runs") or path.is_relative_to(REPOSITORY):
            raise ValueError("evaluator cases must be outside participant runs and the checkout")
        raw = path.read_bytes()
        actual_sha256 = digest(raw)
        if actual_sha256 != identity["evaluation"]["cases_sha256"]:
            raise ValueError("criterion digest does not match the frozen evaluation")
        cases = json.loads(raw)
        validate_cases(cases)

        report.update(grader_sha256=actual_sha256, verdict="infrastructure_error")
        ledger = directory / f"grade-{phase}.json"
        if ledger.exists():
            raise FileExistsError("this checkpoint was already scored")
        profile = trial["profile"]
        deadline = monotonic_ns() + profile["grader_timeout_seconds"] * 1_000_000_000
        with tempfile.TemporaryDirectory(dir=root) as scratch:
            workspace = Path(scratch).resolve(strict=True)
            if workspace.parent != root or not workspace.is_dir():
                raise ValueError("unexpected candidate scratch directory")
            restore(directory, phase, assignment, receipt, workspace)
            sandbox = Sandbox(root)
            judged = {}
            worker_argv = ("/usr/bin/python3", "-I", "-B", "/runner.py")
            for kind in ("feature", "regression"):
                failures = []
                for case in cases[kind]:
                    if monotonic_ns() >= deadline:
                        raise GradingIncomplete("overall grader deadline reached")
                    evaluated = sandbox.run(
                        workspace, worker_argv, profile["case_timeout_seconds"],
                        readonly=True, entry=ROOT / "candidate_entry.py",
                        payload=canonical(case["request"]), watchdog_ns=deadline,
                    )
                    if evaluated.status == "watchdog":
                        raise GradingIncomplete("overall grader deadline reached during a case")
                    if evaluated.status == "timeout":
                        failures.append(case["id"] + ": candidate timeout")
                        continue
                    try:
                        actual = json.loads(evaluated.stdout)
                        if evaluated.returncode or canonical(actual) != canonical(case["expected"]):
                            failures.append(case["id"] + ": wrong result")
                    except (ValueError, TypeError):
                        failures.append(case["id"] + ": invalid candidate response")
                judged[kind] = {"passed": not failures, "failures": failures}
            if monotonic_ns() >= deadline:
                raise GradingIncomplete("overall grader deadline reached")
        report.update(judged, verdict=verdict(judged))
    except GradingIncomplete as exc:
        report.update(verdict="grader_incomplete", error=str(exc))
    except (IsolationError, OSError, ValueError, KeyError, TypeError) as exc:
        report["error"] = str(exc)
    report["grader_wall_ns"] = monotonic_ns() - started
    if ledger is not None and not ledger.exists():
        try:
            publish(ledger, report)
        except OSError as exc:
            report.update(verdict="infrastructure_error", feature=None, regression=None)
            report["error"] = str(exc)
    return report


def summarize(root, phase):
    if phase not in {"first", "final"}:
        raise ValueError("invalid checkpoint phase")
    root = Path(root).resolve(strict=True)
    trial = load_trial(root)
    buckets = {arm: {"assigned": 0, "correct": 0, "missing": 0, "outcomes": {}, "scores": {}}
               for arm in "ABC"}
    for item in trial["assignments"]:
        result = root / "runs" / item["id"] / "result.json"
        bucket = buckets[item["arm"]]
        bucket["assigned"] += 1
        outcome = "not_run"
        score_status = "unmeasured"
        try:
            if result.exists():
                identity = evaluation_identity(trial, item["task"])
                record = run_record(result, item, identity)
                outcome = record["outcome"]
                grades = result.with_name(f"grade-{phase}.json")
                receipt = record["checkpoints"][phase]
                if grades.exists():
                    grade = read_json(grades)
                    expected = {**identity, "run_id": item["id"], "phase": phase,
                                "grader_sha256": identity["evaluation"]["cases_sha256"],
                                "submission_sha256": receipt["sha256"]}
                    if (not isinstance(grade, dict)
                            or any(grade.get(key) != value for key, value in expected.items())
                            or grade["verdict"] not in SCORED | MISSING):
                        raise ValueError("grade does not match the frozen evaluation and checkpoint")
                    score_status = grade["verdict"]
                elif receipt is None and outcome in {"not_delivered", "budget_exhausted", "completed"}:
                    score_status = "budget_exhausted" if outcome == "budget_exhausted" else "not_delivered"
        except (OSError, ValueError, KeyError, TypeError):
            score_status = "unmeasured"
            if outcome == "not_run":
                outcome = "infrastructure_error"
        bucket["outcomes"][outcome] = bucket["outcomes"].get(outcome, 0) + 1
        bucket["scores"][score_status] = bucket["scores"].get(score_status, 0) + 1
        bucket["correct"] += int(score_status == "correct")
        bucket["missing"] += int(score_status in MISSING)
    for bucket in buckets.values():
        bucket["lower_numerator"] = bucket["correct"]
        bucket["upper_numerator"] = bucket["correct"] + bucket["missing"]
        bucket["denominator"] = bucket["assigned"]
    return buckets
