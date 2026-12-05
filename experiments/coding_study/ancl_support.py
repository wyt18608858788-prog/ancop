"""Optional v0.2.1 tool for participants in arm C."""

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from time import perf_counter_ns

from ancl.core import PlanningResult, SearchLimits, run, solve_goal
from ancl.semantics import CompileError, Host, Implementation, Value
from ancl.syntax import parse
from depot import pricing, stock


GRANTS = frozenset({"depot.stock.read", "depot.price.read"})
READERS = {"stock.on_hand": stock.on_hand, "stock.reserved": stock.reserved,
           "pricing.unit_price": pricing.unit_price}
CALCULATIONS = {"stock.available": stock.available, "stock.fill": stock.fill,
                "pricing.line_total": pricing.line_total}


def _implementation(name, contract, catalog):
    output = contract.output.type

    def value(result, parameters):
        attrs = tuple(parameters[attr[1:]] if attr.startswith("$") else attr
                      for attr in output.attrs)
        return Value(output.name, attrs, Decimal(result))

    if contract.effect == "read":
        read = READERS[name]

        def invoke(inputs, parameters):
            return value(read(catalog, parameters["D"], parameters["P"]), parameters)

        return Implementation(name, contract, invoke, source="fixture.snapshot")

    calculate = CALCULATIONS[name]

    def invoke(inputs, parameters):
        return value(calculate(**{port: item.payload for port, item in inputs.items()}),
                     parameters)

    return Implementation(name, contract, invoke, deterministic=True)


@dataclass(frozen=True)
class Probe:
    decision: PlanningResult
    observation: str
    compile_wall_ns: int
    _host: Host
    _grants: frozenset[str]

    @property
    def status(self):
        return self.decision.status

    def execute(self, facts=None, *, replacements=None):
        """Execute a SAT plan with the same grants and the runtime's plan checker."""
        if self.decision.plan is None:
            raise ValueError(f"no plan to execute ({self.status})")
        started = perf_counter_ns()
        result = run(self.decision.plan, self._host, self._grants, facts=facts,
                     replacements=replacements)
        return result, perf_counter_ns() - started


def probe(catalog, source, *, grants=GRANTS, limits=SearchLimits()):
    """Run a bounded plan probe and keep catalogue observations separate."""
    started = perf_counter_ns()
    program = parse(source)
    if len(program.goals) != 1:
        raise CompileError("provide one goal in source and select the registered catalog with 'use depot;'")
    contracts = parse(Path(__file__).with_name("CAPABILITIES.ancl").read_text(encoding="utf-8"))
    by_key = {cap.key: cap for cap in contracts.capabilities}
    implementations = {}
    for binding in contracts.bindings:
        cap = by_key[(binding.capability, binding.version)]
        if binding.implementation in READERS or binding.implementation in CALCULATIONS:
            implementations[binding.implementation] = _implementation(
                binding.implementation, cap, catalog,
            )
    host = Host({"depot": contracts}, implementations,
                {"fixture.snapshot": frozenset({"synthetic.depot.snapshot"})})
    grants = frozenset(grants)
    decision = solve_goal(program, host, grants, limits=limits)
    if decision.status == "UNKNOWN":
        observation = "search_incomplete"
    elif decision.status == "SAT":
        observation = "plan_available"
    else:
        output = program.goals[0].output.name
        in_scope = contracts.capabilities if "depot" in program.imports else ()
        nominal_types = {cap.output.type.name for cap in (*in_scope, *program.capabilities)}
        nominal_types.update(port.type.name for port in program.givens)
        observation = ("review_catalog_and_constraints" if output in nominal_types
                       else "no_declared_producer")
    return Probe(decision, observation, perf_counter_ns() - started, host, grants)
