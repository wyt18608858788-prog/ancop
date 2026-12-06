import subprocess
import sys
import unittest
from dataclasses import replace
from decimal import Decimal, localcontext

from ancl.semantics import CompileError, Value
from ancl.syntax import parse
from experiments.semantic_finance.host import finance_resolver
from experiments.standard_tools.data import DEFAULT, DIMENSIONS, change_amount, direction, fixture, period_scopes
from experiments.standard_tools.registration import extend


class StandardToolsTests(unittest.TestCase):
    scope = dict(zip(DIMENSIONS, DEFAULT))

    def test_year_over_year_scope_and_decoys(self):
        current, prior = period_scopes({**self.scope, "Currency": "USD"})
        self.assertEqual(current, ("Cardiology", "M2026_01", "Accrual", "USD"))
        self.assertEqual(prior, ("Cardiology", "M2025_01", "Accrual", "USD"))
        for change in ({"ComparisonPeriod": "M2025_02"}, {"ComparisonPeriod": "M2026_01"},
                       {"ComparisonPeriod": "M2024_01"}, {"CurrentPeriod": "M2026_13"},
                       {"Org": []}, {"Basis": "Budget"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                period_scopes({**self.scope, **change})

    def test_difference_of_signed_surpluses_is_exact_at_both_limits(self):
        max_surplus = Decimal("9" * 36 + ".99")
        min_surplus = max_surplus.copy_negate()
        max_change = Decimal("1" + "9" * 36 + ".98")
        with localcontext() as context:
            context.prec = 6
            up, down = change_amount(max_surplus, min_surplus), change_amount(min_surplus, max_surplus)
            same = change_amount(Decimal("-100.00"), Decimal("-100.00"))
        self.assertEqual((up, down, same), (max_change, max_change.copy_negate(), Decimal("0.00")))
        self.assertEqual(tuple(map(direction, (up, down, same))), ("增加", "减少", "持平"))
        with self.assertRaisesRegex(ValueError, "invalid finance amount"):
            change_amount(max_change, Decimal(0))

    def test_cross_catalog_callback_has_distinct_bound_surpluses(self):
        existing = finance_resolver(fixture())
        extension = parse("""
            type Window<Org,CurrentPeriod,ComparisonPeriod,Basis,Currency>: text;
            capability WindowSummary<O,N,P,C>@1 {
                input { current: Surplus<$O,$N,Accrual,$C>; prior: Surplus<$O,$P,Accrual,$C>; }
                output result: Window<$O,$N,$P,Accrual,$C>;
                effect: pure;
            }
            implement WindowSummary@1 = study.window;
        """)

        def summary(inputs, p):
            self.assertEqual(inputs["current"].attrs[1], p["N"])
            self.assertEqual(inputs["prior"].attrs[1], p["P"])
            return Value("Window", (p["O"], p["N"], p["P"], "Accrual", p["C"]),
                         f"{inputs['current'].payload}/{inputs['prior'].payload}")

        augmented = extend(existing, "study", extension, {"study.window": summary})
        result = augmented.resolve("Window", scope=self.scope)
        self.assertEqual(result.execution.result.payload, "300.00/200.00")
        self.assertEqual(result.execution.whole_verification, "UNVERIFIED")
        self.assertEqual(augmented.grants, existing.grants)
        self.assertEqual(augmented.allow, existing.allow)
        self.assertNotIn("study.window", existing.host.implementations)
        denied = replace(augmented, grants=frozenset({"finance.reference"}))
        self.assertEqual(denied.resolve("Window", scope=self.scope).status, "UNSAT")

    def test_extension_rejects_authority_and_binding_collisions(self):
        existing = finance_resolver(fixture())
        for rule, name, rejection in (
            ("effect: read; permission: finance.ledger;", "trial.bound", "pure contract"),
            ("effect: pure;", "alpha.revenue", "already registered"),
        ):
            catalog = parse(f"""type NewType: decimal;
                capability Produce@1 {{ input {{}} output result: NewType; {rule} }}
                implement Produce@1 = {name};""")
            with self.subTest(rule=rule), self.assertRaisesRegex(CompileError, rejection):
                extend(existing, "trial", catalog, {name: lambda *_: None})

    def test_both_sealed_submissions_run_from_the_experiment_entry_point(self):
        command = [sys.executable, "-X", "utf8", "-B", "-m", "experiments.standard_tools"]
        for arm in ("A", "B"):
            with self.subTest(arm=arm):
                standard = subprocess.check_output([*command, arm, "standard"], encoding="utf-8", timeout=20)
                self.assertIn("Decimal('100.00'), '增加'", standard)
                report = subprocess.check_output([*command, arm, "report"], encoding="utf-8", timeout=20)
                fields = dict(line.split(": ", 1) for line in report.splitlines())
                self.assertEqual((fields["结余变化"], fields["收入变化"], fields["费用变化"]),
                                 ("100.00", "50.00", "-50.00"))
                self.assertEqual(fields["对比期"], "M2025_01")
                self.assertEqual(fields["结余方向"], "增加")
