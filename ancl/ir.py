"""Versioned canonical data exchanged between lowering, planning and execution."""
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import re

from .syntax import Capability, Condition, Port, Program, TypeDecl, TypeRef

GOAL_SCHEMA = "ancl.goal.v0.2"
PLAN_SCHEMA = "ancl.plan.v0.2"


@dataclass(frozen=True)
class GoalIR:
    name: str
    output: TypeRef
    allow: frozenset[str]
    givens: tuple[Port, ...]
    schema: str = GOAL_SCHEMA


@dataclass(frozen=True)
class Edge:
    port: str
    source: str
    expected: TypeRef


@dataclass(frozen=True)
class Check:
    kind: str
    subject: str
    sources: tuple[str, ...]
    expected: TypeRef | None = None
    condition: Condition | None = None


@dataclass(frozen=True)
class StaticCheck:
    subject: str
    rule: str


@dataclass(frozen=True)
class Step:
    id: str
    contract: Capability
    contract_digest: str
    implementation: str
    alternatives: tuple[str, ...]
    inputs: tuple[Edge, ...]
    output: TypeRef
    parameters: tuple[tuple[str, str], ...]

    @property
    def pending(self):
        return step_checks(self)


@dataclass(frozen=True)
class PlanIR:
    goal: GoalIR
    types: tuple[TypeDecl, ...]
    steps: tuple[Step, ...]
    result: str
    source: Program
    grants: frozenset[str]
    facts: tuple[Port, ...]
    established: tuple[StaticCheck, ...]
    checks: tuple[Check, ...]
    schema: str = PLAN_SCHEMA


def contract_digest(contract):
    content = json.dumps(asdict(contract), sort_keys=True, separators=(",", ":"))
    return sha256(content.encode("utf-8")).hexdigest()


def specialize(ref, parameters):
    return TypeRef(ref.name, tuple(parameters[a[1:]] if a.startswith("$") else a for a in ref.attrs))


def required_parameters(contract):
    if contract.effect == "read":
        return frozenset(contract.parameters)
    return frozenset(a[1:] for check in contract.requires if check.operation == "=="
                     for a in check.args if a.startswith("$"))


def full_binding(inputs, output, parameters):
    return all(not a.startswith("?")
               for a in (*output.attrs, *(a for e in inputs for a in e.expected.attrs),
                         *(value for _, value in parameters)))


def slot(value):
    return bool(re.fullmatch(r"\?[0-9]+", value))


def atom(value):
    return bool(re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", value))


def step_checks(step):
    bindings = {e.port: e.source for e in step.inputs}
    checks = [Check("input", f"{step.id}/{e.port}", (e.source,), e.expected) for e in step.inputs]
    for condition in step.contract.requires:
        if condition.operation == "==":
            if not any(a.startswith("$") and slot(dict(step.parameters)[a[1:]]) for a in condition.args):
                continue
            sources = tuple(e.source for e in step.inputs)
        else:
            sources = (bindings[condition.args[0]],)
        checks.append(Check("require", step.id, sources, condition=condition))
    checks.append(Check("output", step.id, (step.id,), step.output))
    for condition in step.contract.verifies:
        checks.append(Check("assertion", step.id, (step.id, bindings[condition.args[1]]), step.output, condition))
    return tuple(checks)


def obligations(goal, facts, steps, result):
    checks = [Check("given", f"given:{p.name}", (f"given:{p.name}",), p.type) for p in facts]
    checks.extend(check for step in steps for check in step_checks(step))
    checks.append(Check("goal", goal.name, (result,), goal.output))
    return tuple(checks)


def established_checks(goal, steps):
    rules = ("contract-content", "registry-binding", "input-unification",
             "parameter-constraints", "effect-and-authority")
    return (StaticCheck(goal.name, "well-formed-goal"),
            *(StaticCheck(step.id, rule) for step in steps for rule in rules))
