"""Bounded capability regression planning and in-process compiler API."""
from dataclasses import dataclass
from itertools import count

from .ir import (Edge, GoalIR, PlanIR, Step, contract_digest, established_checks,
                 full_binding, obligations, required_parameters)
from .semantics import (CompileError, Host, Implementation, RuntimeErrorANCL, Value, check_access,
                        Registered, deterministic_binding, lower)
from .syntax import Port, Program, TypeRef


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


@dataclass(frozen=True)
class SearchLimits:
    max_visits: int = 8000
    max_depth: int = 24
    max_steps: int = 4096
    max_contracts: int = 512
    max_facts: int = 128
    max_types: int = 128

    def __post_init__(self):
        if not 0 <= self.max_depth <= 24:
            raise ValueError("max_depth must be between 0 and 24")
        if min(self.max_visits, self.max_steps, self.max_contracts, self.max_facts, self.max_types) < 1:
            raise ValueError("resource limits must be positive")


@dataclass(frozen=True)
class PlanningResult:
    status: str
    plan: PlanIR | None
    visits: int
    memo_hits: int
    diagnostics: tuple[str, ...]


class PlanningError(CompileError):
    def __init__(self, result):
        self.result = result
        super().__init__(f"{result.status}: {'; '.join(result.diagnostics)}")


class SearchLimit(Exception):
    pass


class PlanSizeLimit(SearchLimit):
    pass


class Recipes:
    """A replayable stream of complete symbolic choices within one height."""
    def __init__(self, source):
        self.source = source
        self.items = []

    def __iter__(self):
        index = 0
        while True:
            if index == len(self.items):
                try:
                    choice, _ = next(self.source)
                except StopIteration:
                    return
                self.items.append(choice)
            yield self.items[index]
            index += 1


def nominal_heights(facts, producers):
    """Lower bounds in a relaxation that forgets all attribute constraints."""
    heights = {actual.name: 0 for _, actual in facts}
    changed = True
    while changed:
        changed = False
        for name, candidates in producers.items():
            for candidate in candidates:
                inputs = candidate.contract.inputs
                if all(port.type.name in heights for port in inputs):
                    height = 1 + max((heights[port.type.name] for port in inputs), default=0)
                    if name not in heights or height < heights[name]:
                        heights[name] = height
                        changed = True
    return heights


def closed_types(facts, producers):
    """Exclude any dependency cone that can see variables or dynamic givens."""
    open_names = {t.name for _, t in facts if any(isinstance(a, Var) for a in t.attrs)}
    changed = True
    while changed:
        before = len(open_names)
        for name, candidates in producers.items():
            if any(c.contract.parameters or any(p.type.name in open_names for p in c.contract.inputs)
                   for c in candidates):
                open_names.add(name)
        changed = len(open_names) != before
    return frozenset(open_names)


