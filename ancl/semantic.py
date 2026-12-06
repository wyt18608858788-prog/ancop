"""Host-bound programmatic entry point for a concrete registered ANCL goal."""

from collections.abc import Mapping
from dataclasses import dataclass

from .core import PlanningResult, SearchLimits, run, solve_goal
from .runtime import Execution
from .semantics import (EXECUTABLE_EFFECTS, CompileError, Host, RuntimeErrorANCL, Value,
                        access_denial, build_registry, compilation_types, select_catalogs)
from .syntax import Goal, Program, TypeRef, atom


@dataclass(frozen=True)
class Resolution:
    planning: PlanningResult
    execution: Execution | None

    @property
    def status(self) -> str:
        return self.planning.status

    @property
    def result(self) -> Value | None:
        return self.execution.result if self.execution is not None else None

    @property
    def diagnostics(self) -> tuple[str, ...]:
        return self.planning.diagnostics


class ResolutionExecutionError(RuntimeErrorANCL):
    """Execution failed after a SAT planning result."""

    def __init__(self, target: str, planning: PlanningResult, error: RuntimeErrorANCL):
        self.planning = planning
        super().__init__(f"{target}: execution failed after {planning.status} planning. {error}")


@dataclass(frozen=True)
class Resolver:
    host: Host
    catalogs: tuple[str, ...]
    grants: frozenset[str]
    allow: frozenset[str] = frozenset({"pure"})
    limits: SearchLimits = SearchLimits()

    def __post_init__(self):
        object.__setattr__(self, "catalogs", tuple(self.catalogs))
        object.__setattr__(self, "grants", frozenset(self.grants))
        object.__setattr__(self, "allow", frozenset(self.allow))
        if not self.allow <= EXECUTABLE_EFFECTS:
            raise CompileError("resolver effects must be executable: pure or read")
        self._types()

    def _types(self):
        return compilation_types(select_catalogs(self.catalogs, self.host), self.host)

    def _registry(self):
        return build_registry(Program(self.catalogs, (), (), (), (), ()), self.host)

    def targets(self) -> tuple[str, ...]:
        """List declared producer targets in the selected catalogs, without planning or reads."""
        return tuple(sorted(self._registry().producers))

    def describe(self, target: str) -> dict:
        """Return registered contract metadata. Direct access does not imply a feasible plan."""
        registry = self._registry()
        decl = registry.types.get(target) if isinstance(target, str) else None
        if decl is None:
            raise CompileError(f"unknown registered target: {target!r}. Use targets() to list producer targets.")
        candidates = []
        for registered in registry.producers.get(target, ()):
            contract = registered.contract
            candidates.append({
                "name": contract.name, "version": contract.version,
                "inputs": {port.name: str(port.type) for port in contract.inputs},
                "output": {contract.output.name: str(contract.output.type)},
                "requires": tuple(map(str, contract.requires)), "verifies": tuple(map(str, contract.verifies)),
                "effect": contract.effect, "permission": contract.permission,
                "implementations": registered.implementations,
                "access_denial": access_denial(contract, self.allow, self.grants),
                "description": self.host.capability_docs.get(contract.key),
            })
        return {"target": decl.name, "dimensions": decl.dimensions, "payload": decl.payload, "candidates": candidates}

    def goal(self, target: str, *, scope: Mapping[str, str]) -> Program:
        """Bind dimension names in the registered declaration's order."""
        decl = self._types().get(target) if isinstance(target, str) else None
        if decl is None:
            raise CompileError(f"unknown registered target: {target!r}. Use targets() to list producer targets.")
        if not isinstance(scope, Mapping) or any(not isinstance(key, str) for key in scope):
            raise CompileError("scope must map dimension names to concrete atoms")
        scope = dict(scope)
        expected = set(decl.dimensions)
        missing, extra = expected - scope.keys(), scope.keys() - expected
        if missing or extra:
            raise CompileError(f"{target}: missing dimensions {sorted(missing)}; unexpected dimensions {sorted(extra)}")
        attrs = tuple(scope[role] for role in decl.dimensions)
        for role, attr in zip(decl.dimensions, attrs):
            if not atom(attr):
                raise CompileError(f"{role}: expected a concrete ANCL atom, got {attr!r}")
        goal = Goal("resolved", TypeRef(decl.name, attrs), tuple(sorted(self.allow)), "registry", "auto")
        return Program(self.catalogs, (), (), (), (), (goal,))

    def resolve(self, target: str, *, scope: Mapping[str, str]) -> Resolution:
        """Solve a goal and execute a checked plan only when planning returns SAT."""
        planning = solve_goal(self.goal(target, scope=scope), self.host, self.grants, limits=self.limits)
        try:
            execution = run(planning.plan, self.host, self.grants) if planning.plan is not None else None
        except RuntimeErrorANCL as error:
            raise ResolutionExecutionError(target, planning, error) from error
        return Resolution(planning, execution)
