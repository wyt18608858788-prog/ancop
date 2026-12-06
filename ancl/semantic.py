"""Host-bound programmatic entry point for a concrete registered ANCL goal."""

from collections.abc import Mapping
from dataclasses import dataclass

from .core import PlanningResult, SearchLimits, run, solve_goal
from .runtime import Execution
from .semantics import EXECUTABLE_EFFECTS, CompileError, Host, index
from .syntax import TOKEN, Goal, Program, TypeRef


@dataclass(frozen=True)
class Resolution:
    planning: PlanningResult
    execution: Execution | None

    @property
    def status(self) -> str:
        return self.planning.status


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
        missing = set(self.catalogs) - self.host.catalogs.keys()
        if missing:
            raise CompileError(f"unknown host catalogs: {sorted(missing)}")
        return index((decl for name in self.catalogs for decl in self.host.catalogs[name].types),
                     lambda decl: decl.name, "type across selected catalogs")

    def goal(self, target: str, *, scope: Mapping[str, str]) -> Program:
        """Bind dimension names in the registered declaration's order."""
        decl = self._types().get(target) if isinstance(target, str) else None
        if decl is None:
            raise CompileError(f"unknown registered target: {target!r}")
        if len(set(decl.dimensions)) != len(decl.dimensions):
            raise CompileError(f"{target}: ambiguous declared dimensions")
        if not isinstance(scope, Mapping) or any(not isinstance(key, str) for key in scope):
            raise CompileError("scope must map dimension names to concrete atoms")
        scope = dict(scope)
        expected = set(decl.dimensions)
        missing, extra = expected - scope.keys(), scope.keys() - expected
        if missing or extra:
            raise CompileError(f"{target}: missing dimensions {sorted(missing)}; unexpected dimensions {sorted(extra)}")
        attrs = tuple(scope[role] for role in decl.dimensions)
        for role, attr in zip(decl.dimensions, attrs):
            match = TOKEN.fullmatch(attr) if isinstance(attr, str) else None
            if match is None or match.lastgroup != "id":
                raise CompileError(f"{role}: expected a concrete ANCL atom, got {attr!r}")
        goal = Goal("resolved", TypeRef(decl.name, attrs), tuple(sorted(self.allow)), "registry", "auto")
        return Program(self.catalogs, (), (), (), (), (goal,))

    def resolve(self, target: str, *, scope: Mapping[str, str]) -> Resolution:
        """Solve a goal and execute a checked plan only when planning returns SAT."""
        planning = solve_goal(self.goal(target, scope=scope), self.host, self.grants, limits=self.limits)
        execution = run(planning.plan, self.host, self.grants) if planning.plan is not None else None
        return Resolution(planning, execution)
