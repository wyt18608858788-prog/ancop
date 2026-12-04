"""Registry and compiler for finite typed capability composition."""

from dataclasses import dataclass
from decimal import Decimal
from itertools import count
from typing import Callable

from .syntax import Capability, Port, Program, TypeDecl, TypeRef


class CompileError(ValueError):
    pass


class RuntimeErrorANCL(ValueError):
    pass


EFFECTS = frozenset({"pure", "read", "write", "transaction", "external"})
EXECUTABLE_EFFECTS = frozenset({"pure", "read"})


@dataclass(frozen=True)
class Value:
    type_name: str
    attrs: tuple[str, ...]
    payload: Decimal | str


@dataclass(frozen=True)
class Implementation:
    id: str
    contract: Capability
    call: Callable[[dict[str, Value], dict[str, str]], Value]
    source: str | None = None  # trusted lineage for direct reads


@dataclass(frozen=True)
class Host:
    catalogs: dict[str, Program]
    implementations: dict[str, Implementation]


@dataclass(frozen=True)
class Registered:
    contract: Capability
    implementations: tuple[str, ...]


@dataclass(frozen=True)
class Registry:
    types: dict[str, TypeDecl]
    producers: dict[str, tuple[Registered, ...]]


@dataclass(frozen=True)
class GoalIR:
    name: str
    output: TypeRef
    allow: frozenset[str]
    givens: tuple[Port, ...]


@dataclass(frozen=True)
class Edge:
    port: str
    source: str
    expected: TypeRef


@dataclass(frozen=True)
class Step:
    id: str
    contract: Capability
    implementation: str
    alternatives: tuple[str, ...]
    inputs: tuple[Edge, ...]
    output: TypeRef
    parameters: tuple[tuple[str, str], ...]
    pending: tuple[str, ...]


@dataclass(frozen=True)
class PlanIR:
    goal: GoalIR
    types: tuple[TypeDecl, ...]
    steps: tuple[Step, ...]
    result: str
    schema: str = "ancl.plan.v0.1"


def index(items, key, label):
    result = {}
    for item in items:
        name = key(item)
        if name in result:
            raise CompileError(f"duplicate {label}: {name}")
        result[name] = item
    return result


def check_type(ref, types, parameters=(), *, dynamic=False):
    decl = types.get(ref.name)
    if decl is None or len(decl.dimensions) != len(ref.attrs):
        raise CompileError(f"unknown type or incorrect arity: {ref}")
    for attr in ref.attrs:
        if (attr.startswith("$") and attr[1:] not in parameters) or (attr == "?" and not dynamic):
            raise CompileError(f"invalid attribute {attr} in {ref}")


def check_contract(cap, types):
    if cap.version < 1 or len(set(cap.parameters)) != len(cap.parameters):
        raise CompileError(f"{cap.name}: invalid version or duplicate parameter")
    if cap.effect not in EFFECTS or (cap.effect != "pure" and not cap.permission):
        raise CompileError(f"{cap.name}: invalid effect or missing permission")
    inputs = index(cap.inputs, lambda port: port.name, "input port")
    if cap.output.name in inputs or len(inputs) > 16:
        raise CompileError(f"{cap.name}: conflicting output name or more than 16 inputs")
    ports = (*cap.inputs, cap.output)
    for port in ports:
        check_type(port.type, types, cap.parameters)
    used = {a[1:] for p in ports for a in p.type.attrs if a.startswith("$")}
    if used != set(cap.parameters):
        raise CompileError(f"{cap.name}: unused type parameter")
    for condition in cap.requires:
        op, args = condition.operation, condition.args
        if op == "==":
            if any(a == "?" or (a.startswith("$") and a[1:] not in used) for a in args):
                raise CompileError(f"{cap.name}: invalid attribute requirement {condition}")
            if not any(a.startswith("$") for a in args) and args[0] != args[1]:
                raise CompileError(f"{cap.name}: unsatisfiable requirement {condition}")
        elif not (op == "nonnegative" and len(args) == 1 and args[0] in inputs
                  and types[inputs[args[0]].type.name].payload == "decimal"):
            raise CompileError(f"{cap.name}: invalid requirement {condition}")
    for condition in cap.verifies:
        op, args = condition.operation, condition.args
        if op not in {"equal", "unchanged"} or len(args) != 2 or args[0] != cap.output.name or args[1] not in inputs:
            raise CompileError(f"{cap.name}: invalid verification {condition}")
        ref_type = inputs[args[1]].type
        out_type = cap.output.type
        if (ref_type.attrs != out_type.attrs
                or types[ref_type.name].dimensions != types[out_type.name].dimensions
                or types[ref_type.name].payload != types[out_type.name].payload):
            raise CompileError(f"{cap.name}: verification reference must share output dimensions and payload")


