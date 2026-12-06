from __future__ import annotations

import unittest
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from ancl.capability_definition import build_catalog, capability
from ancl.checker import check_plan
from ancl.core import compile_goal, run
from ancl.semantic import Resolver
from ancl.semantics import CompileError, Host, RuntimeErrorANCL, Value
from ancl.syntax import Condition, TypeDecl, parse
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
