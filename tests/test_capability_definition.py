from __future__ import annotations

import unittest
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from ancl.capability_definition import build_catalog, capability
from ancl.checker import check_plan
from ancl.core import compile_goal, run, solve_goal
from ancl.semantic import Resolver
from ancl.semantics import CompileError, Host, Implementation, RuntimeErrorANCL, Value
from ancl.syntax import Condition, SyntaxErrorANCL, TypeDecl, TypeRef, parse
from experiments.standard_tools.data import DEFAULT, DIMENSIONS, fixture
from experiments.unified_definition import finance
from experiments.unified_definition.inventory import inventory_summary


RAW = TypeDecl("Raw", ("Site",), "decimal")
DOUBLED = TypeDecl("Doubled", ("Site",), "decimal")
SUMMARY = TypeDecl("Summary", (), "text")


@capability("Double", version=1, effect="pure", requires=(Condition("nonnegative", ("raw",)),))
def double(raw: "Raw<$S>") -> "Doubled<$S>":
    return 2 * raw.payload


@capability("Describe", version=2, effect="pure")
def describe(calculation: "Doubled<$S>") -> "Summary":
    return f"{calculation.attrs[0]}:{calculation.payload}"


class CapabilityDefinitionTests(unittest.TestCase):
    def test_generated_program_matches_native_contracts_and_uses_bound_runtime_attributes(self):
        catalog = build_catalog("tools", double, describe, types=(RAW, DOUBLED, SUMMARY))
        expected = parse("""type Raw<Site>: decimal;
            type Doubled<Site>: decimal;
            type Summary: text;
            capability Double<S>@1 {
                input { raw: Raw<$S>; }
                output result: Doubled<$S>;
                effect: pure;
                require nonnegative(raw);
            }
            implement Double@1 = tools.Double.v1;
            capability Describe<S>@2 {
                input { calculation: Doubled<$S>; }
                output result: Summary;
                effect: pure;
            }
            implement Describe@2 = tools.Describe.v2;
        """)
        self.assertEqual(catalog.program, expected)
        start = Resolver(Host({}, {}), (), frozenset({"sample.read"}))
        selected = catalog.register(start)
        self.assertEqual((selected.grants, selected.allow, selected.limits), (start.grants, start.allow, start.limits))
        self.assertFalse(start.host.implementations)
        self.assertFalse(selected.host.implementations["tools.Double.v1"].deterministic)
        source = parse("""use tools;
            given supplied: Raw<?>;
            goal Display { output: Summary; allow: pure; resolve: registry; compose: auto; }""")
        plan = compile_goal(source, selected.host, selected.grants)
        check_plan(plan, selected.host, selected.grants)
        self.assertEqual([s.implementation for s in plan.steps], ["tools.Double.v1", "tools.Describe.v2"])
        result = run(plan, selected.host, selected.grants, facts={"supplied": Value("Raw", ("East",), Decimal(3))})
        self.assertEqual((result.result.payload, result.whole_verification), ("East:6", "UNVERIFIED"))
        with self.assertRaisesRegex(RuntimeErrorANCL, "nonnegative"):
            run(plan, selected.host, selected.grants, facts={"supplied": Value("Raw", ("East",), Decimal(-3))})

    def test_annotations_are_literals_and_other_effects_cannot_be_declared(self):
        called = []

        def expression():
            called.append(True)
            return "Raw<$S>"

        def malformed(raw: expression()) -> "Doubled<$S>":
            return raw.payload

        def trailing(raw: "Raw<$S>; use other;") -> "Doubled<$S>":
            return raw.payload

        for fn, message in ((malformed, "string literal"), (trailing, "type reference")):
            with self.subTest(fn=fn.__name__), self.assertRaisesRegex(CompileError, message):
                capability("Bad", version=1, effect="pure")(fn)
        self.assertFalse(called)
        with self.assertRaisesRegex(CompileError, "pure"):
            capability("Denied", version=1, effect="read")

    def test_explicit_selection_and_native_registry_reject_conflicts(self):
        valid = build_catalog("tools", double, types=(RAW, DOUBLED))
        start = Resolver(Host({}, {}), (), frozenset())
        registered = valid.register(start)
        with self.assertRaisesRegex(CompileError, "unknown registered target"):
            start.goal("Doubled", scope={"Site": "East"})
        with self.assertRaisesRegex(CompileError, "catalog already registered"):
            valid.register(registered)
        with self.assertRaisesRegex(CompileError, "duplicate contract"):
            build_catalog("duplicate", double, double, types=(RAW, DOUBLED))
        conflict = build_catalog("other", types=(TypeDecl("Raw", ("Site",), "text"),))
        with self.assertRaisesRegex(CompileError, "Raw: conflicting host type definitions"):
            conflict.register(registered)
        repeated = build_catalog("duplicate", double).register(registered)
        with self.assertRaisesRegex(CompileError, "duplicate contract"):
            repeated.resolve("Doubled", scope={"Site": "East"})
        implementation = registered.host.implementations["tools.Double.v1"]
        wrong = replace(implementation, contract=describe.contract)
        forged = replace(registered, host=replace(registered.host, implementations={implementation.id: wrong}))
        with self.assertRaisesRegex(CompileError, "equivalent host contract"):
            forged.resolve("Doubled", scope={"Site": "East"})

    def test_runtime_rejects_wrong_value_scope_nominal_type_and_payload(self):
        wrong_values = (Value("Raw", ("East",), Decimal(1)), Value("Doubled", ("West",), Decimal(1)),
                        Decimal("NaN"), "text")
        for returned in wrong_values:
            @capability("Produce", version=1, effect="pure")
            def produce() -> "Doubled<$S>":
                return returned

            resolver = build_catalog("bad", produce, types=(DOUBLED,)).register(Resolver(Host({}, {}), (), frozenset()))
            with self.subTest(returned=returned), self.assertRaises(RuntimeErrorANCL):
                resolver.resolve("Doubled", scope={"Site": "East"})

    def test_finance_contracts_match_015_and_report_consumes_the_registered_tool(self):
        old = Path(__file__).resolve().parents[1] / "experiments/standard_tools/submissions/B"
        for name, catalog in (("standard", finance.STANDARD), ("report", finance.REPORT)):
            text = parse((old / f"{name}.ancl").read_text(encoding="utf-8"))
            self.assertEqual((catalog.program.capabilities, catalog.program.types), (text.capabilities, text.types))

        scope, feeds = dict(zip(DIMENSIONS, DEFAULT)), fixture()
        resolver = finance.report_resolver(feeds)
        old_finance_scope = {"Org": "Cardiology", "Period": "M2026_01", "Basis": "Accrual", "Currency": "CNY"}
        original_check = resolver.resolve("CheckedSurplus", scope=old_finance_scope)
        self.assertEqual(original_check.execution.whole_verification, "VERIFIED")
        self.assertEqual(finance.surplus_change(scope, feeds), (Decimal("100.00"), "增加"))
        normal = resolver.resolve("OperationsReport", scope=scope)
        self.assertIn("结余变化: 100.00", normal.execution.result.payload)
        self.assertEqual(normal.execution.whole_verification, "UNVERIFIED")
        delta, = (step for step in normal.planning.plan.steps if step.contract.name == "CompareSurplus")
        self.assertIn(delta.id, {edge.source for edge in normal.planning.plan.steps[-1].inputs})

        adapter = resolver.host.implementations[delta.implementation]

        def perturb(inputs, parameters):
            return replace(adapter.call(inputs, parameters), payload=Decimal("107.00"))

        implementations = {**resolver.host.implementations, adapter.id: replace(adapter, call=perturb)}
        instrumented = replace(resolver, host=replace(resolver.host, implementations=implementations))
        with patch.object(finance, "report_resolver", return_value=instrumented):
            self.assertIn("结余变化: 107.00", finance.operations_report(scope, feeds))

    def test_inventory_example_uses_existing_reads_and_respects_grants(self):
        with_access = inventory_summary({"assets.read"})
        self.assertEqual(with_access.execution.result.payload, "Depot1/Gloves: 32 available")
        self.assertEqual([step.contract.name for step in with_access.planning.plan.steps],
                         ["ReadOnHand", "ReadReserved", "CountAvailable", "DescribeStock"])
        self.assertEqual(inventory_summary(set()).status, "UNSAT")

    def test_equality_classification_is_shared_by_text_ast_resolver_and_checker(self):
        template = """type Flag<Site>: text;
            capability Choose<S>@1 {{
                input {{}}
                output result: Flag<$S>;
                effect: pure;
                require {};
            }}
            implement Choose@1 = test.choose;
            goal G {{ output: Flag<East>; allow: pure; resolve: registry; compose: auto; }}"""
        grants = frozenset()

        def native_host(program):
            contract, = program.capabilities
            return Host({}, {"test.choose": Implementation("test.choose", contract, lambda *_: None)})

        source = parse(template.format("$S == East"))
        plan = compile_goal(source, native_host(source), grants)
        for right, expected in (("East", "SAT"), ("West", "UNSAT")):
            with self.subTest(right=right):
                text = parse(template.format(f"$S == {right}"))
                self.assertEqual(solve_goal(text, native_host(text), grants).status, expected)
                wrong = Condition("==", ("$S", right))

                @capability("Choose", version=1, effect="pure", requires=(wrong,))
                def choose() -> "Flag<$S>":
                    return "yes"

                catalog = build_catalog("choose", choose, types=source.types)
                resolver = catalog.register(Resolver(Host({}, {}), (), grants))
                self.assertEqual(resolver.resolve("Flag", scope={"Site": "East"}).status, expected)

        with self.assertRaises(SyntaxErrorANCL):
            parse(template.format("invalid-atom == invalid-atom"))
        with self.assertRaisesRegex(CompileError, "attribute requirement"):
            unknown = parse(template.format("$Other == East"))
            solve_goal(unknown, native_host(unknown), grants)
        invalid = (Condition("==", ("invalid-atom", "invalid-atom")), Condition("==", ("$Other", "East")),
                   Condition("==", ("?", "?")), Condition("==", ("East",)), Condition("==", (42, "East")),
                   Condition("==", ["East", "East"]))
        for condition in invalid:
            with self.subTest(condition=repr(condition)):
                malformed = replace(source.capabilities[0], requires=(condition,))
                direct = replace(source, capabilities=(malformed,))
                with self.assertRaisesRegex(CompileError, "(?:attribute )?requirement"):
                    solve_goal(direct, native_host(direct), grants)
                with self.assertRaisesRegex(RuntimeErrorANCL, "(?:attribute )?requirement"):
                    check_plan(replace(plan, source=direct), native_host(direct), grants)

                @capability("Choose", version=1, effect="pure", requires=(condition,))
                def invalid_choice() -> "Flag<$S>":
                    return "yes"

                catalog = build_catalog("choose", invalid_choice, types=source.types)
                resolver = catalog.register(Resolver(Host({}, {}), (), grants))
                with self.assertRaisesRegex(CompileError, "(?:attribute )?requirement"):
                    resolver.resolve("Flag", scope={"Site": "East"})

    def test_structured_type_references_cannot_bypass_atom_rules(self):
        source = parse("""type Flag<Site>: text; given supplied: Flag<?>;
            goal G { output: Flag<East>; allow: pure; resolve: registry; compose: auto; }""")
        host = Host({}, {})
        for attr in ("not-an-atom", "?3", "$Unknown", None):
            with self.subTest(attr=attr), self.assertRaisesRegex(CompileError, "invalid attribute"):
                goal = replace(source.goals[0], output=TypeRef("Flag", (attr,)))
                solve_goal(replace(source, goals=(goal,)), host, frozenset())
        with self.assertRaisesRegex(CompileError, "invalid attribute"):
            given = replace(source.givens[0], type=TypeRef("Flag", ("?3",)))
            solve_goal(replace(source, givens=(given,)), host, frozenset())
        for decl in (TypeDecl("bad-type", ("Site",), "text"), TypeDecl("Flag", ("bad-dimension",), "text")):
            with self.subTest(decl=decl), self.assertRaisesRegex(CompileError, "invalid type|invalid dimensions"):
                solve_goal(replace(source, types=(decl,)), host, frozenset())

    def test_output_name_uses_real_ports_for_requirements_and_verifications(self):
        self.assertEqual(double.contract.output.name, "result")

        def transform(result: "Raw<$S>") -> "Doubled<$S>":
            return result.payload

        with self.assertRaisesRegex(CompileError, "conflicting output name.*result"):
            capability("Transform", version=1, effect="pure")(transform)
        with self.assertRaisesRegex(CompileError, "invalid output port name"):
            capability("Transform", version=1, effect="pure", output_name="bad-name")(transform)
        good = capability("Transform", version=1, effect="pure", output_name="value",
                          requires=(Condition("nonnegative", ("result",)),),
                          verifies=(Condition("unchanged", ("value", "result")),))(transform)
        start = Resolver(Host({}, {}), (), frozenset())
        source = parse("""use tools; given amount: Raw<East>;
            goal G { output: Doubled<East>; allow: pure; resolve: registry; compose: auto; }""")
        resolver = build_catalog("tools", good, types=(RAW, DOUBLED)).register(start)
        plan = compile_goal(source, resolver.host, resolver.grants)
        value = Value("Raw", ("East",), Decimal(3))
        result = run(plan, resolver.host, resolver.grants, facts={"amount": value})
        self.assertEqual(result.result, Value("Doubled", ("East",), Decimal(3)))
        with self.assertRaisesRegex(RuntimeErrorANCL, r"nonnegative\(result\)"):
            run(plan, resolver.host, resolver.grants, facts={"amount": replace(value, payload=Decimal(-3))})
        adapter = resolver.host.implementations[plan.steps[0].implementation]
        altered = replace(adapter, call=lambda *_: replace(result.result, payload=Decimal(4)))
        altered_host = replace(resolver.host, implementations={adapter.id: altered})
        with self.assertRaisesRegex(RuntimeErrorANCL, r"verification unchanged\(value, result\) failed"):
            run(plan, altered_host, resolver.grants, facts={"amount": value})
        for clause, condition in (("verifies", Condition("unchanged", ("result", "value"))),
                                  ("requires", Condition("nonnegative", ("value",)))):
            bad = capability("Transform", version=1, effect="pure", output_name="value", **{clause: (condition,)})(transform)
            invalid = build_catalog("tools", bad, types=(RAW, DOUBLED)).register(start)
            with self.subTest(clause=clause), self.assertRaisesRegex(CompileError, "invalid (requirement|verification)"):
                compile_goal(source, invalid.host, invalid.grants)

    def test_unbound_output_requires_value_only_when_runtime_must_supply_the_attribute(self):
        def observe(calculation: "Raw<$S>") -> "Summary":
            return f"{calculation.attrs[0]}:{calculation.payload}"

        display = capability("Observe", version=1, effect="pure")(observe)
        for output in (Decimal(3), Value("Raw", ("East",), Decimal(3)), Value("Raw", ("bad-site",), Decimal(3))):
            @capability("Offer", version=1, effect="pure")
            def offer() -> "Raw<$S>":
                return output

            resolver = build_catalog("tools", offer, display, types=(RAW, SUMMARY)).register(
                Resolver(Host({}, {}), (), frozenset()))
            goal = resolver.goal("Summary", scope={})
            outcome = solve_goal(goal, resolver.host, resolver.grants)
            self.assertEqual(outcome.status, "SAT")
            self.assertTrue(outcome.plan.steps[0].output.attrs[0].startswith("?"))
            if isinstance(output, Decimal):
                with self.assertRaisesRegex(RuntimeErrorANCL, r"unbound output parameter \$S.*Return a Value"):
                    run(outcome.plan, resolver.host, resolver.grants)
                self.assertEqual(resolver.resolve("Raw", scope={"Site": "East"}).execution.result.attrs, ("East",))
            elif output.attrs == ("East",):
                result = run(outcome.plan, resolver.host, resolver.grants)
                self.assertEqual(result.result.payload, "East:3")
                with self.assertRaisesRegex(RuntimeErrorANCL, "attribute Site expected"):
                    resolver.resolve("Raw", scope={"Site": "West"})
            else:
                with self.assertRaisesRegex(RuntimeErrorANCL, "invalid runtime attribute"):
                    run(outcome.plan, resolver.host, resolver.grants)
