"""Preflight and execute canonical plans with assertion-scoped evidence."""
from dataclasses import dataclass
from decimal import Decimal

from .checker import check_plan
from .evidence import Evidence, EvidenceTarget, FieldProjection, Lineage, assess_independence
from .ir import atom, slot
from .semantics import RuntimeErrorANCL, Value


@dataclass(frozen=True)
class Execution:
    result: Value
    verification: str
    trace: tuple[dict, ...]
    evidence: tuple[Evidence, ...]
    value_provenance: Lineage
    whole_verification: str
    verification_scope: str


@dataclass(frozen=True)
class Record:
    value: Value
    value_provenance: Lineage
    observation: bool = False
    assertions: tuple[Evidence, ...] = ()


def match_value(value, expected, types, unknowns, where):
    if not isinstance(value, Value) or value.type_name != expected.name:
        raise RuntimeErrorANCL(f"{where}: expected value of type {expected}")
    decl = types[expected.name]
    if not isinstance(value.attrs, tuple) or len(value.attrs) != len(expected.attrs):
        raise RuntimeErrorANCL(f"{where}: invalid attribute arity")
    for dimension, actual, wanted in zip(decl.dimensions, value.attrs, expected.attrs):
        if not isinstance(actual, str) or not atom(actual):
            raise RuntimeErrorANCL(f"{where}: invalid runtime attribute {dimension}={actual!r}")
        if slot(wanted):
            wanted = unknowns.setdefault(wanted, actual)
        if actual != wanted:
            raise RuntimeErrorANCL(f"{where}: attribute {dimension} expected {wanted}, got {actual}")
    payload = value.payload
    if decl.payload == "decimal" and not (isinstance(payload, Decimal) and payload.is_finite()):
        raise RuntimeErrorANCL(f"{where}: expected finite Decimal payload")
    if decl.payload == "text" and not isinstance(payload, str):
        raise RuntimeErrorANCL(f"{where}: expected text payload")


def checked_value(subject, source, value):
    return (
        Evidence("value", subject, "nominal type and payload", (source,), "PASSED"),
        Evidence("scope", subject, "attribute tuple and unified bindings", (source,), "PASSED",
                 scope=value.attrs),
    )


def preconditions(step, inputs, parameters):
    checks = []
    for condition in step.contract.requires:
        args = condition.args
        if condition.operation == "==":
            left, right = (parameters.get(a[1:]) if a.startswith("$") else a for a in args)
            passed = left is not None and left == right
            dependencies = tuple(e.source for e in step.inputs)
        else:
            passed = inputs[args[0]].value.payload >= 0
            dependencies = tuple(e.source for e in step.inputs if e.port == args[0])
        if not passed:
            raise RuntimeErrorANCL(f"{step.contract.name}: require {condition} failed")
        checks.append(Evidence("precondition", step.id, str(condition), dependencies, "PASSED"))
    return checks


def applicable_assertions(record, source):
    return tuple(item for item in record.assertions if item.applies_to is not None
                 and item.applies_to.record == source and item.applies_to.value == record.value)


def project_assertions(step, impl, inputs, value, projection, bindings):
    if projection is None or step.contract.effect != "pure" or not isinstance(value.payload, str):
        return (), ()
    if not isinstance(projection, FieldProjection):
        port, validator = projection
        projection = FieldProjection(port, None, validator)
    port = projection.port
    if port not in inputs:
        return (), ()
    source = inputs[port]
    target = EvidenceTarget(step.id, value, "field", projection.field)
    try:
        confirmed = source.value.attrs == value.attrs and projection.validate(source.value, value) is True
    except (TypeError, ValueError, ArithmeticError):
        confirmed = False
    check = Evidence("projection", step.id, f"host projection {impl.id}/{port}", (bindings[port],),
                     "PASSED" if confirmed else "UNVERIFIED", scope=value.attrs,
                     limitations=("checked field only",), asserted_value=source.value,
                     applies_to=target if confirmed else None)
    if not confirmed:
        return (), (check,)
    inherited = tuple(item.transfer(target) for item in applicable_assertions(source, bindings[port])
                      if item.applies_to.boundary == "whole")
    return inherited, (check,)


def evaluate_assertions(step, impl, inputs, value, lineage, projection):
    bindings = {edge.port: edge.source for edge in step.inputs}
    copies = set()
    checks, assertions = [], []
    for condition in step.contract.verifies:
        port = condition.args[1]
        reference = inputs[port]
        if value.attrs != reference.value.attrs or value.payload != reference.value.payload:
            raise RuntimeErrorANCL(f"{step.contract.name}: verification {condition} failed")
        if condition.operation == "unchanged":
            copies.add(port)
            checks.append(Evidence("computation", step.id, str(condition), (step.id, bindings[port]), "PASSED",
                                   scope=value.attrs, limitations=("value preservation only",)))

    anchor = next(iter(copies)) if step.contract.effect == "pure" and len(copies) == 1 else None
    # An exact-copy check can supply a local comparison subject. The output
    # still retains the full dependency provenance for downstream checks.
    support = inputs[anchor].value_provenance if anchor is not None else lineage
    whole = EvidenceTarget(step.id, value)
    for condition in step.contract.verifies:
        if condition.operation != "equal":
            continue
        port = condition.args[1]
        reference = inputs[port]
        if anchor is None or anchor == port:
            reason = "no distinct checked primary value anchor"
            dependencies = (step.id, *bindings.values())
        else:
            reason = assess_independence(support, reference.value_provenance, direct=reference.observation)
            dependencies = (step.id, bindings[anchor], bindings[port])
        limitations = (reason,) if reason else ("independent equality under registered host lineage",)
        assertions.append(Evidence(
            "reconciliation", step.id, str(condition), dependencies, "UNVERIFIED" if reason else "VERIFIED",
            scope=value.attrs, amount=value.payload if isinstance(value.payload, Decimal) else None,
            primary=support, reference=reference.value_provenance, limitations=limitations,
            asserted_value=value, applies_to=whole
        ))

    if anchor is not None:
        for item in applicable_assertions(inputs[anchor], bindings[anchor]):
            target = EvidenceTarget(step.id, value, item.applies_to.boundary, item.applies_to.field)
            assertions.append(item.transfer(target))
    projected, projection_checks = project_assertions(step, impl, inputs, value, projection, bindings)
    return (*assertions, *projected), (*checks, *projection_checks)


