"""Trusted registry, ANCL lowering and executable effect policy."""
from dataclasses import dataclass, field
from decimal import Decimal
from itertools import chain
from typing import Callable

from .evidence import EvidenceMapping, FieldProjection, SemanticIdentity
from .ir import GoalIR
from .syntax import Capability, Condition, Port, Program, TypeDecl, TypeRef, atom, valid_version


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
    source: str | None = None
    deterministic: bool = False  # trusted host attestation for a pure implementation


@dataclass(frozen=True)
class Host:
    catalogs: dict[str, Program]
    implementations: dict[str, Implementation]
    source_origins: dict[str, frozenset[str]] = field(default_factory=dict)
    projections: dict[str, FieldProjection | tuple[str, Callable[[Value, Value], bool]]] = field(default_factory=dict)
    representations: dict[str, SemanticIdentity] = field(default_factory=dict)
    evidence_mappings: dict[str, tuple[EvidenceMapping, ...]] = field(default_factory=dict)
    capability_docs: dict[tuple[str, int], str] = field(default_factory=dict)


@dataclass(frozen=True)
class Registered:
    contract: Capability
    implementations: tuple[str, ...]


@dataclass(frozen=True)
class Registry:
    types: dict[str, TypeDecl]
    producers: dict[str, tuple[Registered, ...]]
    declared: dict[tuple[str, int], tuple[str, ...]]


def index(items, key, label):
    result = {}
    for item in items:
        name = key(item)
        if name in result:
            raise CompileError(f"duplicate {label}: {name}")
        result[name] = item
    return result


def select_catalogs(imports, host):
    catalogs = []
    for name in index(imports, lambda name: name, "import"):
        if not atom(name):
            raise CompileError(f"invalid catalog name: {name!r}")
        if name not in host.catalogs:
            raise CompileError(f"unknown host catalog: {name}")
        catalogs.append(host.catalogs[name])
    return catalogs


def check_type_declaration(decl):
    if not isinstance(decl, TypeDecl) or not atom(decl.name):
        raise CompileError(f"invalid type declaration: {decl!r}")
    if (not isinstance(decl.dimensions, tuple) or not all(map(atom, decl.dimensions))
            or len(set(decl.dimensions)) != len(decl.dimensions) or decl.payload not in ("decimal", "text")):
        raise CompileError(f"{decl.name}: invalid dimensions or payload")


def compilation_types(catalogs, host, local_types=()):
    """Validate participating declarations against all definitions of their names."""
    declarations = (*chain.from_iterable(catalog.types for catalog in catalogs), *local_types)
    for decl in declarations:
        check_type_declaration(decl)
    host_definitions = {decl.name: set() for decl in declarations}
    for catalog in host.catalogs.values():
        for decl in catalog.types:
            if decl.name in host_definitions:
                check_type_declaration(decl)
                host_definitions[decl.name].add(decl)
    for name, definitions in sorted(host_definitions.items()):
        if len(definitions) > 1:
            raise CompileError(f"{name}: conflicting host type definitions")

    types = index(declarations, lambda decl: decl.name, "type")
    for name, decl in types.items():
        if host_definitions[name] and decl not in host_definitions[name]:
            raise CompileError(f"{name}: cannot redefine a host type")
    return types


def _attribute_allowed(value, parameters, *, dynamic=False):
    return atom(value) or (isinstance(value, str) and (
        (dynamic and value == "?") or (value.startswith("$") and value[1:] in parameters)
    ))


def check_type(ref, types, parameters=(), *, dynamic=False):
    if not isinstance(ref, TypeRef) or not atom(ref.name) or not isinstance(ref.attrs, tuple):
        raise CompileError(f"invalid type reference: {ref!r}")
    decl = types.get(ref.name)
    if decl is None or len(decl.dimensions) != len(ref.attrs):
        raise CompileError(f"unknown type or incorrect arity: {ref!r}")
    for attr in ref.attrs:
        if not _attribute_allowed(attr, parameters, dynamic=dynamic):
            raise CompileError(f"invalid attribute {attr!r} in type {ref.name}")


def _dotted_name(value):
    return isinstance(value, str) and all(map(atom, value.split(".")))


def check_ports(name, inputs, output):
    if not isinstance(output, Port) or not atom(output.name):
        raise CompileError(f"{name}: invalid output port name")
    if (not isinstance(inputs, tuple) or any(not isinstance(p, Port) or not atom(p.name) for p in inputs)
            or len(inputs) > 16):
        raise CompileError(f"{name}: invalid input ports or more than 16 inputs")
    inputs = index(inputs, lambda port: port.name, "input port")
    if output.name in inputs:
        raise CompileError(f"{name}: conflicting output name {output.name!r}")
    return inputs


def _condition_parts(condition, capability, label):
    if (not isinstance(condition, Condition) or not isinstance(condition.operation, str)
            or not isinstance(condition.args, tuple) or not all(isinstance(arg, str) for arg in condition.args)):
        raise CompileError(f"{capability}: invalid {label} {condition!r}")
    return condition.operation, condition.args


