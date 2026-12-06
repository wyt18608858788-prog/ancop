import unittest
from dataclasses import replace
from decimal import Decimal
from unittest.mock import patch

from ancl.checker import check_plan
from ancl.core import SearchLimits
from ancl.demo import demo
from ancl.semantic import Resolver
from ancl.semantics import CompileError, RuntimeErrorANCL
from ancl.syntax import parse
from experiments.semantic_finance.controls import monthly_ancop, monthly_python, resolve_monthly
from experiments.semantic_finance.data import DEFAULT, DIMENSIONS, fixture
from experiments.semantic_finance.host import finance_resolver


def scope_of(key=DEFAULT):
    return dict(zip(DIMENSIONS, key))


class SemanticExpressionTests(unittest.TestCase):
    def test_constructs_equivalent_program_with_named_scope_in_any_order(self):
        resolver = finance_resolver(fixture())
        scope = dict(reversed(tuple(scope_of().items())))
        original = parse("""use finance;
            goal resolved {
                output: CheckedSurplus<Cardiology,M2026_01,Accrual,CNY>;
                allow: pure, read;
                resolve: registry;
                compose: auto;
            }""")
        self.assertEqual(resolver.goal("CheckedSurplus", scope=scope), original)

    def test_rejects_invalid_or_ambiguous_goal(self):
        resolver = finance_resolver(fixture())
        for scope in ({}, {**scope_of(), "OtherOrg": "Neurology"},
                      {**scope_of(), "Org": "?"}, {**scope_of(), "Period": "$P"},
                      {**scope_of(), "Currency": ["USD", "CNY"]}):
            with self.subTest(scope=scope), self.assertRaises(CompileError):
                resolver.resolve("Surplus", scope=scope)
        with self.assertRaisesRegex(CompileError, "unknown registered target"):
            resolver.resolve("ServiceCapacity", scope={})
        host = replace(resolver.host, catalogs={**resolver.host.catalogs, "copy": resolver.host.catalogs["finance"]})
        with self.assertRaisesRegex(CompileError, "duplicate type"):
            replace(resolver, host=host, catalogs=("finance", "copy"))

    def test_generic_registry_dimensions_and_status(self):
        resolver = Resolver(demo(), ("assets",), frozenset({"assets.read"}), frozenset({"pure", "read"}))
        target = "Available"
        scope = {"Item": "Gloves", "Depot": "Depot1"}
        sat = resolver.resolve(target, scope=scope)
        self.assertEqual((sat.status, sat.execution.result.payload), ("SAT", Decimal("32")))
        for other, status in ((replace(resolver, grants=frozenset()), "UNSAT"),
                              (replace(resolver, allow=frozenset({"pure"})), "UNSAT"),
                              (replace(resolver, limits=SearchLimits(max_visits=1)), "UNKNOWN")):
            with self.subTest(status=status):
                result = other.resolve(target, scope=scope)
                self.assertEqual(result.status, status)
                self.assertIsNone(result.execution)
                self.assertTrue(result.planning.diagnostics)
        with self.assertRaisesRegex(CompileError, "effects"):
            replace(resolver, allow={"external"})
        with self.assertRaises(TypeError):
            resolver.resolve(target, scope=scope, grants={"assets.write"})

    def test_active_service_executes_checked_plan_with_honest_evidence(self):
        with patch("ancl.checker.check_plan", wraps=check_plan) as compile_check, \
                patch("ancl.runtime.check_plan", wraps=check_plan) as runtime_check:
            result = resolve_monthly(scope_of(), fixture())
        compile_check.assert_called_once()
        runtime_check.assert_called_once()
        self.assertEqual(result.status, "SAT")
        self.assertEqual(result.execution.result.attrs, DEFAULT)
        self.assertEqual(result.execution.result.payload.as_tuple(), Decimal("300.00").as_tuple())
        self.assertEqual(result.execution.whole_verification, "VERIFIED")
        self.assertEqual({step["contract"] for step in result.execution.trace},
                         {"ReadRevenue@1", "ReadExpense@1", "CalculateSurplus@1", "ReadReference@1", "Reconcile@1"})
        assertion, = (item for item in result.execution.evidence if item.kind == "reconciliation")
        self.assertEqual(assertion.scope, DEFAULT)
        self.assertTrue(assertion.primary.roots.isdisjoint(assertion.reference.roots))

    def test_monthly_controls_share_business_outcomes(self):
        feeds = fixture()
        cases = ((DEFAULT, "300.00", "VERIFIED"), (("Neurology", *DEFAULT[1:]), "-250.00", "VERIFIED"),
                 ((*DEFAULT[:3], "USD"), "10.00", "UNVERIFIED"))
        for service in (monthly_python, monthly_ancop):
            for key, amount, evidence in cases:
                with self.subTest(service=service.__name__, key=key):
                    value, status = service(scope_of(key), feeds)
                    self.assertEqual((value.as_tuple(), status), (Decimal(amount).as_tuple(), evidence))
            for scope, error in (({**scope_of(), "Org": "Oncology"}, "missing Expense"),
                                 ({**scope_of(), "Org": "MissingDept"}, "missing Revenue"),
                                 ({**scope_of(), "Period": "M2026_02"}, "verification.*failed"),
                                 ({**scope_of(), "Basis": "Budget"}, "accrual scope"),
                                 ({**scope_of(), "Currency": "EUR"}, "missing Revenue")):
                with self.subTest(service=service.__name__, scope=scope), self.assertRaisesRegex(ValueError, error):
                    service(scope, feeds)

    def test_shifted_expense_is_never_substituted(self):
        feeds = fixture()
        for shifted in (("Neurology", *DEFAULT[1:]), (DEFAULT[0], "M2026_02", *DEFAULT[2:]),
                        (*DEFAULT[:2], "Budget", DEFAULT[3]), (*DEFAULT[:3], "USD")):
            other_only = replace(feeds, ledger={("Revenue", DEFAULT): "1250.00", ("Expense", shifted): "950.00"},
                                 archive={})
            for service in (monthly_python, monthly_ancop):
                with self.subTest(service=service.__name__, shifted=shifted), self.assertRaisesRegex(ValueError, "missing Expense"):
                    service(scope_of(), other_only)

    def test_equal_amount_requires_independent_matching_representation(self):
        feeds = fixture()
        cases = (replace(feeds, archive={("Reference", DEFAULT): "300"}),
                 replace(feeds, origins={**feeds.origins, "closed-period-book": feeds.origins["alpha-ledger"]}),
                 replace(feeds, origins={}))
        for source in cases:
            for service in (monthly_python, monthly_ancop):
                with self.subTest(service=service.__name__, source=source):
                    self.assertEqual(service(scope_of(), source), (Decimal("300.00"), "UNVERIFIED"))

    def test_runtime_failure_has_no_unverified_fallback_for_incorrect_reference(self):
        feeds = fixture()
        scope = {**scope_of(), "Period": "M2026_02"}
        with self.assertRaisesRegex(RuntimeErrorANCL, "Reconcile: verification equal.*failed"):
            resolve_monthly(scope, feeds)