class Search:
    def __init__(self, registry, goal, grants, limits):
        self.goal, self.limits = goal, limits
        self.ids = count()
        self.visits = self.memo_hits = 0
        self.cutoff = False
        self.diagnostics = {}
        self.memo = {}
        self.facts = sorted(
            ((p.name, TermType(p.type.name, tuple(self.fresh() if a == "?" else a for a in p.type.attrs)))
             for p in goal.givens),
            key=lambda entry: (sum(isinstance(a, Var) for a in entry[1].attrs), entry[0]),
        )
        self.producers = {}
        for name, candidates in registry.producers.items():
            for candidate in candidates:
                cap = candidate.contract
                try:
                    check_access(cap, goal, grants, CompileError)
                    if not candidate.implementations:
                        raise CompileError("missing implementation")
                except CompileError as error:
                    self.note(f"{cap.name}@{cap.version}: {error}")
                else:
                    self.producers.setdefault(name, []).append(candidate)
        self.heights = nominal_heights(self.facts, self.producers)
        self.open_names = closed_types(self.facts, self.producers)

    def fresh(self):
        return Var(next(self.ids))

    def note(self, message):
        if len(self.diagnostics) < 24:
            self.diagnostics[message] = None

    def tick(self):
        if self.visits >= self.limits.max_visits:
            raise SearchLimit(f"search limit: {self.limits.max_visits} visits")
        self.visits += 1

    def match(self, target, env, depth):
        self.tick()
        normalized = TermType(target.name, tuple(resolve(a, env) for a in target.attrs))
        if normalized.name in self.open_names or any(isinstance(a, Var) for a in normalized.attrs):
            yield from self.expand(target, env, depth)
            return
        key = (normalized, depth)
        cached = self.memo.get(key)
        if cached is None:
            cached = self.memo[key] = Recipes(self.expand(normalized, {}, depth))
        else:
            self.memo_hits += 1
        for choice in cached:
            self.tick()
            yield choice, env

    def expand(self, target, env, depth):
        for name, actual in self.facts:
            if actual.name != target.name:
                continue
            self.tick()
            try:
                updated = unify_types(target, actual, env)
            except CompileError as error:
                self.note(f"given {name}: {error}")
                continue
            yield Choice(target, actual, f"given:{name}", {}), updated
        for candidate in self.producers.get(target.name, ()):
            self.tick()
            cap = candidate.contract
            parameters = {name: self.fresh() for name in cap.parameters}
            actual = instantiate(cap.output.type, parameters)
            try:
                updated = unify_types(target, actual, env)
                for condition in cap.requires:
                    if condition.operation == "==":
                        left, right = (parameters[a[1:]] if a.startswith("$") else a for a in condition.args)
                        unify(left, right, updated)
            except CompileError as error:
                self.note(f"{cap.name}@{cap.version}: {error}")
                continue
            ports = tuple(instantiate(port.type, parameters) for port in cap.inputs)
            if any(port.name not in self.heights for port in ports):
                continue
            lower_bound = 1 + max((self.heights[port.name] for port in ports), default=0)
            if lower_bound > depth:
                self.cutoff = True
                continue
            for children, completed in self.dependencies(ports, 0, updated, depth - 1):
                yield Choice(target, actual, candidate, parameters, children), completed
        self.note(f"no producer for {target.name}{target.attrs}")

    def dependencies(self, ports, offset, env, depth):
        if offset == len(ports):
            yield (), env
            return
        for child, updated in self.match(ports[offset], env, depth):
            for rest, completed in self.dependencies(ports, offset + 1, updated, depth):
                yield (child, *rest), completed

    def executable(self, node, env, checked):
        if isinstance(node.source, str) or id(node) in checked:
            return True
        cap = node.source.contract
        available = {resolve(a, env) for child in node.children for a in child.expected.attrs}
        for name in sorted(required_parameters(cap)):
            term = resolve(node.parameters[name], env)
            if isinstance(term, Var) and term not in available:
                self.note(f"{cap.name}: parameter ${name} unavailable before execution")
                return False
        if not all(self.executable(child, env, checked) for child in node.children):
            return False
        checked.add(id(node))
        return True