def verification_status(assertions):
    return "VERIFIED" if assertions and all(item.conclusion == "VERIFIED" for item in assertions) else "UNVERIFIED"


def execute(plan, host, grants, *, facts=None, replacements=None):
    check_plan(plan, host, grants)
    facts = {} if facts is None else facts
    replacements = {} if replacements is None else replacements
    records, unknowns, trace = {}, {}, []
    types = {t.name: t for t in plan.types}
    origins = {label: frozenset(roots) for label, roots in host.source_origins.items()}
    projections = host.projections.copy()
    evidence = []

    # All givens, effects, and adapter identities are checked before callbacks.
    for fact in plan.facts:
        source = f"given:{fact.name}"
        if fact.name not in facts:
            raise RuntimeErrorANCL(f"missing given value: {fact.name}")
        value = facts[fact.name]
        match_value(value, fact.type, types, unknowns, source)
        records[source] = Record(value, Lineage())
        evidence.extend(checked_value(source, source, value))
        evidence.append(Evidence("provenance", source, "caller-provided fact", (source,), "UNVERIFIED",
                                 limitations=("no registered origin for caller-provided value",)))
    if set(replacements) - {step.id for step in plan.steps}:
        raise RuntimeErrorANCL("replacement references an unknown plan step")
    selected = {}
    for step in plan.steps:
        name = replacements.get(step.id, step.implementation)
        if name not in (step.implementation, *step.alternatives):
            raise RuntimeErrorANCL(f"{step.id}: {name} is not a registered equivalent implementation")
        impl = host.implementations.get(name)
        if impl is None or impl.id != name or impl.contract != step.contract:
            raise RuntimeErrorANCL(f"{step.id}: unavailable or non-equivalent implementation {name}")
        selected[step.id] = impl

    for step in plan.steps:
        cap, impl = step.contract, selected[step.id]
        inputs = {e.port: records[e.source] for e in step.inputs}
        checks = []
        for edge in step.inputs:
            value = inputs[edge.port].value
            where = f"{step.id}/{edge.port}"
            match_value(value, edge.expected, types, unknowns, where)
            checks.extend(checked_value(where, edge.source, value))
        parameters = {name: unknowns.get(term, term) for name, term in step.parameters
                      if not slot(term) or term in unknowns}
        checks.extend(preconditions(step, inputs, parameters))
        try:
            value = impl.call({p: record.value for p, record in inputs.items()}, parameters)
        except Exception as error:
            raise RuntimeErrorANCL(f"{cap.name}: implementation {impl.id} failed: {error}") from error
        match_value(value, step.output, types, unknowns, f"{cap.name} output")
        checks.extend(checked_value(step.id, step.id, value))
        parents = [record.value_provenance for record in inputs.values()]
        own_observation = cap.effect == "read"
        if own_observation:
            parents.append(Lineage.observation(impl.source, origins))
        lineage = Lineage.combine(parents)
        checks.append(Evidence("provenance", step.id, "registered observation and dependency roots",
                               tuple(edge.source for edge in step.inputs),
                               "CONFIRMED" if lineage.complete and lineage.roots else "UNVERIFIED",
                               primary=lineage, limitations=("trusted synthetic origin registry",)))
        assertions, verification_checks = evaluate_assertions(
            step, impl, inputs, value, lineage, projections.get(impl.id))
        checks.extend(verification_checks)
        records[step.id] = Record(value, lineage, own_observation, assertions)
        trace.append({"step": step.id, "contract": f"{cap.name}@{cap.version}",
                      "implementation": impl.id, "sources": sorted(lineage.labels),
                      "inputs": tuple(edge.source for edge in step.inputs),
                      "value_provenance": lineage,
                      "verification_checks": [item.conclusion for item in assertions],
                      "evidence": (*checks, *assertions)})

    result = records[plan.result]
    match_value(result.value, plan.goal.output, types, unknowns, "goal output")
    evidence.extend(checked_value(plan.goal.name, plan.result, result.value))
    assertions = applicable_assertions(result, plan.result)
    evidence.extend(assertions)
    whole = tuple(item for item in assertions if item.applies_to.boundary == "whole")
    fields = tuple(item for item in assertions if item.applies_to.boundary == "field")
    scope = "whole" if whole else "fields" if fields else "none"
    return Execution(result.value, verification_status(whole or fields), tuple(trace), tuple(evidence),
                     result.value_provenance, verification_status(whole), scope)
