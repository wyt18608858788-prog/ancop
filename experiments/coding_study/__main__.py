"""Operator entry points for the coding study."""

import argparse
import json
from pathlib import Path

from .assessment import score, summarize
from .controller import calibrate, read_json, register
from .study import TASKS, grade, prepare


def score_exit(report):
    if report["verdict"] == "correct":
        return 0
    if report["verdict"] in {"functional_error", "regression_failure"}:
        return 1
    return 2


def main():
    command = argparse.ArgumentParser(description=__doc__)
    subcommands = command.add_subparsers(dest="action", required=True)
    start = subcommands.add_parser("prepare", help="create a clean participant workspace")
    start.add_argument("arm", choices=tuple("ABC"))
    start.add_argument("task", choices=tuple(TASKS))
    start.add_argument("directory", type=Path)
    start.add_argument("--profile", required=True, type=Path)
    rehearsal = subcommands.add_parser("grade", help="grade trusted public rehearsal code")
    rehearsal.add_argument("directory", type=Path)
    rehearsal.add_argument("--judge", type=Path)
    rehearsal.add_argument("--phase", required=True, choices=("first", "final"))
    registry = subcommands.add_parser("register", help="freeze calibration assignments")
    registry.add_argument("directory", type=Path)
    registry.add_argument("--profile", required=True, type=Path)
    registry.add_argument("--criteria-dir", required=True, type=Path)
    registry.add_argument("--task", choices=tuple(TASKS), action="append", required=True)
    registry.add_argument("--repetitions", type=int, default=1)
    run = subcommands.add_parser("calibrate", help="run one scripted calibration assignment")
    run.add_argument("directory", type=Path)
    run.add_argument("assignment")
    run.add_argument("--responses", required=True, type=Path)
    sealed = subcommands.add_parser("score", help="evaluate a seal using private JSON cases")
    sealed.add_argument("directory", type=Path)
    sealed.add_argument("assignment")
    sealed.add_argument("--cases", type=Path)
    sealed.add_argument("--phase", required=True, choices=("first", "final"))
    report = subcommands.add_parser("summarize", help="aggregate all registered assignments")
    report.add_argument("directory", type=Path)
    report.add_argument("--phase", required=True, choices=("first", "final"))
    args = command.parse_args()
    try:
        exit_code = 0
        if args.action == "prepare":
            result = prepare(args.arm, args.task, args.directory, read_json(args.profile))
        elif args.action == "grade":
            result = grade(args.directory, args.judge, args.phase)
            exit_code = score_exit(result)
        elif args.action == "register":
            result = register(args.directory, read_json(args.profile), args.task, args.repetitions,
                              criteria_dir=args.criteria_dir)
        elif args.action == "calibrate":
            result = calibrate(args.directory, args.assignment, read_json(args.responses))
            exit_code = 2 if result["outcome"] == "infrastructure_error" else 0
        elif args.action == "score":
            result = score(args.directory, args.assignment, args.phase, args.cases)
            exit_code = score_exit(result)
        else:
            result = summarize(args.directory, args.phase)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        result = {"verdict": "infrastructure_error", "error": str(exc)}
        exit_code = 2
    print(json.dumps(result, indent=2))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