def lower(program: Program, host: Host, goal_name=None) -> tuple[Registry, GoalIR]:
    catalogs = []
    for name in program.imports:
        if name not in host.catalogs:
            raise CompileError(f"unknown host catalog: {name}")
        catalogs.append(host.catalogs[name])
    modules = [*catalogs, program]
    types = index((t for m in modules for t in m.types), lambda t: t.name, "type")
    host_types = {t.name: t for catalog in host.catalogs.values() for t in catalog.types}
    for t in types.values():
        if len(set(t.dimensions)) != len(t.dimensions) or t.payload not in {"decimal", "text"}:
            raise CompileError(f"{t.name}: invalid dimensions or payload")
        if t.name in host_types and host_types[t.name] != t:
            raise CompileError(f"{t.name}: cannot redefine a host type")
    contracts = index((c for m in modules for c in m.capabilities), lambda c: c.key, "contract")
    for cap in contracts.values():
        check_contract(cap, types)
    bindings = index((b for m in modules for b in m.bindings), lambda b: b.implementation, "binding")
    bound = {key: [] for key in contracts}
    for name, b in bindings.items():
        cap = contracts.get((b.capability, b.version))
        impl = host.implementations.get(name)
        if cap is None:
            raise CompileError(f"{name}: binding references an unknown contract")
        if impl is None:
            continue
        if impl.id != name or impl.contract != cap:
            raise CompileError(f"{name}: binding has no equivalent host contract")
        if (cap.effect == "read") != bool(impl.source):
            raise CompileError(f"{name}: read binding requires trusted source lineage")
        bound[cap.key].append(name)
    producers = {}
    for key, cap in sorted(contracts.items()):
        entry = Registered(cap, tuple(sorted(bound[key])))
        producers.setdefault(cap.output.type.name, []).append(entry)
    for port in index(program.givens, lambda p: p.name, "given").values():
        check_type(port.type, types, dynamic=True)
    goals = index(program.goals, lambda g: g.name, "goal")
    for goal in goals.values():
        check_type(goal.output, types)
        if not set(goal.allow) <= EFFECTS or len(set(goal.allow)) != len(goal.allow):
            raise CompileError(f"{goal.name}: invalid effect allow list")
        if (goal.resolve, goal.compose) != ("registry", "auto"):
            raise CompileError(f"{goal.name}: expected resolve: registry; compose: auto;")
    if goal_name is None and len(goals) == 1:
        goal_name = next(iter(goals))
    if goal_name not in goals:
        raise CompileError("select an existing goal with --goal (required for multiple goals)")
    goal = goals[goal_name]
    registry = Registry(types, {t: tuple(entries) for t, entries in producers.items()})
    return registry, GoalIR(goal.name, goal.output, frozenset(goal.allow), program.givens)


@dataclass(frozen=True)
class Var:
    id: int


@dataclass(frozen=True)
class TermType:
    name: str
    attrs: tuple[str | Var, ...]


def resolve(term, env):
    while isinstance(term, Var) and term in env:
        term = env[term]
    return term


def unify(left, right, env):
    left, right = resolve(left, env), resolve(right, env)
    if left == right:
        return
    if isinstance(left, Var):
        env[left] = right
    elif isinstance(right, Var):
        env[right] = left
    else:
        raise CompileError(f"attribute mismatch: {left} != {right}")


def unify_types(left, right, env):
    if left.name != right.name or len(left.attrs) != len(right.attrs):
        raise CompileError(f"type mismatch: {left.name} versus {right.name}")
    joined = env.copy()
    for a, b in zip(left.attrs, right.attrs):
        unify(a, b, joined)
    return joined


def instantiate(ref, parameters):
    return TermType(ref.name, tuple(parameters[a[1:]] if a.startswith("$") else a for a in ref.attrs))


@dataclass(frozen=True)
class Choice:
    expected: TermType
    actual: TermType
    source: str | Registered
    parameters: dict[str, Var]
    children: tuple["Choice", ...] = ()


def check_access(cap, goal, grants, error):
    if cap.effect not in EXECUTABLE_EFFECTS or cap.effect not in goal.allow:
        raise error(f"{cap.name}@{cap.version}: effect {cap.effect} is not executable/allowed")
    if cap.permission and cap.permission not in grants:
        raise error(f"{cap.name}@{cap.version}: missing permission {cap.permission}")


