import unittest
from dataclasses import replace
from decimal import Decimal

from ancl.semantics import RuntimeErrorANCL
from experiments.complex_economics.catalog import planning_context
from experiments.complex_economics.data import ALL_GRANTS, DEFAULT, DIMENSIONS, fixture, observations, previous_scope


class EconomicFixtureTests(unittest.TestCase):
    scope = dict(zip(DIMENSIONS, DEFAULT))

    def test_financial_source_priority_and_authorized_fallback(self):
        feeds = fixture()
        for grants, amount, name, read in (
            (ALL_GRANTS, "400.00", "hrp", "ReadHRPRevenue@1"),
            (ALL_GRANTS - {"finance.hrp"}, "390.00", "ledger", "ReadLedgerRevenue@1"),
        ):
            with self.subTest(source=name):
                resolver, facts = planning_context(self.scope, feeds, grants)
                self.assertEqual(facts["revenue"].sources, (name,))
                result = resolver.resolve("Surplus", scope=self.scope)
                self.assertEqual(result.execution.result.payload, Decimal(amount))
                self.assertEqual(result.execution.value_provenance.labels, frozenset({name, "expense"}))
                self.assertEqual(result.execution.whole_verification, "UNVERIFIED")
                self.assertEqual(result.execution.trace[0]["contract"], read)
                self.assertEqual(resolver.grants, grants)

    def test_revenue_failures_distinguish_admission_availability_and_precision(self):
        baseline = fixture()
        rows = {**baseline.rows, ("hrp", DEFAULT): ("NaN",)}
        no_finance = replace(baseline, enabled=baseline.enabled - {"hrp", "ledger"})
        cases = (
            (self.scope, no_finance, ALL_GRANTS, "NO_PATH"),
            (self.scope, baseline, ALL_GRANTS - {"finance.hrp", "finance.ledger"}, "DENIED"),
            ({**self.scope, "Org": "Emergency"}, baseline, ALL_GRANTS, "MISSING"),
            ({**self.scope, "Org": "Laboratory"}, baseline, ALL_GRANTS, "SOURCE_CONFLICT"),
            (self.scope, replace(baseline, rows=rows), ALL_GRANTS, "EXECUTION_FAILED"),
        )
        for scope, feeds, grants, status in cases:
            with self.subTest(status=status):
                values = observations(scope, feeds, grants)
                self.assertEqual((values["revenue"].amount, values["revenue"].status), (None, status))
                self.assertEqual(values["charge"].status, "OK")
                resolver, _ = planning_context(scope, feeds, grants)
                self.assertEqual(resolver.resolve("Revenue", scope=scope).status, "UNSAT")

    def test_billing_budget_and_scope_are_enforced_at_their_own_boundaries(self):
        feeds = fixture()
        no_expense = replace(feeds, rows={k: v for k, v in feeds.rows.items() if k != ("expense", DEFAULT)})
        resolver, values = planning_context(self.scope, no_expense, ALL_GRANTS)
        self.assertEqual(values["budget"].amount, Decimal("760.00"))
        self.assertEqual(resolver.resolve("Surplus", scope=self.scope).status, "UNSAT")
        self.assertEqual(resolver.resolve("HISCharge", scope=self.scope).status, "UNSAT")
        bill_scope = {**self.scope, "Basis": "Billing"}
        self.assertEqual(resolver.resolve("Revenue", scope=bill_scope).status, "UNSAT")
        self.assertEqual(resolver.resolve("HISCharge", scope=bill_scope).execution.result.payload, Decimal("1500.00"))
        with self.assertRaisesRegex(RuntimeErrorANCL, "outside the admitted scope"):
            resolver.resolve("Revenue", scope=previous_scope(self.scope))

    def test_each_period_gets_its_own_admitted_source(self):
        feeds = fixture()
        current = observations(self.scope, feeds, ALL_GRANTS)
        prior = observations(previous_scope(self.scope), feeds, ALL_GRANTS)
        self.assertEqual((current["revenue"].sources, prior["revenue"].sources), (("hrp",), ("ledger",)))
        absent = observations({**self.scope, "Currency": "USD"}, feeds, ALL_GRANTS)
        self.assertTrue(all(value.status == "MISSING" for value in absent.values()))
