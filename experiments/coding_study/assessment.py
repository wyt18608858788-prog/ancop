"""Evaluate sealed artifacts with evaluator-side expectations and a worker RPC."""

import json
from pathlib import Path
import tempfile
from time import monotonic, monotonic_ns

from .checkpoints import publish, restore
from .controller import load_trial, locate, read_json
from .sandbox import IsolationError, Sandbox
from .study import ROOT, canonical, digest, verdict


def validate_cases(data):
    if not isinstance(data, dict):
        raise ValueError("expected a cases object")
    ids = set()
    for kind in ("feature", "regression"):
        if not isinstance(data.get(kind), list) or not data[kind]:
            raise ValueError(f"expected nonempty {kind} cases")
        for case in data[kind]:
            name, request, expected = case["id"], case["request"], case["expected"]
            if not isinstance(name, str) or not name or name in ids:
                raise ValueError("case IDs must be distinct nonempty strings")
            ids.add(name)
            operation = request["operation"]
            if not isinstance(operation, str) or not operation.isidentifier() or operation.startswith("_"):
                raise ValueError("invalid service operation")
            if not isinstance(request["args"], list):
                raise ValueError("arguments must be an array")
            if "snapshot" in request:
                snapshot = request["snapshot"]
                if snapshot["format"] not in {"csv", "json"} or not isinstance(snapshot["data"], str):
                    raise ValueError("invalid input snapshot")
            if len(canonical(request)) > 65536:
                raise ValueError("case request is too large")
            if not isinstance(expected, dict) or list(expected) not in (["value"], ["error"]):
                raise ValueError("each case expects either a value or an exception category")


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
        locate(trial, assignment)
        directory = root / "runs" / assignment
        result = read_json(directory / "result.json")
        receipt = result["checkpoints"][phase]
        if receipt is None:
            report["verdict"] = {
                "budget_exhausted": "budget_exhausted", "not_delivered": "not_delivered",
                "completed": "not_delivered", "infrastructure_error": "infrastructure_error",
            }[result["outcome"]]
            report["grader_wall_ns"] = monotonic_ns() - started
            return report
        report["submission_sha256"] = receipt["sha256"]
        ledger = directory / f"grade-{phase}.json"
        if ledger.exists():
            raise FileExistsError("this checkpoint was already scored")
        with tempfile.TemporaryDirectory(dir=root) as scratch:
            workspace = Path(scratch).resolve(strict=True)
            if workspace.parent != root or not workspace.is_dir():
                raise ValueError("unexpected candidate scratch directory")
            restore(directory, phase, assignment, receipt, workspace)
            sandbox = Sandbox(root)
            report["verdict"] = "grader_error"
            path = Path(cases_path).resolve(strict=True)
            if path.is_relative_to(root / "runs") or path.is_relative_to(workspace):
                raise ValueError("evaluator cases must be stored outside participant runs")
            raw = path.read_bytes()
            cases = json.loads(raw)
            validate_cases(cases)
            report["grader_sha256"] = digest(raw)
            deadline = monotonic() + trial["profile"]["grader_timeout_seconds"]
            judged = {}
            worker_argv = ("/usr/bin/python3", "-I", "-B", "/runner.py")
            for kind in ("feature", "regression"):
                failures = []
                for case in cases[kind]:
                    remaining = deadline - monotonic()
                    if remaining <= 0:
                        raise TimeoutError("grader budget exhausted")
                    evaluated = sandbox.run(
                        workspace, worker_argv, min(remaining, trial["profile"]["control"]["tool_wall_seconds"]),
                        readonly=True, entry=ROOT / "candidate_entry.py",
                        payload=canonical(case["request"]),
                    )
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
            report.update(judged, verdict=verdict(judged))
    except IsolationError as exc:
        report.update(verdict="infrastructure_error", error=str(exc), feature=None, regression=None)
    except (OSError, ValueError, KeyError, TypeError) as exc:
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
                record = read_json(result)
                outcome = record["outcome"]
                grades = result.with_name(f"grade-{phase}.json")
                receipt = record["checkpoints"][phase]
                if grades.exists():
                    grade = read_json(grades)
                    if grade["submission_sha256"] != receipt["sha256"]:
                        raise ValueError("detached grade")
                    score_status = grade["verdict"]
                elif receipt is None and outcome in {"not_delivered", "budget_exhausted", "completed"}:
                    score_status = "budget_exhausted" if outcome == "budget_exhausted" else "not_delivered"
        except (OSError, ValueError, KeyError, TypeError):
            score_status = "unmeasured"
            outcome = "infrastructure_error"
        bucket["outcomes"][outcome] = bucket["outcomes"].get(outcome, 0) + 1
        bucket["scores"][score_status] = bucket["scores"].get(score_status, 0) + 1
        bucket["correct"] += int(score_status == "correct")
        bucket["missing"] += int(score_status in {"unmeasured", "grader_error", "infrastructure_error"})
    for bucket in buckets.values():
        bucket["lower_numerator"] = bucket["correct"]
        bucket["upper_numerator"] = bucket["correct"] + bucket["missing"]
        bucket["denominator"] = bucket["assigned"]
    return buckets