class PlanBuilder:
    def __init__(self, env, host, grants, max_steps):
        self.env, self.host, self.grants, self.max_steps = env, host, grants, max_steps
        self.steps, self.facts = [], {}
        self.recipes, self.bindings = {}, {}

    def term(self, value):
        resolved = resolve(value, self.env)
        return f"?{resolved.id}" if isinstance(resolved, Var) else resolved

    def type_ref(self, value):
        return TypeRef(value.name, tuple(self.term(a) for a in value.attrs))

    def emit(self, node):
        if isinstance(node.source, str):
            name = node.source.removeprefix("given:")
            actual = self.type_ref(node.actual)
            self.facts[name] = Port(name, actual)
            return node.source, all(not a.startswith("?") for a in actual.attrs)
        if id(node) in self.recipes:
            return self.recipes[id(node)], True

        cap = node.source.contract
        children = tuple(self.emit(child) for child in node.children)
        edges = tuple(Edge(port.name, source, self.type_ref(child.expected))
                      for port, child, (source, _) in zip(cap.inputs, node.children, children))
        params = tuple((name, self.term(var)) for name, var in node.parameters.items())
        output = self.type_ref(node.actual)
        implementations = node.source.implementations
        reusable = (deterministic_binding(node.source, self.host)
                    and all(shared for _, shared in children) and full_binding(edges, output, params))
        key = (cap, implementations, edges, output, params, self.grants)
        if reusable and key in self.bindings:
            step = self.bindings[key]
        else:
            if len(self.steps) >= self.max_steps:
                raise PlanSizeLimit(f"plan size limit: {self.max_steps} execution steps")
            step = f"step:{len(self.steps) + 1}"
            self.steps.append(Step(step, cap, contract_digest(cap), implementations[0],
                                   implementations[1:], edges, output, params))
        if reusable:
            self.bindings[key] = self.recipes[id(node)] = step
        return step, reusable

    def build(self, program, registry, goal, node):
        result, _ = self.emit(node)
        steps = tuple(self.steps)
        facts = tuple(self.facts[name] for name in sorted(self.facts))
        types = tuple(sorted(registry.types.values(), key=lambda t: t.name))
        return PlanIR(goal, types, steps, result, program, self.grants, facts,
                      established_checks(goal, steps), obligations(goal, facts, steps, result))


def solve_goal(program: Program, host: Host, grants: frozenset[str], goal_name=None,
               *, limits=SearchLimits()) -> PlanningResult:
    """Decide SAT/UNSAT or report a resource/fragment cutoff as UNKNOWN."""
    grants = frozenset(grants)
    registry, goal = lower(program, host, goal_name)
    if (sum(map(len, registry.producers.values())) > limits.max_contracts
            or len(goal.givens) > limits.max_facts or len(registry.types) > limits.max_types):
        return PlanningResult("UNKNOWN", None, 0, 0, ("catalog or fact count exceeds search limits",))

    search = Search(registry, goal, grants, limits)
    start_depth = search.heights.get(goal.output.name)
    if start_depth is None:
        return PlanningResult("UNSAT", None, search.visits, search.memo_hits,
                              (f"dependency cycle or no producer reachable for {goal.output}",
                               *search.diagnostics))
    target = instantiate(goal.output, {})
    size_cutoff = None
    try:
        for depth in range(start_depth, limits.max_depth + 1):
            search.cutoff = False
            # Streams are reused within one height iteration. Their later replay
            # could otherwise hide a cutoff recorded by a previous iteration.
            search.memo.clear()
            for node, env in search.match(target, {}, depth):
                if not search.executable(node, env, set()):
                    continue
                try:
                    plan = PlanBuilder(env, host, grants, limits.max_steps).build(program, registry, goal, node)
                except PlanSizeLimit as error:
                    size_cutoff = str(error)
                    continue
                from .checker import check_plan
                check_plan(plan, host, grants, program=program, goal_name=goal.name)
                return PlanningResult("SAT", plan, search.visits, search.memo_hits, ())
            if not search.cutoff and size_cutoff is None:
                return PlanningResult("UNSAT", None, search.visits, search.memo_hits, tuple(search.diagnostics))
            if not search.cutoff:
                break
    except (SearchLimit, RecursionError) as error:
        reason = "search recursion limit" if isinstance(error, RecursionError) else str(error)
    else:
        reason = size_cutoff if size_cutoff and not search.cutoff else f"dependency depth limit: {limits.max_depth}"
    if size_cutoff is not None and size_cutoff != reason:
        diagnostics = (reason, size_cutoff, *search.diagnostics)
    else:
        diagnostics = (reason, *search.diagnostics)
    return PlanningResult("UNKNOWN", None, search.visits, search.memo_hits, diagnostics)


def compile_goal(program: Program, host: Host, grants: frozenset[str], goal_name=None,
                 *, limits=SearchLimits()) -> PlanIR:
    outcome = solve_goal(program, host, grants, goal_name, limits=limits)
    if outcome.plan is None:
        raise PlanningError(outcome)
    return outcome.plan


def run(plan, host, grants, *, facts=None, replacements=None):
    from .runtime import execute
    return execute(plan, host, grants, facts=facts, replacements=replacements)
