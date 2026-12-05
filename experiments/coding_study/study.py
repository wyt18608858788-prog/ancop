"""Prepare an isolated participant workspace and score a frozen submission."""

import hashlib
import io
import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from time import perf_counter_ns
from uuid import uuid4
from zipfile import ZipFile

from .tasks import COMMON, TASKS


ROOT = Path(__file__).resolve().parent
REPOSITORY = ROOT.parents[1]
ENGINE = "1c64f3ab09cb8483583300eaa6703b638bc291b9"
ANCOP_ONBOARDING = ("ANCOP.md", "ancop_example.py")


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def canonical(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True).encode("utf-8")


def task_text(task):
    return (TASKS[task] + COMMON).encode("utf-8")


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
            if set(request) - {"operation", "args", "snapshot"}:
                raise ValueError("unsupported field in candidate request")
            operation = request["operation"]
            if not isinstance(operation, str) or not operation.isidentifier() or operation.startswith("_"):
                raise ValueError("invalid service operation")
            if not isinstance(request["args"], list):
                raise ValueError("arguments must be an array")
            if "snapshot" in request:
                snapshot = request["snapshot"]
                if (set(snapshot) != {"format", "data"}
                        or snapshot["format"] not in {"csv", "json"}
                        or not isinstance(snapshot["data"], str)):
                    raise ValueError("invalid input snapshot")
            if len(canonical(request)) > 65536:
                raise ValueError("case request is too large")
            if not isinstance(expected, dict) or list(expected) not in (["value"], ["error"]):
                raise ValueError("each case expects either a value or an exception category")
            if "error" in expected and not (
                isinstance(expected["error"], str) and expected["error"].isidentifier()
            ):
                raise ValueError("invalid expected exception category")


def fingerprint(path):
    files = {}
    for item in sorted(path.rglob("*")):
        relative = item.relative_to(path)
        if {".git", "__pycache__", ".venv"}.intersection(relative.parts):
            continue
        attributes = getattr(item.lstat(), "st_file_attributes", 0)
        if item.is_symlink() or attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("workspace contains a symbolic link or reparse point")
        if item.is_file():
            files[relative.as_posix()] = digest(item.read_bytes())
    return digest(canonical(files))


def validate_profile(profile):
    if not isinstance(profile, dict):
        raise ValueError("a JSON profile object is required")
    if not isinstance(profile.get("model"), str) or not profile["model"].strip():
        raise ValueError("profile requires a model identifier")
    for field in ("reasoning", "sampling"):
        if not isinstance(profile.get(field), dict):
            raise ValueError(f"profile requires a {field} configuration")
    budget = profile.get("budget")
    if not isinstance(budget, dict):
        raise ValueError("profile requires a budget object")
    for field in ("wall_seconds", "tokens", "tool_calls"):
        if type(budget.get(field)) is not int or budget[field] < 1:
            raise ValueError(f"budget.{field} must be a positive integer")
    if type(profile.get("grader_timeout_seconds")) is not int or profile["grader_timeout_seconds"] < 1:
        raise ValueError("grader_timeout_seconds must be a positive integer")