def check_contract(cap, types):
    if not atom(cap.name) or not valid_version(cap.version):
        raise CompileError(f"{cap.name}: invalid capability name or version")
    if (not isinstance(cap.parameters, tuple) or not all(map(atom, cap.parameters))
            or len(set(cap.parameters)) != len(cap.parameters)):
        raise CompileError(f"{cap.name}: invalid or duplicate parameter")
    if (not isinstance(cap.effect, str) or cap.effect not in EFFECTS
            or (cap.effect != "pure" and cap.permission is None)
            or (cap.permission is not None and not _dotted_name(cap.permission))):
        raise CompileError(f"{cap.name}: invalid effect or permission")
    inputs = check_ports(cap.name, cap.inputs, cap.output)
    ports = (*cap.inputs, cap.output)
    for port in ports:
        check_type(port.type, types, cap.parameters)
    used = {a[1:] for p in ports for a in p.type.attrs if a.startswith("$")}
    if used != set(cap.parameters):
        raise CompileError(f"{cap.name}: unused type parameter")
    if not isinstance(cap.requires, tuple) or not isinstance(cap.verifies, tuple):
        raise CompileError(f"{cap.name}: invalid requirement or verification collection")
    for condition in cap.requires:
        op, args = _condition_parts(condition, cap.name, "requirement")
        if op == "==":
            if len(args) != 2 or not all(_attribute_allowed(a, used) for a in args):
                raise CompileError(f"{cap.name}: invalid attribute requirement {condition}")
        elif not (op == "nonnegative" and len(args) == 1 and args[0] in inputs
                  and types[inputs[args[0]].type.name].payload == "decimal"):
            raise CompileError(f"{cap.name}: invalid requirement {condition}")
    for condition in cap.verifies:
        op, args = _condition_parts(condition, cap.name, "verification")
        if op not in {"equal", "unchanged"} or len(args) != 2 or args[0] != cap.output.name or args[1] not in inputs:
            raise CompileError(f"{cap.name}: invalid verification {condition}")
        ref_type = inputs[args[1]].type
        out_type = cap.output.type
        if (ref_type.attrs != out_type.attrs
                or types[ref_type.name].dimensions != types[out_type.name].dimensions
                or types[ref_type.name].payload != types[out_type.name].payload):
            raise CompileError(f"{cap.name}: verification reference must share output dimensions and payload")


def build_registry(program: Program, host: Host) -> Registry:
    catalogs = select_catalogs(program.imports, host)
    modules = [*catalogs, program]
    types = compilation_types(catalogs, host, program.types)
    contracts = index((c for m in modules for c in m.capabilities), lambda c: c.key, "contract")
    for cap in contracts.values():
        check_contract(cap, types)
    bindings = index((b for m in modules for b in m.bindings), lambda b: b.implementation, "binding")
    declared = {key: [] for key in contracts}
    bound = {key: [] for key in contracts}
    for name, b in bindings.items():
        if not _dotted_name(name) or not atom(b.capability) or not valid_version(b.version):
            raise CompileError(f"invalid implementation binding: {b!r}")
        cap = contracts.get((b.capability, b.version))
        impl = host.implementations.get(name)
        if cap is None:
            raise CompileError(f"{name}: binding references an unknown contract")
        declared[cap.key].append(name)
        if impl is None:
            continue
        if impl.id != name or impl.contract != cap:
            raise CompileError(f"{name}: binding has no equivalent host contract")
        if cap.effect != "read" and impl.source is not None:
            raise CompileError(f"{name}: only a read binding may declare a source")
        bound[cap.key].append(name)
    producers = {}
    for key, cap in sorted(contracts.items()):
        entry = Registered(cap, tuple(sorted(bound[key])))
        producers.setdefault(cap.output.type.name, []).append(entry)
    return Registry(types, {t: tuple(entries) for t, entries in producers.items()},
                    {key: tuple(sorted(names)) for key, names in declared.items()})


def lower(program: Program, host: Host, goal_name=None) -> tuple[Registry, GoalIR]:
    registry = build_registry(program, host)
    types = registry.types
    for port in index(program.givens, lambda p: p.name, "given").values():
        if not atom(port.name):
            raise CompileError(f"invalid given name: {port.name!r}")
        check_type(port.type, types, dynamic=True)
    goals = index(program.goals, lambda g: g.name, "goal")
    for goal in goals.values():
        if not atom(goal.name):
            raise CompileError(f"invalid goal name: {goal.name!r}")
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
    return registry, GoalIR(goal.name, goal.output, frozenset(goal.allow), program.givens)


def access_denial(cap, allow, grants):
    if cap.effect not in EXECUTABLE_EFFECTS or cap.effect not in allow:
        return f"{cap.name}@{cap.version}: effect {cap.effect} is not executable/allowed"
    if cap.permission and cap.permission not in grants:
        return f"{cap.name}@{cap.version}: missing permission {cap.permission}"
    return None


def check_access(cap, goal, grants, error):
    denial = access_denial(cap, goal.allow, grants)
    if denial is not None:
        raise error(denial)


def deterministic_binding(candidate, host):
    return candidate.contract.effect == "pure" and bool(candidate.implementations) and all(
        host.implementations[name].deterministic for name in candidate.implementations
    )
