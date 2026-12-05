import unittest
from dataclasses import replace
from decimal import Decimal

from ancl.core import CompileError, Host, Implementation, RuntimeErrorANCL, Value, compile_goal, run
from ancl.syntax import parse


def fixture(source, functions, *, deterministic=(), origins=None):
    program = parse(source)
    contracts = {cap.key: cap for cap in program.capabilities}
    implementations = {}
    for binding in program.bindings:
        contract = contracts[binding.capability, binding.version]
        function = functions[binding.implementation]
        options = {}
        if "deterministic" in Implementation.__dataclass_fields__:
            options["deterministic"] = binding.implementation in deterministic
        label = binding.implementation if contract.effect == "read" else None
        implementations[binding.implementation] = Implementation(
            binding.implementation, contract, function, label, **options
        )
    if origins is not None:
        return program, Host({}, implementations, source_origins=origins)
    return program, Host({}, implementations)


def shared_fixture(size):
    declarations = [f"type T{i}: decimal;" for i in range(size)]
    functions = {}
    for i in range(size):
        inputs = "" if i == 0 else f"left: T{i - 1}; right: T{i - 1};"
        declarations.append(
            f"capability C{i}@1 {{ input {{ {inputs} }} output out: T{i}; effect: pure; }} "
            f"implement C{i}@1 = fixture.c{i};"
        )

        def compute(values, _, level=i):
            amount = sum((value.payload for value in values.values()), Decimal(0)) if level else Decimal(1)
            return Value(f"T{level}", (), amount)

        functions[f"fixture.c{i}"] = compute
    declarations.append(f"goal G {{ output: T{size - 1}; allow: pure; resolve: registry; compose: auto; }}")
    return fixture("\n".join(declarations), functions, deterministic=functions)