def prepare(arm, task, destination, profile):
    """Create one fresh run bundle. Give only workspace/ to the participant."""
    started = perf_counter_ns()
    if arm not in ("A", "B", "C") or task not in TASKS:
        raise ValueError("unknown arm or task")
    validate_profile(profile)
    destination = Path(destination).resolve()
    if destination.is_relative_to(REPOSITORY):
        raise ValueError("the trial directory must be outside the authoring repository")
    destination.mkdir()
    workspace = destination / "workspace"
    shutil.copytree(ROOT / "fixture", workspace, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    # Publish the same license to all participants and the fixed runtime to C.
    license_text = subprocess.check_output(["git", "show", f"{ENGINE}:LICENSE"], cwd=REPOSITORY)
    (workspace / "LICENSE").write_bytes(license_text)
    common_digest = fingerprint(workspace)
    task_bytes = task_text(task)
    (workspace / "TASK.md").write_bytes(task_bytes)
    contract_digest = None
    if arm in ("B", "C"):
        contracts = (ROOT / "CAPABILITIES.ancl").read_bytes()
        (workspace / "CAPABILITIES.ancl").write_bytes(contracts)
        contract_digest = digest(contracts)
    if arm == "C":
        for name in ("ancl_support.py", *ANCOP_ONBOARDING):
            shutil.copyfile(ROOT / name, workspace / name)
        bundle = subprocess.check_output(
            ["git", "archive", "--format=zip", ENGINE, "ancl"], cwd=REPOSITORY,
        )
        with ZipFile(io.BytesIO(bundle)) as archive:
            archive.extractall(workspace)

    manifest = {
        "schema": 1,
        "run_id": uuid4().hex,
        "task": task,
        "arm": arm,
        "fixture_sha256": common_digest,
        "task_sha256": digest(task_bytes),
        "contract_sha256": contract_digest,
        "engine_commit": ENGINE if arm == "C" else None,
        "start_sha256": fingerprint(workspace),
        "profile": profile,
        "profile_sha256": digest(canonical(profile)),
        "setup_wall_ns": perf_counter_ns() - started,
    }
    (destination / "run.json").write_bytes(canonical(manifest) + b"\n")
    return manifest


def _valid_result(result):
    if not isinstance(result, dict):
        return False
    for key in ("feature", "regression"):
        block = result.get(key)
        if not isinstance(block, dict) or type(block.get("passed")) is not bool:
            return False
        if not isinstance(block.get("failures"), list) or not all(
            isinstance(case, str) for case in block["failures"]
        ):
            return False
        if block["passed"] == bool(block["failures"]):
            return False
    return True


def verdict(result):
    if not result["feature"]["passed"]:
        return "functional_error"
    if not result["regression"]["passed"]:
        return "regression_failure"
    return "correct"


def grade(run_root, judge, phase):
    """Grade trusted public rehearsal code. Trials use the isolated sealed scorer."""
    report = {
        "schema": 1,
        "run_id": None,
        "arm": None,
        "task": None,
        "phase": phase,
        "submission_sha256": None,
        "grader_sha256": None,
        "feature": None,
        "regression": None,
        "verdict": "infrastructure_error",
    }
    started = perf_counter_ns()
    try:
        if phase not in ("first", "final"):
            raise ValueError("unknown checkpoint phase")
        run_root = Path(run_root).resolve(strict=True)
        manifest = json.loads((run_root / "run.json").read_text(encoding="utf-8"))
        validate_profile(manifest["profile"])
        if manifest["arm"] not in "ABC" or manifest["task"] not in TASKS:
            raise ValueError("invalid rehearsal manifest")
        workspace = run_root / "workspace"
        if not workspace.is_dir() or workspace.resolve() != workspace:
            raise ValueError("missing or invalid workspace")
        before = fingerprint(workspace)
        report.update(run_id=manifest["run_id"], arm=manifest["arm"], task=manifest["task"],
                      submission_sha256=before, verdict="grader_error")
        judge = Path(judge).resolve(strict=True)
        if judge.is_relative_to(run_root):
            raise ValueError("the grader must be outside the trial bundle")
        report["grader_sha256"] = digest(judge.read_bytes())
        process = subprocess.run(
            [sys.executable, "-I", "-B", str(judge), str(workspace), manifest["task"]],
            cwd=judge.parent, capture_output=True, text=True, encoding="utf-8",
            timeout=manifest["profile"]["grader_timeout_seconds"],
        )
        if process.returncode != 0:
            raise ValueError(f"grader exit status {process.returncode}")
        result = json.loads(process.stdout)
        if not _valid_result(result):
            raise ValueError("grader returned an invalid score")
        if fingerprint(workspace) != before:
            raise ValueError("submission changed while grading")
        report.update(feature=result["feature"], regression=result["regression"],
                      verdict=verdict(result))
    except subprocess.TimeoutExpired:
        report["error"] = "grader timeout"
    except (OSError, ValueError, KeyError, TypeError) as exc:
        report["error"] = str(exc)
    report["grader_wall_ns"] = perf_counter_ns() - started
    return report
