"""Command-line front end for ANCL source and Plan IR inspection."""

import argparse
import json
import sys
from dataclasses import asdict, is_dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .core import CompileError, PlanningError, RuntimeErrorANCL, Value, run, solve_goal
from .demo import DEMO_GRANTS, demo
from .syntax import SyntaxErrorANCL, parse


def encode(value):
    if is_dataclass(value):
        return asdict(value)
    if isinstance(value, frozenset):
        return sorted(value)
    if isinstance(value, Decimal):
        # A Decimal string round-trips the sign, coefficient and exponent.
        return Decimal.__str__(value)
    raise TypeError(f"cannot serialize {type(value).__name__}")


def load_facts(path):
    if path is None:
        return {}
    source = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(source, dict):
        raise ValueError("facts must be a JSON object keyed by given name")
    result = {}
    for name, item in source.items():
        if not isinstance(item, dict) or not isinstance(item.get("attrs"), list):
            raise ValueError(f"fact {name}: expected an object with an attrs array")
        if not isinstance(item.get("type"), str):
            raise ValueError(f"fact {name}: expected a type name")
        kind = set(item) - {"type", "attrs"}
        if kind not in ({"text"}, {"decimal"}):
            raise ValueError(f"fact {name}: specify exactly one of decimal or text")
        field = next(iter(kind))
        payload = item[field]
        if not isinstance(payload, str):
            raise ValueError(f"fact {name}: {field} must be a JSON string")
        result[name] = Value(item["type"], tuple(item["attrs"]),
                             Decimal(payload) if field == "decimal" else payload)
    return result


def replacements(items):
    result = {}
    for item in items:
        step, delimiter, impl = item.partition("=")
        if not delimiter or not step or not impl or step in result:
            raise ValueError("--replace expects unique STEP=IMPLEMENTATION assignments")
        result[step] = impl
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(prog="ancl")
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("check", "compile", "run"):
        sub = commands.add_parser(command)
        sub.add_argument("source", type=Path)
        sub.add_argument("--goal")
        sub.add_argument("--deny", action="append", choices=sorted(DEMO_GRANTS), default=[],
                         help="remove a grant from the built-in synthetic host policy")
        if command == "run":
            sub.add_argument("--facts", type=Path)
            sub.add_argument("--replace", action="append", default=[])
            sub.add_argument("--fault", choices=("metadata", "reference", "negative"))
    args = parser.parse_args(argv)
    try:
        program = parse(args.source.read_text(encoding="utf-8-sig"))
        host = demo(fault=getattr(args, "fault", None))
        grants = DEMO_GRANTS - set(args.deny)
        planning = solve_goal(program, host, grants, args.goal)
        if planning.plan is None:
            raise PlanningError(planning)
        plan = planning.plan
        if args.command == "check":
            result = {"status": "CHECKED", "planning_status": planning.status, "goal": plan.goal.name,
                      "steps": len(plan.steps), "runtime_checks": len(plan.checks), "visits": planning.visits,
                      "memo_hits": planning.memo_hits, "support_requests": planning.support_requests,
                      "support_preparations": planning.support_preparations,
                      "support_probes": planning.support_probes, "joint_requests": planning.joint_requests,
                      "joint_probes": planning.joint_probes, "joint_fallbacks": planning.joint_fallbacks}
        elif args.command == "compile":
            result = plan
        else:
            result = run(plan, host, grants, facts=load_facts(args.facts), replacements=replacements(args.replace))
    except PlanningError as error:
        print(f"{args.source}: planning: {error}", file=sys.stderr)
        return 4 if error.result.status == "UNKNOWN" else 2
    except (OSError, ValueError, InvalidOperation) as error:
        if isinstance(error, SyntaxErrorANCL):
            stage = "syntax"
        elif isinstance(error, CompileError):
            stage = "compile"
        elif isinstance(error, RuntimeErrorANCL):
            stage = "runtime"
        else:
            stage = "input"
        print(f"{args.source}: {stage}: {error}", file=sys.stderr)
        return {"syntax": 2, "compile": 2, "runtime": 3, "input": 2}[stage]
    print(json.dumps(result, default=encode, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