class Search:
    def __init__(self, registry, goal, grants):
        self.registry = registry
        self.goal = goal
        self.grants = grants
        self.ids = count()
        self.facts = [
            (p.name, TermType(p.type.name, tuple(self.fresh() if a == "?" else a for a in p.type.attrs)))
            for p in goal.givens
        ]
        self.diagnostics = {}
        self.visits = 0

    def fresh(self):
        return Var(next(self.ids))

    def note(self, message):
        if len(self.diagnostics) < 24:
            self.diagnostics[message] = None

    def match(self, target, env, stack=()):
        self.visits += 1
        if self.visits > 8000:
            raise CompileError("search limit: 8000 dependency visits")
        if len(stack) >= 24:
            self.note("search depth limit: 24 dependencies")
            return
        for name, actual in self.facts:
            if actual.name != target.name:
                continue
            try:
                updated = unify_types(target, actual, env)
            except CompileError as error:
                self.note(f"given {name}: {error}")
                continue
            yield Choice(target, actual, "given:" + name, {}), updated
        concrete = TermType(target.name, tuple(resolve(a, env) for a in target.attrs))
        if all(isinstance(a, str) for a in concrete.attrs) and concrete in stack:
            self.note(f"dependency cycle for {concrete.name}{concrete.attrs}")
            return
        for candidate in self.registry.producers.get(target.name, ()):
            cap = candidate.contract
            parameters = {name: self.fresh() for name in cap.parameters}
            actual = instantiate(cap.output.type, parameters)
            try:
                updated = unify_types(target, actual, env)
                check_access(cap, self.goal, self.grants, CompileError)
                if not candidate.implementations:
                    raise CompileError("missing implementation")
                for condition in cap.requires:
                    if condition.operation == "==":
                        unify(*(parameters[a[1:]] if a.startswith("$") else a
                                for a in condition.args), updated)
            except CompileError as error:
                self.note(f"{cap.name}@{cap.version}: {error}")
                continue
            ports = tuple(instantiate(port.type, parameters) for port in cap.inputs)
            for children, completed in self.dependencies(ports, 0, updated, (*stack, concrete)):
                yield Choice(target, actual, candidate, parameters, children), completed
        self.note(f"no producer for {concrete.name}{concrete.attrs}")

    def dependencies(self, ports, offset, env, stack):
        if offset == len(ports):
            yield (), env
            return
        for child, updated in self.match(ports[offset], env, stack):
            for rest, completed in self.dependencies(ports, offset + 1, updated, stack):
                yield (child, *rest), completed

    def executable(self, node, env):
        if isinstance(node.source, str):
            return True
        cap = node.source.contract
        available = {resolve(a, env) for child in node.children for a in child.expected.attrs}
        required = set(cap.parameters) if cap.effect == "read" else {
            a[1:] for c in cap.requires if c.operation == "=="
            for a in c.args if a.startswith("$")
        }
        for name in sorted(required):
            term = resolve(node.parameters[name], env)
            if isinstance(term, Var) and term not in available:
                self.note(f"{cap.name}: parameter ${name} unavailable before execution")
                return False
        return all(self.executable(child, env) for child in node.children)


def compile_goal(program: Program, host: Host, grants: frozenset[str], goal_name=None) -> PlanIR:
    registry, goal = lower(program, host, goal_name)
    search = Search(registry, goal, grants)
    try:
        solved = next(((node, env) for node, env in search.match(instantiate(goal.output, {}), {})
                       if search.executable(node, env)), None)
    except RecursionError as error:
        raise CompileError("search stack limit reached") from error
    if solved is None:
        reasons = "; ".join(search.diagnostics)
        raise CompileError(f"cannot compose {goal.name} -> {goal.output}: {reasons}")
    choice, env = solved
    steps = []

    def term(value):
        resolved = resolve(value, env)
        return f"?{resolved.id}" if isinstance(resolved, Var) else resolved

    def type_ref(value):
        return TypeRef(value.name, tuple(term(a) for a in value.attrs))

    def emit(node):
        if isinstance(node.source, str):
            return node.source
        cap = node.source.contract
        edges = tuple(Edge(port.name, emit(child), type_ref(child.expected))
                      for port, child in zip(cap.inputs, node.children))
        params = tuple((name, term(var)) for name, var in node.parameters.items())
        output = type_ref(node.actual)
        pending = [f"input {edge.port} matches {edge.expected}" for edge in edges]
        pending.extend(str(c) for c in cap.requires
                       if c.operation != "=="
                       or any(a.startswith("$") and dict(params)[a[1:]].startswith("?") for a in c.args))
        pending.extend(f"verify {c}" for c in cap.verifies)
        pending.append(f"output {cap.output.name} matches {output}")
        implementations = node.source.implementations
        step = Step(f"step:{len(steps) + 1}", cap, implementations[0],
                    implementations[1:], edges, output, params, tuple(pending))
        steps.append(step)
        return step.id

    result = emit(choice)
    return PlanIR(goal, tuple(sorted(registry.types.values(), key=lambda t: t.name)),
                  tuple(steps), result)


# Public API. Runtime consumes Plan IR without parsing ANCL or resolving capabilities.
def run(plan, host, grants, *, facts=None, replacements=None):
    from .runtime import execute

    return execute(plan, host, grants, facts=facts, replacements=replacements)
