from __future__ import annotations

import unittest
from dataclasses import replace
from decimal import Decimal

from ancl import CompileError, Condition, Host, ResolutionExecutionError, Resolver, TypeDecl, Value, build_catalog, capability
from ancl.checker import check_plan
from ancl.core import run, solve_goal
from ancl.syntax import parse
from experiments.scope_inference import __main__ as study


OUTPUT = TypeDecl("Output", ("Unit", "Depot"), "decimal")
OTHER = TypeDecl("Other", ("Depot", "Item"), "decimal")
INPUT_CATALOG = parse("type Input<Depot,Unit>: decimal;")
REQUIRES = (Condition("==", ("$Depot", "East")),)


@capability("Copy", version=1, effect="pure", same_scope=("Depot",), fixed={"Unit": "Each"}, requires=REQUIRES)
def scoped(source: "Input") -> "Output":
    return source.payload


@capability("Copy", version=1, effect="pure", requires=REQUIRES)
def explicit(source: "Input<$Depot,Each>") -> "Output<Each,$Depot>":
    return source.payload


class ScopeInferenceTests(unittest.TestCase):
    def setUp(self):
        self.host = Host({"input": INPUT_CATALOG}, {})
        self.start = Resolver(self.host, ("input",), frozenset({"approved.read"}))

    def test_register_expands_each_type_in_its_declared_dimension_order(self):
        pending = build_catalog("copy", scoped, types=(OUTPUT,))
        actual = pending.register(self.start)
        expected = build_catalog("copy", explicit, types=(OUTPUT,)).register(self.start)
        self.assertEqual(actual.host.catalogs["copy"], expected.host.catalogs["copy"])
        self.assertEqual(actual.describe("Output"), expected.describe("Output"))
        self.assertEqual((actual.grants, actual.allow, actual.limits),
                         (self.start.grants, self.start.allow, self.start.limits))
        self.assertFalse(self.host.implementations)

        for depot, unit, supplied in (("East", "Each", "East,Each"), ("West", "Each", "West,Each"),
                                      ("East", "Box", "East,Box"), ("East", "Each", "West,Each")):
            with self.subTest(depot=depot, unit=unit, supplied=supplied):
                source = parse(f"""use input; use copy; given x: Input<{supplied}>;
                    goal G {{ output: Output<{unit},{depot}>; allow: pure; resolve: registry; compose: auto; }}""")
                old = solve_goal(source, expected.host, expected.grants)
                new = solve_goal(source, actual.host, actual.grants)
                self.assertEqual((new.status, new.plan, new.diagnostics), (old.status, old.plan, old.diagnostics))
                if (depot, unit, supplied) == ("East", "Each", "East,Each"):
                    self.assertEqual(new.status, "SAT")
                    check_plan(new.plan, actual.host, actual.grants)
                    result = run(new.plan, actual.host, actual.grants,
                                 facts={"x": Value("Input", ("East", "Each"), Decimal(3))})
                    self.assertEqual(result.result, Value("Output", ("Each", "East"), Decimal(3)))
                    self.assertEqual(result.whole_verification, "UNVERIFIED")
                else:
                    self.assertEqual(new.status, "UNSAT")

    def test_resolution_is_local_to_each_catalog_registration(self):
        pending = build_catalog("copy", scoped, types=(OUTPUT,))
        other = Resolver(Host({"input": parse("type Input<Unit,Depot>: decimal;")}, {}),
                         ("input",), frozenset())
        first = pending.register(self.start)
        second = pending.register(other)
        self.assertEqual(first.describe("Output")["candidates"][0]["inputs"], {"source": "Input<$Depot,Each>"})
        self.assertEqual(second.describe("Output")["candidates"][0]["inputs"], {"source": "Input<Each,$Depot>"})
        with self.assertRaisesRegex(CompileError, "unknown type.*Input"):
            pending.register(replace(self.start, catalogs=()))
        conflict = parse("type Input<Depot,Item>: decimal;")
        with self.assertRaisesRegex(CompileError, "Input: conflicting host type definitions"):
            pending.register(replace(self.start, host=Host({"input": INPUT_CATALOG, "other": conflict}, {})))
        with self.assertRaisesRegex(CompileError, "duplicate contract"):
            build_catalog("copy", scoped, explicit, types=(OUTPUT,))

    def test_incompatible_or_ambiguous_declarations_are_rejected(self):
        with self.assertRaisesRegex(CompileError, "missing.*Unit.*unexpected.*Item"):
            build_catalog("copy", scoped, types=(OUTPUT,)).register(
                Resolver(Host({"input": replace(INPUT_CATALOG, types=(replace(OTHER, name="Input"),))}, {}),
                         ("input",), frozenset()))

        for options in ({"same_scope": ("Depot", "Depot")}, {"same_scope": "Depot"},
                        {"same_scope": ("Depot",), "fixed": {"Depot": "East"}},
                        {"fixed": {"Unit": "$U"}}, {"fixed": {"Unit": "?"}}):
            with self.subTest(options=options), self.assertRaises(CompileError):
                capability("Invalid", version=1, effect="pure", **options)

        with self.assertRaisesRegex(CompileError, "bare.*type"):
            @capability("Mixed", version=1, effect="pure", same_scope=("Depot", "Unit"))
            def mixed(source: "Input<$D,$U>") -> "Output":
                return source.payload

        with self.assertRaisesRegex(CompileError, "conflicting output name"):
            @capability("Collision", version=1, effect="pure", same_scope=("Depot", "Unit"))
            def collision(result: "Input") -> "Output":
                return result.payload

        @capability("Invalid", version=1, effect="pure", same_scope=("Depot", "Unit"),
                    requires=(Condition("==", ("$Unknown", "East")),))
        def invalid(source: "Input") -> "Output":
            return source.payload

        with self.assertRaisesRegex(CompileError, "invalid attribute requirement"):
            build_catalog("invalid", invalid, types=(OUTPUT,)).register(self.start)

    def test_synthetic_stock_and_finance_preserve_checked_results_and_authority(self):
        stock_scope = dict(zip(study.stock.DIMENSIONS, study.stock.DEFAULT))
        old = study.inventory(study.replenish_explicit)
        new = study.inventory(study.replenish_shared)
        self.assertEqual(new.host.catalogs["restock"], old.host.catalogs["restock"])
        for scope, expected in ((stock_scope, Decimal(20)), ({**stock_scope, "Unit": "Box"}, Decimal(3))):
            with self.subTest(stock=scope):
                explicit = old.resolve("Replenishment", scope=scope)
                expanded = new.resolve("Replenishment", scope=scope)
                self.assertEqual(expanded.planning.plan, explicit.planning.plan)
                self.assertEqual(expanded.execution, explicit.execution)
                self.assertEqual(expanded.result.payload, expected)
                self.assertNotIn("ReadInTransit", {step.contract.name for step in expanded.planning.plan.steps})
        denied = study.inventory(study.replenish_shared, {"stock.read"}).resolve("Replenishment", scope=stock_scope)
        self.assertEqual(denied.status, "UNSAT")
        self.assertTrue(any("stock.target" in diagnostic for diagnostic in denied.diagnostics))

        feeds = study.monthly.fixture()
        finance_scope = dict(zip(study.monthly.DIMENSIONS, study.monthly.DEFAULT))
        old = study.finance(study.surplus_explicit, feeds)
        new = study.finance(study.surplus_shared, feeds)
        self.assertEqual(new.host.catalogs["monthly"], old.host.catalogs["monthly"])
        for scope, expected, verified in ((finance_scope, Decimal("300.00"), "VERIFIED"),
                                          ({**finance_scope, "Org": "Neurology"}, Decimal("-250.00"), "VERIFIED")):
            with self.subTest(finance=scope):
                explicit = old.resolve("CheckedSurplus", scope=scope)
                expanded = new.resolve("CheckedSurplus", scope=scope)
                self.assertEqual(expanded.planning.plan, explicit.planning.plan)
                self.assertEqual(expanded.execution, explicit.execution)
                self.assertEqual(expanded.result.payload.as_tuple(), expected.as_tuple())
                self.assertEqual(expanded.execution.whole_verification, verified)
        mismatch = {**finance_scope, "Period": "M2026_02"}
        self.assertEqual(new.resolve("Surplus", scope=mismatch).execution.whole_verification, "UNVERIFIED")
        for resolver in (old, new):
            with self.assertRaisesRegex(ResolutionExecutionError, "verification equal"):
                resolver.resolve("CheckedSurplus", scope=mismatch)
        self.assertEqual(new.resolve("Surplus", scope={**finance_scope, "Basis": "Budget"}).status, "UNSAT")

    def test_independent_periods_and_conversion_keep_explicit_bindings(self):
        periods = dict(zip(study.prior_year.DIMENSIONS, study.prior_year.DEFAULT))
        outcome = study.standard_resolver(study.prior_year.fixture()).resolve("SurplusChange", scope=periods)
        self.assertEqual(outcome.result.payload, Decimal("100.00"))
        self.assertEqual(outcome.execution.whole_verification, "UNVERIFIED")
        self.assertEqual({p.output.attrs[1] for p in outcome.planning.plan.steps if p.output.name == "Surplus"},
                         {"M2026_01", "M2025_01"})

        resolver = build_catalog("conversion", study.convert_boxes, types=(study.CONVERTED,)).register(
            study.connect(study.stock.fixture(), study.stock.GRANTS))
        scope = dict(zip(study.stock.DIMENSIONS, study.stock.DEFAULT))
        result = resolver.resolve("ConvertedStock", scope=scope)
        self.assertEqual(result.result, Value("ConvertedStock", study.stock.DEFAULT, Decimal(100)))
        self.assertEqual(resolver.resolve("ConvertedStock", scope={**scope, "Unit": "Box"}).status, "UNSAT")
        self.assertEqual(resolver.resolve("ConvertedStock", scope={**scope, "Item": "Mask"}).status, "UNSAT")
