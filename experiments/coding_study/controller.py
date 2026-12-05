"""Pre-register and run a controlled, credential-free calibration."""

import json
import os
import subprocess
from pathlib import Path
from time import monotonic_ns, sleep
from uuid import uuid4

from .checkpoints import files_in, publish, seal
from .sandbox import IsolationError, Sandbox
from .study import (ANCOP_ONBOARDING, ENGINE, REPOSITORY, ROOT, TASKS, canonical, digest, fingerprint,
                    prepare, task_text, validate_cases, validate_profile)


EVALUATION_PROTOCOL = "depot-sealed-v2"


def read_json(path):
    return json.loads(path.read_bytes())


def validate_trial_profile(profile):
    validate_profile(profile)
    if type(profile.get("case_timeout_seconds")) is not int or profile["case_timeout_seconds"] < 1:
        raise ValueError("case_timeout_seconds must be a positive integer")
    settings = profile.get("control")
    if not isinstance(settings, dict):
        raise ValueError("missing control policy")
    for name in ("max_output_tokens", "tool_wall_seconds", "max_model_calls", "max_retries"):
        minimum = 0 if name == "max_retries" else 1
        if type(settings.get(name)) is not int or settings[name] < minimum:
            raise ValueError(f"invalid control.{name}")
    tools = settings.get("tools")
    if not isinstance(tools, list) or not tools or not set(tools) <= {"shell", "test"}:
        raise ValueError("control.tools may contain shell and test")


def authored_inputs():
    return {
        "fixture_sha256": fingerprint(ROOT / "fixture"),
        "tasks_sha256": digest((ROOT / "tasks.py").read_bytes()),
        "contracts_sha256": digest((ROOT / "CAPABILITIES.ancl").read_bytes()),
        "adapter_sha256": digest((ROOT / "ancl_support.py").read_bytes()),
        "ancop_onboarding_sha256": {
            name: digest((ROOT / name).read_bytes()) for name in ANCOP_ONBOARDING
        },
        "engine_commit": ENGINE,
    }


def register(root, profile, tasks, repetitions, *, criteria_dir):
    validate_trial_profile(profile)
    if not tasks or len(set(tasks)) != len(tasks) or set(tasks) - TASKS.keys():
        raise ValueError("select distinct calibration tasks")
    if type(repetitions) is not int or repetitions < 1:
        raise ValueError("repetitions must be positive")
    root = Path(root).resolve()
    if root.is_relative_to(REPOSITORY):
        raise ValueError("the operator store must be outside the authoring checkout")
    evaluations = {}
    for task in tasks:
        path = (Path(criteria_dir) / f"{task}.json").resolve(strict=True)
        if path.is_relative_to(REPOSITORY):
            raise ValueError("keep evaluation criteria outside the authoring checkout")
        raw = path.read_bytes()
        validate_cases(json.loads(raw))
        evaluations[task] = {
            "task_sha256": digest(task_text(task)),
            "cases_sha256": digest(raw),
            "protocol": EVALUATION_PROTOCOL,
        }
    root.mkdir(mode=0o700)
    (root / "runs").mkdir(mode=0o700)
    manifest = {
        "schema": 2, "mode": "calibration", "trial_id": uuid4().hex, "profile": profile,
        "profile_sha256": digest(canonical(profile)),
        "authored_inputs": authored_inputs(),
        "evaluations": evaluations,
        "assignments": [
            {"id": f"{task}-{arm}-{replica}", "arm": arm, "task": task, "repeat": replica}
            for task in tasks for replica in range(1, repetitions + 1) for arm in "ABC"
        ],
    }
    publish(root / "trial.json", manifest)
    return manifest


def load_trial(root):
    trial = read_json(root / "trial.json")
    if not isinstance(trial, dict) or trial.get("schema") != 2:
        raise ValueError("register a trial with frozen evaluation criteria")
    validate_trial_profile(trial["profile"])
    if trial["mode"] != "calibration" or digest(canonical(trial["profile"])) != trial["profile_sha256"]:
        raise ValueError("trial profile identity mismatch")
    return trial


def locate(trial, assignment):
    for item in trial["assignments"]:
        if item["id"] == assignment:
            return item
    raise ValueError("assignment was not registered")


