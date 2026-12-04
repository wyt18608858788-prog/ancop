"""Execute a compiler-issued plan with trusted, explicitly registered adapters."""

import re
from dataclasses import dataclass
from decimal import Decimal

from .core import RuntimeErrorANCL, Value, check_access


@dataclass(frozen=True)
class Execution:
    result: Value
    verification: str
    trace: tuple[dict, ...]


@dataclass(frozen=True)
class Record:
    value: Value
    sources: frozenset[str] = frozenset()
    direct_source: str | None = None
    checks: tuple[str, ...] = ()


def match_value(value, expected, types, unknowns, where):
    if not isinstance(value, Value) or value.type_name != expected.name:
        raise RuntimeErrorANCL(f"{where}: expected value of type {expected}")
    decl = types[expected.name]
    if not isinstance(value.attrs, tuple) or len(value.attrs) != len(expected.attrs):
        raise RuntimeErrorANCL(f"{where}: invalid attribute arity")
    for dimension, actual, wanted in zip(decl.dimensions, value.attrs, expected.attrs):
        if not isinstance(actual, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", actual):
            raise RuntimeErrorANCL(f"{where}: invalid runtime attribute {dimension}={actual!r}")
        if wanted == "?":
            continue
        if wanted.startswith("?"):
            wanted = unknowns.setdefault(wanted, actual)
        if actual != wanted:
            raise RuntimeErrorANCL(f"{where}: attribute {dimension} expected {wanted}, got {actual}")
    payload = value.payload
    if decl.payload == "decimal" and not (isinstance(payload, Decimal) and payload.is_finite()):
        raise RuntimeErrorANCL(f"{where}: expected finite Decimal payload")
    if decl.payload == "text" and not isinstance(payload, str):
        raise RuntimeErrorANCL(f"{where}: expected text payload")


def execute(plan, host, grants, *, facts=None, replacements=None):
    facts = {} if facts is None else facts
    replacements = {} if replacements is None else replacements
    records, unknowns, trace = {}, {}, []
    types = {t.name: t for t in plan.types}
    given = {p.name: p.type for p in plan.goal.givens}
    used_facts = {edge.source for step in plan.steps for edge in step.inputs}
    used_facts.add(plan.result)
    for source in sorted(used_facts):
        if source.startswith("given:"):
            name = source.removeprefix("given:")
            if name not in facts:
                raise RuntimeErrorANCL(f"missing given value: {name}")
            value = facts[name]
            match_value(value, given[name], types, unknowns, source)
            records[source] = Record(value)
    if set(replacements) - {step.id for step in plan.steps}:
        raise RuntimeErrorANCL("replacement references an unknown plan step")

    # Validate all grants and adapter identities before making any calls.
    selected = {}
    for step in plan.steps:
        cap = step.contract
        check_access(cap, plan.goal, grants, RuntimeErrorANCL)
        name = replacements.get(step.id, step.implementation)
        if name not in (step.implementation, *step.alternatives):
            raise RuntimeErrorANCL(f"{step.id}: {name} is not a registered equivalent implementation")
        impl = host.implementations.get(name)
        if (impl is None or impl.id != name or impl.contract != cap
                or (cap.effect == "read") != bool(impl.source)):
            raise RuntimeErrorANCL(f"{step.id}: unavailable or non-equivalent implementation {name}")
        selected[step.id] = impl

    for step in plan.steps:
        cap, impl = step.contract, selected[step.id]
        inputs = {e.port: records[e.source] for e in step.inputs}
        for edge in step.inputs:
            match_value(inputs[edge.port].value, edge.expected, types, unknowns,
                        f"{cap.name} input {edge.port}")
        parameters = {name: unknowns.get(term, term) for name, term in step.parameters
                      if not term.startswith("?") or term in unknowns}
        for condition in cap.requires:
            args = condition.args
            if condition.operation == "==":
                left, right = (parameters.get(a[1:]) if a.startswith("$") else a for a in args)
                passed = left is not None and left == right
            else:
                passed = inputs[args[0]].value.payload >= 0
            if not passed:
                raise RuntimeErrorANCL(f"{cap.name}: require {condition} failed")
        try:
            value = impl.call({p: rec.value for p, rec in inputs.items()}, parameters)
        except Exception as error:
            raise RuntimeErrorANCL(f"{cap.name}: implementation {impl.id} failed: {error}") from error
        match_value(value, step.output, types, unknowns, f"{cap.name} output")
        checks = [check for rec in inputs.values() for check in rec.checks]
        sources = frozenset(s for rec in inputs.values() for s in rec.sources)
        for condition in cap.verifies:
            reference = inputs[condition.args[1]]
            if value.attrs != reference.value.attrs or value.payload != reference.value.payload:
                raise RuntimeErrorANCL(f"{cap.name}: verification {condition} failed")
            if condition.operation == "equal":
                other_sources = {s for key, rec in inputs.items()
                                 if key != condition.args[1] for s in rec.sources}
                independent = (
                    bool(other_sources) and reference.direct_source is not None
                    and reference.sources.isdisjoint(other_sources)
                    and impl.source not in reference.sources
                )
                checks.append("VERIFIED" if independent else "UNVERIFIED")
        if impl.source:
            sources |= {impl.source}
        records[step.id] = Record(value, sources, impl.source, tuple(checks))
        trace.append({"step": step.id, "contract": f"{cap.name}@{cap.version}",
                      "implementation": impl.id, "sources": sorted(sources),
                      "verification_checks": checks})

    result = records[plan.result]
    match_value(result.value, plan.goal.output, types, unknowns, "goal output")
    verified = bool(result.checks) and all(status == "VERIFIED" for status in result.checks)
    return Execution(result.value, "VERIFIED" if verified else "UNVERIFIED", tuple(trace))
