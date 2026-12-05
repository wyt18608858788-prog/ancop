"""Validate a canonical plan against ANCL declarations and current host authority."""
from collections import Counter

from .ir import (GOAL_SCHEMA, PLAN_SCHEMA, PlanIR, atom, contract_digest,
                 established_checks, full_binding, obligations, required_parameters, slot, specialize)
from .semantics import (CompileError, Registered, RuntimeErrorANCL, check_access,
                        deterministic_binding, lower)


def reject(message):
    raise RuntimeErrorANCL(f"invalid plan: {message}")


def checked_facts(plan, goal):
    declarations = {fact.name: fact.type for fact in goal.givens}
    outputs, reusable = {}, {}
    for fact in plan.facts:
        original = declarations.get(fact.name)
        source = f"given:{fact.name}"
        actual = fact.type
        if (source in outputs or original is None or actual.name != original.name
                or len(actual.attrs) != len(original.attrs)
                or any((wanted != "?" and value != wanted) or not (atom(value) or slot(value))
                       for value, wanted in zip(actual.attrs, original.attrs))):
            reject(f"invalid given binding {fact.name}")
        outputs[source] = actual
        reusable[source] = all(atom(a) for a in actual.attrs)
    return outputs, reusable


def checked_parameters(step):
    contract = step.contract
    parameters = dict(step.parameters)
    if (tuple(name for name, _ in step.parameters) != contract.parameters
            or not all(atom(value) or slot(value) for value in parameters.values())):
        reject(f"{step.id}: invalid parameter binding")
    slots_in_inputs = {a for edge in step.inputs for a in edge.expected.attrs if slot(a)}
    for name in required_parameters(contract):
        if slot(parameters[name]) and parameters[name] not in slots_in_inputs:
            reject(f"{step.id}: parameter {name} unavailable before execution")
    for condition in contract.requires:
        if condition.operation == "==":
            left, right = (parameters[a[1:]] if a.startswith("$") else a for a in condition.args)
            if left != right:
                reject(f"{step.id}: unsatisfied parameter constraint {condition}")
    return parameters


def check_plan(plan, host, grants, *, program=None, goal_name=None):
    """Raise RuntimeErrorANCL for an invalid plan before any call is made."""
    if not isinstance(plan, PlanIR) or plan.schema != PLAN_SCHEMA or plan.goal.schema != GOAL_SCHEMA:
        reject("unsupported IR schema")
    if not isinstance(plan.grants, frozenset) or not all(isinstance(p, str) for p in plan.grants):
        reject("invalid authority scope")
    if program is not None and plan.source != program:
        reject("plan source differs from the requested program")
    if goal_name is not None and plan.goal.name != goal_name:
        reject("plan goal differs from the requested goal")
    try:
        registry, goal = lower(plan.source, host, plan.goal.name)
    except (CompileError, TypeError, AttributeError) as error:
        reject(f"source or trusted registry: {error}")
    if plan.goal != goal or plan.types != tuple(sorted(registry.types.values(), key=lambda t: t.name)):
        reject("goal or type declarations differ from semantic lowering")

    entries = {entry.contract.key: entry
               for candidates in registry.producers.values() for entry in candidates}
    types, reusable = checked_facts(plan, goal)
    requested_grants = plan.grants & frozenset(grants)
    dependencies = {}
    fanout = Counter()
    for step in plan.steps:
        if not step.id.startswith("step:") or step.id in types:
            reject(f"invalid or repeated step id {step.id}")
        contract = step.contract
        entry = entries.get(contract.key)
        if entry is None or entry.contract != contract or step.contract_digest != contract_digest(contract):
            reject(f"{step.id}: contract content or digest mismatch")
        bindings = (step.implementation, *step.alternatives)
        available = tuple(name for name in bindings if name in entry.implementations)
        if (not available or len(set(bindings)) != len(bindings)
                or not set(bindings).issubset(registry.declared[contract.key])):
            reject(f"{step.id}: implementation binding differs from trusted registry")
        check_access(contract, goal, requested_grants, RuntimeErrorANCL)
        if tuple(edge.port for edge in step.inputs) != tuple(port.name for port in contract.inputs):
            reject(f"{step.id}: missing or incorrect input ports")
        parameters = checked_parameters(step)
        if step.output != specialize(contract.output.type, parameters):
            reject(f"{step.id}: incorrect output specialization")
        for port, edge in zip(contract.inputs, step.inputs):
            expected = specialize(port.type, parameters)
            if edge.expected != expected or types.get(edge.source) != expected:
                reject(f"{step.id}/{port.name}: missing dependency or inconsistent input binding")
        children = tuple(edge.source for edge in step.inputs)
        fanout.update(children)
        dependencies[step.id] = children
        types[step.id] = step.output
        reusable[step.id] = (deterministic_binding(Registered(contract, available), host)
                             and all(reusable[source] for source in children)
                             and full_binding(step.inputs, step.output, step.parameters))
    if types.get(plan.result) != goal.output:
        reject("result does not match the goal type and scope")
    referenced = set()
    pending = [plan.result]
    while pending:
        source = pending.pop()
        if source not in referenced:
            referenced.add(source)
            pending.extend(dependencies.get(source, ()))
    if referenced != set(types):
        reject("contains unused facts or calls")
    for source, consumers in fanout.items():
        if source in dependencies and consumers > 1 and not reusable[source]:
            reject(f"{source}: independent or uncertified execution cannot be shared")
    if plan.established != established_checks(goal, plan.steps):
        reject("missing or inconsistent static checks")
    if plan.checks != obligations(goal, plan.facts, plan.steps, plan.result):
        reject("missing or inconsistent runtime check obligations")