def evaluation_identity(trial, task):
    evaluation = trial["evaluations"][task]
    if evaluation["protocol"] != EVALUATION_PROTOCOL:
        raise ValueError("unsupported frozen evaluation protocol")
    return {"trial_id": trial["trial_id"], "profile_sha256": trial["profile_sha256"],
            "evaluation": evaluation}


class ReplayedModel:
    """Only the operator can supply this synthetic usage source."""

    def __init__(self, responses):
        self.responses = iter(responses)

    def request(self, call):
        try:
            response = next(self.responses)
        except StopIteration:
            raise ValueError("calibration stream ended before a terminal response") from None
        delay = response.get("delay_ms", 0) / 1000
        if delay >= call["wall_seconds"]:
            sleep(call["wall_seconds"])
            raise TimeoutError("calibration request hit its deadline")
        if delay > 0:
            sleep(delay)
        return response


def usage_count(usage):
    if not isinstance(usage, dict) or any(
        type(usage.get(key)) is not int or usage[key] < 0
        for key in ("input_tokens", "output_tokens")
    ):
        raise ValueError("provider usage is unavailable or invalid")
    return usage["input_tokens"] + usage["output_tokens"]


def calibrate(root, assignment, responses, *, clock=monotonic_ns):
    root = Path(root).resolve(strict=True)
    trial = load_trial(root)
    item = locate(trial, assignment)
    identity = evaluation_identity(trial, item["task"])
    profile = trial["profile"]
    controls, budget = profile["control"], profile["budget"]
    if (trial["authored_inputs"] != authored_inputs()
            or identity["evaluation"]["task_sha256"] != digest(task_text(item["task"]))):
        raise ValueError("authored fixture, task or treatment changed after registration")
    directory = root / "runs" / assignment
    if directory.exists():
        raise FileExistsError("assignments start only once")
    model = ReplayedModel(responses)
    started = clock()
    def elapsed():
        return clock() - started

    def remaining():
        return max(0, budget["wall_seconds"] - elapsed() / 1e9)

    usage, unknown_usage, tool_calls, model_calls, retries = 0, 0, 0, 0, 0
    checkpoints = {"first": None, "final": None}
    outcome = "infrastructure_error"
    detail = None

    try:
        manifest = prepare(item["arm"], item["task"], directory, profile)
        if manifest["task_sha256"] != identity["evaluation"]["task_sha256"]:
            raise ValueError("prepared task does not match the frozen variant")
    except FileExistsError:
        raise
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        directory.mkdir(mode=0o700, exist_ok=True)
        report = {**item, **identity, "outcome": outcome, "detail": str(exc), "checkpoints": checkpoints,
                  "wall_ns": elapsed(), "model_calls": 0, "tool_calls": 0, "retries": 0,
                  "metered_tokens": 0, "unmetered_calls": 0}
        publish(directory / "result.json", report)
        return report

    setup_ns = elapsed()
    started = clock()
    session = f"{trial['trial_id']}:{assignment}"
    workspace = directory / "workspace"
    locked = {"A": (), "B": ("CAPABILITIES.ancl",),
              "C": ("CAPABILITIES.ancl", "ancl", "ancl_support.py", *ANCOP_ONBOARDING)}[item["arm"]]
    with (directory / "events.jsonl").open("x", encoding="utf-8") as events:
        def event(kind, **fields):
            events.write(json.dumps({"event": kind, "wall_ns": elapsed(), **fields}) + "\n")
            events.flush()
            # Retain started and completed operations even if the controller is interrupted.
            os.fsync(events.fileno())

        def checkpoint(phase, declared, observed_ns):
            checkpoints[phase] = seal(directory, phase, assignment, workspace, observed_ns,
                                      declared=declared)
            event("checkpoint", phase=phase, **checkpoints[phase])

        try:
            sandbox = Sandbox(directory)
            previous = None
            retry = False
            while True:
                if not remaining() or usage >= budget["tokens"] or tool_calls >= budget["tool_calls"] or model_calls >= controls["max_model_calls"]:
                    outcome = "budget_exhausted"
                    break
                model_calls += 1
                if retry:
                    retries += 1
                    event("retry", call=model_calls)
                request = {
                    "session": session, "model": profile["model"],
                    "reasoning": profile["reasoning"], "sampling": profile["sampling"],
                    "tools": controls["tools"], "wall_seconds": remaining(), "previous": previous,
                    "max_output_tokens": min(controls["max_output_tokens"], budget["tokens"] - usage),
                }
                event("model_started", call=model_calls, **request)
                try:
                    response = model.request(request)
                    received_ns = elapsed()
                    call_usage = usage_count(response.get("usage"))
                except KeyboardInterrupt:
                    unknown_usage += 1
                    event("model_failed", call=model_calls, usage=None, reason="interrupted")
                    raise
                except (AttributeError, TypeError, ValueError, TimeoutError) as exc:
                    unknown_usage += 1
                    event("model_failed", call=model_calls, usage=None, reason=str(exc))
                    if isinstance(exc, TimeoutError):
                        outcome = "budget_exhausted"
                        break
                    raise ValueError("calibration request failed without usage") from exc
                usage += call_usage
                failed = response.get("failure")
                event("model_failed" if failed else "model_completed", call=model_calls,
                      usage=response["usage"], reason=failed)
                if received_ns > budget["wall_seconds"] * 1_000_000_000 or usage > budget["tokens"]:
                    outcome = "budget_exhausted"
                    break
                if response["usage"]["output_tokens"] > request["max_output_tokens"]:
                    raise ValueError("response exceeded the requested output ceiling")
                if usage == budget["tokens"] and (
                    failed or response["action"]["type"] not in {"submit", "finish"}
                ):
                    outcome = "budget_exhausted"
                    break
                if failed:
                    if not response.get("retryable") or retries >= controls["max_retries"]:
                        raise ValueError("calibration request failed")
                    retry = True
                    continue
                retry = False
                action = response["action"]
                kind = action["type"]
                if kind in {"submit", "finish"}:
                    if checkpoints["first"] is None:
                        checkpoint("first", True, received_ns)
                    else:
                        event("first_already_sealed")
                    if kind == "finish":
                        checkpoint("final", True, received_ns)
                        outcome = "completed"
                        break
                elif kind == "stop":
                    outcome = "not_delivered"
                    break
                elif kind == "tool":
                    if not remaining():
                        outcome = "budget_exhausted"
                        break
                    tool = action["tool"]
                    argv = action["argv"]
                    if tool not in controls["tools"] or not isinstance(argv, list) or not argv or any(
                        not isinstance(arg, str) or "\x00" in arg for arg in argv
                    ):
                        raise ValueError("tool or command violates the frozen tool policy")
                    files_in(workspace)
                    tool_calls += 1
                    event("tool_started", index=tool_calls, tool=tool, argv=argv)
                    try:
                        result = sandbox.run(workspace, argv, min(remaining(), controls["tool_wall_seconds"]),
                                             locked=locked)
                    except (IsolationError, OSError, ValueError, KeyboardInterrupt) as exc:
                        event("tool_failed", index=tool_calls, reason=type(exc).__name__)
                        raise
                    previous = {"tool": tool, "status": result.status, "returncode": result.returncode,
                                "stdout": result.stdout[:4096].decode(errors="replace"),
                                "stderr": result.stderr[:4096].decode(errors="replace")}
                    event("tool_completed", index=tool_calls, elapsed_ns=result.wall_ns, **previous)
                else:
                    raise ValueError("unknown calibration action")

            if outcome == "budget_exhausted":
                files_in(workspace)
                if fingerprint(workspace) != manifest["start_sha256"] or checkpoints["first"]:
                    checkpoint("final", False, elapsed())
        except (IsolationError, OSError, ValueError, KeyError, TypeError, KeyboardInterrupt) as exc:
            outcome = "infrastructure_error"
            detail = type(exc).__name__ if isinstance(exc, KeyboardInterrupt) else str(exc)
            event("run_interrupted", detail=detail)
        report = {**item, **identity, "outcome": outcome, "detail": detail, "checkpoints": checkpoints,
                  "session": session, "setup_wall_ns": setup_ns, "wall_ns": elapsed(),
                  "metered_tokens": usage, "unmetered_calls": unknown_usage,
                  "model_calls": model_calls, "tool_calls": tool_calls, "retries": retries}
        publish(directory / "result.json", report)
        event("run_finished", outcome=outcome)
    return report
