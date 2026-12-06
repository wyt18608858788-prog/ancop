import unittest
from dataclasses import replace
from decimal import Decimal, localcontext
from unittest.mock import call, patch

from ancl.checker import check_plan
from ancl.core import SearchLimits, solve_goal
from ancl.demo import demo
from ancl.semantic import Resolver
from ancl.semantics import CompileError, Host, RuntimeErrorANCL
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


class CatalogTypeTests(unittest.TestCase):
    selected = parse("type Flag<Org, Period>: decimal;")
    source = parse("""use selected;
        given flag: Flag<North, Jan>;
        goal G { output: Flag<North, Jan>; allow: pure; resolve: registry; compose: auto; }""")

    def test_participating_host_conflicts_rejected_in_every_order_and_entry(self):
        plan = solve_goal(self.source, Host({"selected": self.selected}, {}), frozenset()).plan
        for definition in ("type Flag<Org, Period>: text;", "type Flag<Period, Org>: decimal;"):
            catalogs = (("selected", self.selected), ("other", parse(definition)))
            for order in (catalogs, catalogs[::-1]):
                host = Host(dict(order), {})
                with self.subTest(definition=definition, order=tuple(host.catalogs)):
                    with self.assertRaisesRegex(CompileError, "Flag: conflicting host type definitions"):
                        solve_goal(self.source, host, frozenset())
                    with self.assertRaisesRegex(CompileError, "Flag: conflicting host type definitions"):
                        Resolver(host, ("selected",), frozenset()).goal("Flag", scope={"Org": "North", "Period": "Jan"})
                    with self.assertRaisesRegex(RuntimeErrorANCL, "Flag: conflicting host type definitions"):
                        check_plan(plan, host, frozenset())

    def test_identical_declarations_and_unselected_conflicts(self):
        host = Host({"selected": self.selected,
                     "other": parse("type Flag<Org, Period>: decimal; type Unused: text;"),
                     "extra": parse("type Unused: decimal;")}, {})
        for catalogs in (host.catalogs, dict(reversed(tuple(host.catalogs.items())))):
            with self.subTest(order=tuple(catalogs)):
                current = replace(host, catalogs=catalogs)
                outcome = solve_goal(self.source, current, frozenset())
                self.assertEqual(outcome.status, "SAT")
                check_plan(outcome.plan, current, frozenset())
                expression = Resolver(current, ("selected",), frozenset()).goal(
                    "Flag", scope={"Period": "Jan", "Org": "North"})
                self.assertEqual(expression.goals[0].output, self.source.goals[0].output)
                reuse = replace(self.source, imports=(), types=self.selected.types)
                self.assertEqual(solve_goal(reuse, current, frozenset()).status, "SAT")
                redefined = replace(reuse, types=parse("type Flag<Org, Period>: text;").types)
                with self.assertRaisesRegex(CompileError, "cannot redefine a host type"):
                    solve_goal(redefined, current, frozenset())

    def test_duplicate_import_types_and_contracts_remain_errors(self):
        cap = parse("capability Get@1 { input {} output result: Flag<North, Jan>; effect: pure; }")
        host = Host({"selected": self.selected, "duplicate": self.selected, "empty": parse(""),
                     "cap_a": cap, "cap_b": cap}, {})
        for imports, diagnostic in ((('selected', 'empty', 'empty'), "duplicate import"),
                                    (('selected', 'duplicate'), "duplicate type"),
                                    (('selected', 'cap_a', 'cap_b'), "duplicate contract")):
            with self.subTest(imports=imports), self.assertRaisesRegex(CompileError, diagnostic):
                solve_goal(replace(self.source, imports=imports), host, frozenset())


class FinanceContractTests(unittest.TestCase):
    def test_amount_boundaries_and_representation_are_shared(self):
        maximum = "9" * 36 + ".99"
        feeds = fixture()
        cases = ((maximum, "0", maximum, maximum, "VERIFIED"),
                 ("0.00", maximum, "-" + maximum, "-" + maximum, "VERIFIED"),
                 (maximum, "0.01", None, "9" * 36 + ".98", "UNVERIFIED"),
                 ("1.00", "0.00", "1", "1.00", "UNVERIFIED"),
                 ("-0.00", "0.00", "0.00", "-0.00", "UNVERIFIED"))
        with localcontext() as context:
            context.prec = 6
            for revenue, expense, reference, amount, evidence in cases:
                inputs = replace(feeds, ledger={("Revenue", DEFAULT): revenue, ("Expense", DEFAULT): expense},
                                 archive={} if reference is None else {("Reference", DEFAULT): reference})
                for service in (monthly_python, monthly_ancop):
                    with self.subTest(revenue=revenue, reference=reference, service=service.__name__):
                        value, status = service(scope_of(), inputs)
                        self.assertEqual((value.as_tuple(), status), (Decimal(amount).as_tuple(), evidence))

    def test_invalid_amounts_rejected_at_both_business_entries(self):
        feeds = fixture()
        cases = {"Revenue": ("1" + "0" * 36, "-0.01", "1E+1", "0.001", "NaN"),
                 "Expense": ("-0.01", "-Infinity", "1.000", 2.0),
                 "Reference": ("Infinity", "-" + "1" + "0" * 36, "300.000", "bogus")}
        for kind, amounts in cases.items():
            for amount in amounts:
                ledger, archive = dict(feeds.ledger), dict(feeds.archive)
                (archive if kind == "Reference" else ledger)[kind, DEFAULT] = amount
                for service in (monthly_python, monthly_ancop):
                    with self.subTest(kind=kind, amount=amount, service=service.__name__), \
                            self.assertRaisesRegex(ValueError, rf"{kind}: invalid finance amount"):
                        service(scope_of(), replace(feeds, ledger=ledger, archive=archive))

    def test_catalog_reuse_reloads_definitions_and_keeps_fresh_bindings(self):
        from ancl import demo as demo_module
        from experiments.semantic_finance.host import finance_catalog

        finance_catalog.cache_clear()
        self.addCleanup(finance_catalog.cache_clear)
        original = demo_module.catalog("finance")
        updated = replace(original, types=(*original.types, *parse("type Gate: text;").types))
        feeds = fixture()
        other_feeds = replace(feeds, ledger={**feeds.ledger, ("Revenue", DEFAULT): "1100.00"}, archive={})
        with patch.object(demo_module, "catalog", side_effect=(original, updated)) as load:
            first, other = finance_resolver(feeds), finance_resolver(other_feeds)
            self.assertIs(first.host.catalogs["finance"], other.host.catalogs["finance"])
            self.assertIsNot(first.host.implementations, other.host.implementations)
            self.assertEqual(load.call_args_list, [call("finance")])
            self.assertEqual(other.resolve("Surplus", scope=scope_of()).execution.result.payload, Decimal("150.00"))
            self.assertEqual(first.resolve("CheckedSurplus", scope=scope_of()).execution.whole_verification, "VERIFIED")
            denied = replace(first, grants=frozenset({"finance.ledger"}))
            self.assertEqual(denied.resolve("CheckedSurplus", scope=scope_of()).status, "UNSAT")
            finance_catalog.cache_clear()
            reloaded = finance_resolver(other_feeds)
            self.assertEqual(load.call_args_list, [call("finance"), call("finance")])
        self.assertIs(first.host.catalogs["finance"], original)
        self.assertEqual(reloaded.resolve("Gate", scope={}).status, "UNSAT")