class PlanningTests(unittest.TestCase):
    def test_pure_dependency_layers_share_execution(self):
        for size in (12, 13):
            with self.subTest(size=size):
                program, host = shared_fixture(size)
                plan = compile_goal(program, host, frozenset())
                self.assertEqual(len(plan.steps), size)
                execution = run(plan, host, frozenset())
                self.assertEqual(execution.result.payload, Decimal(2 ** (size - 1)))
                self.assertEqual(len(execution.trace), size)

    def test_concrete_fact_precedes_unknown_fact(self):
        program = parse("""type X<S>: decimal;
            given first: X<?>; given known: X<A>;
            goal G { output: X<A>; allow: pure; resolve: registry; compose: auto; }""")
        grants = frozenset()
        plan = compile_goal(program, Host({}, {}), grants)
        self.assertEqual(plan.result, "given:known")
        self.assertEqual(run(plan, Host({}, {}), grants, facts={"known": Value("X", ("A",), Decimal(4))}).result.payload, 4)

    def test_unrelated_constant_false_contract_is_legal(self):
        program = parse("""type X: decimal; type Y: decimal; given seed: X;
            capability Never@1 { input {} output out: Y; effect: pure; require A == B; }
            goal G { output: X; allow: pure; resolve: registry; compose: auto; }""")
        plan = compile_goal(program, Host({}, {}), frozenset())
        self.assertEqual(plan.result, "given:seed")

    def test_satisfiable_unsatisfiable_and_budget_unknown(self):
        from ancl.core import SearchLimits, solve_goal

        program, host = shared_fixture(4)
        self.assertEqual(solve_goal(program, host, frozenset()).status, "SAT")
        limited = solve_goal(program, host, frozenset(), limits=SearchLimits(max_visits=1))
        self.assertEqual(limited.status, "UNKNOWN")
        self.assertIsNone(limited.plan)
        shallow = solve_goal(program, host, frozenset(), limits=SearchLimits(max_depth=3))
        self.assertEqual(shallow.status, "UNKNOWN")
        self.assertEqual(solve_goal(program, Host({}, {}), frozenset()).status, "UNSAT")

    def test_shallow_solution_survives_candidate_rename(self):
        from ancl.core import SearchLimits, solve_goal

        for dead, fast in (("ADead", "ZFast"), ("ZDead", "AFast")):
            with self.subTest(dead=dead):
                program, host = fixture(f"""type X: decimal; type Y<S>: decimal; given seed: Y<B>;
                    capability Build@1 {{ input {{ x: Y<B>; }} output out: Y<A>; effect: pure; }}
                    implement Build@1 = impl.build;
                    capability {dead}@1 {{ input {{ x: Y<A>; }} output out: X; effect: pure; }}
                    implement {dead}@1 = impl.dead;
                    capability {fast}@1 {{ input {{}} output out: X; effect: pure; }}
                    implement {fast}@1 = impl.fast;
                    goal G {{ output: X; allow: pure; resolve: registry; compose: auto; }}""",
                    {"impl.build": lambda _, __: Value("Y", ("A",), Decimal(2)),
                     "impl.fast": lambda _, __: Value("X", (), Decimal(1)),
                     "impl.dead": lambda _, __: Value("X", (), Decimal(2))})
                solution = solve_goal(program, host, frozenset(), limits=SearchLimits(max_visits=12))
                self.assertEqual(solution.status, "SAT")
                self.assertEqual([step.implementation for step in solution.plan.steps], ["impl.fast"])

    def test_distinct_specializations_are_not_merged(self):
        program, host = fixture("""type X<S>: decimal; type Y<S>: decimal; type Total: decimal;
            given first: X<A>; given second: X<B>;
            capability Lift<S>@1 { input { x: X<$S>; } output out: Y<$S>; effect: pure; }
            implement Lift@1 = impl.lift;
            capability Join@1 { input { x: Y<A>; y: Y<B>; } output out: Total; effect: pure; }
            implement Join@1 = impl.join;
            goal G { output: Total; allow: pure; resolve: registry; compose: auto; }""",
            {"impl.lift": lambda values, scope: Value("Y", (scope["S"],), values["x"].payload),
             "impl.join": lambda values, _: Value("Total", (), values["x"].payload + values["y"].payload)},
            deterministic={"impl.lift", "impl.join"})
        plan = compile_goal(program, host, frozenset())
        self.assertEqual(len(plan.steps), 3)
        self.assertEqual([step.parameters for step in plan.steps[:2]], [(("S", "A"),), (("S", "B"),)])
        facts = {"first": Value("X", ("A",), Decimal(4)), "second": Value("X", ("B",), Decimal(7))}
        self.assertEqual(run(plan, host, frozenset(), facts=facts).result.payload, 11)

    def test_independent_reads_and_authority(self):
        amounts = iter((Decimal(4), Decimal(7)))
        program, host = fixture("""type Sample: decimal; type Wrap: decimal; type Total: decimal;
            capability Observe@1 { input {} output out: Sample; effect: read; permission: sensor.read; }
            implement Observe@1 = impl.observe;
            capability Copy@1 { input { x: Sample; } output out: Wrap; effect: pure; }
            implement Copy@1 = impl.copy;
            capability Join@1 { input { x: Wrap; y: Wrap; } output out: Total; effect: pure; }
            implement Join@1 = impl.join;
            goal G { output: Total; allow: read, pure; resolve: registry; compose: auto; }""",
            {"impl.observe": lambda _, __: Value("Sample", (), next(amounts)),
             "impl.copy": lambda inputs, _: Value("Wrap", (), inputs["x"].payload),
             "impl.join": lambda inputs, _: Value("Total", (), inputs["x"].payload + inputs["y"].payload)},
            deterministic={"impl.copy", "impl.join"})
        grants = frozenset({"sensor.read"})
        plan = compile_goal(program, host, grants)
        self.assertEqual(len(plan.steps), 5)
        with self.assertRaisesRegex(RuntimeErrorANCL, "permission"):
            run(plan, host, frozenset())
        execution = run(plan, host, grants)
        self.assertEqual(execution.result.payload, 11)
        self.assertEqual(sum(row["implementation"] == "impl.observe" for row in execution.trace), 2)
        with self.assertRaisesRegex(CompileError, "permission"):
            compile_goal(program, host, frozenset())

    def test_missing_determinism_preserves_occurrences(self):
        program, host = shared_fixture(3)
        impl = host.implementations["fixture.c0"]
        if "deterministic" in Implementation.__dataclass_fields__:
            host = replace(host, implementations={**host.implementations, impl.id: replace(impl, deterministic=False)})
        plan = compile_goal(program, host, frozenset())
        self.assertEqual(len(plan.steps), 7)

    def test_zero_step_plan_and_tampered_checks(self):
        from ancl.checker import check_plan

        program = parse("""type X<S>: decimal; given a: X<?>;
            goal G { output: X<A>; allow: pure; resolve: registry; compose: auto; }""")
        host, grants = Host({}, {}), frozenset()
        plan = compile_goal(program, host, grants)
        self.assertFalse(plan.steps)
        self.assertEqual({item.kind for item in plan.checks}, {"given", "goal"})
        check_plan(plan, host, grants)
        with self.assertRaisesRegex(RuntimeErrorANCL, "obligation"):
            check_plan(replace(plan, checks=()), host, grants)
        with self.assertRaisesRegex(RuntimeErrorANCL, "attribute"):
            run(plan, host, grants, facts={"a": Value("X", ("B",), Decimal(1))})

    def test_checker_rejects_binding_contract_and_authority_tampering(self):
        from ancl.checker import check_plan

        program, host = shared_fixture(2)
        grants = frozenset()
        plan = compile_goal(program, host, grants)
        check_plan(plan, host, grants)
        step = plan.steps[-1]
        for broken in (
            replace(step, inputs=(replace(step.inputs[0], source="step:missing"), *step.inputs[1:])),
            replace(step, contract_digest="0" * 64),
            replace(step, implementation="fixture.unregistered"),
            replace(step, inputs=step.inputs[1:]),
        ):
            with self.subTest(broken=broken), self.assertRaises(RuntimeErrorANCL):
                check_plan(replace(plan, steps=(*plan.steps[:-1], broken)), host, grants)


    def test_service_capacity_uses_the_same_checker_and_runtime(self):
        from pathlib import Path
        from ancl.__main__ import load_facts
        from ancl.checker import check_plan
        from ancl.demo import DEMO_GRANTS, demo
        from ancl.reference import available_service

        root = Path(__file__).resolve().parents[1]
        program = parse((root / "examples/service.ancl").read_text(encoding="utf-8"))
        host = demo()
        plan = compile_goal(program, host, DEMO_GRANTS)
        check_plan(plan, host, DEMO_GRANTS)
        facts = load_facts(root / "examples/service_facts.json")
        outcome = run(plan, host, DEMO_GRANTS, facts=facts)
        self.assertEqual((outcome.result, outcome.verification),
                         available_service(facts["staff"], facts["rooms"], ("SiteA", "Morning")))
        self.assertEqual(outcome.result, Value("ServiceCapacity", ("SiteA", "Morning"), Decimal(9)))
        self.assertEqual(outcome.verification, "UNVERIFIED")

    def test_authority_contexts_do_not_reuse_outcomes(self):
        program, host = fixture("""type X: decimal;
            capability A@1 { input {} output out: X; effect: pure; permission: access.a; }
            implement A@1 = impl.a;
            capability B@1 { input {} output out: X; effect: pure; permission: access.b; }
            implement B@1 = impl.b;
            goal G { output: X; allow: pure; resolve: registry; compose: auto; }""",
            {"impl.a": lambda _, __: Value("X", (), Decimal(11)),
             "impl.b": lambda _, __: Value("X", (), Decimal(23))},
            deterministic={"impl.a", "impl.b"})
        a, b = frozenset({"access.a"}), frozenset({"access.b"})
        first, second = compile_goal(program, host, a), compile_goal(program, host, b)
        self.assertEqual((first.grants, second.grants), (a, b))
        self.assertEqual(run(first, host, a).result.payload, 11)
        self.assertEqual(run(second, host, b).result.payload, 23)
        with self.assertRaisesRegex(RuntimeErrorANCL, "permission"):
            run(first, host, b)

    def test_checker_rejects_shared_non_deterministic_occurrence(self):
        from ancl.checker import check_plan
        from ancl.ir import established_checks, obligations

        program, host = shared_fixture(2)
        original = host.implementations["fixture.c0"]
        host = replace(host, implementations={**host.implementations, original.id: replace(
            original, deterministic=False)})
        grants = frozenset()
        plan = compile_goal(program, host, grants)
        first, _, join = plan.steps
        tampered = replace(join, inputs=(join.inputs[0], replace(join.inputs[1], source=first.id)))
        steps = (first, tampered)
        with self.assertRaisesRegex(RuntimeErrorANCL, "cannot be shared"):
            check_plan(replace(plan, steps=steps,
                               established=established_checks(plan.goal, steps),
                               checks=obligations(plan.goal, plan.facts, steps, plan.result)), host, grants)

    def test_bounded_oracle_corpora(self):
        from experiments.planning import experiments

        outcomes = experiments()
        self.assertEqual(outcomes["nominal"]["matched"], {"SAT": 1593, "UNSAT": 455, "UNKNOWN": 0})
        self.assertEqual(outcomes["generated"]["matched"], {"SAT": 76, "UNSAT": 221, "UNKNOWN": 0})
        self.assertEqual(outcomes["generated"]["read_callbacks"], 17)
