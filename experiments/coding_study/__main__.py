"""Operator entry points for the coding study."""

import argparse
import json
from pathlib import Path

from .study import TASKS, grade, prepare


def main():
    command = argparse.ArgumentParser(description=__doc__)
    subcommands = command.add_subparsers(dest="action", required=True)
    start = subcommands.add_parser("prepare", help="create a clean participant workspace")
    start.add_argument("arm", choices=tuple("ABC"))
    start.add_argument("task", choices=tuple(TASKS))
    start.add_argument("directory", type=Path)
    start.add_argument("--profile", required=True, type=Path)
    score = subcommands.add_parser("grade", help="score a frozen workspace with an external judge")
    score.add_argument("directory", type=Path)
    score.add_argument("--judge", required=True, type=Path)
    score.add_argument("--phase", required=True, choices=("first", "final"))
    args = command.parse_args()
    if args.action == "prepare":
        result = prepare(args.arm, args.task, args.directory,
                         json.loads(args.profile.read_text(encoding="utf-8")))
        exit_code = 0
    else:
        result = grade(args.directory, args.judge, args.phase)
        exit_code = {"correct": 0, "incorrect": 1, "grader_error": 2}[result["verdict"]]
    print(json.dumps(result, indent=2))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
