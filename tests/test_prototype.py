import unittest
from dataclasses import replace
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys

from ancl.core import CompileError, Host, Implementation, RuntimeErrorANCL, Value, compile_goal, run
from ancl.demo import demo, FINANCE_GRANTS
from ancl.reference import (PRIMARY, SECONDARY, ReferenceError, available_stock,
                            budget_spend, quarterly_report)
from ancl.syntax import SyntaxErrorANCL, parse


FINANCE = """
use finance;
goal Quarterly {
    output: Report<H1,Q1,Accrual,CNY>;
    allow: pure, read;
    resolve: registry;
    compose: auto;
}
"""


class PrototypeTests(unittest.TestCase):
    def plan(self, source=FINANCE, grants=FINANCE_GRANTS):
        return compile_goal(parse(source), demo(), grants)

    def test_finance_and_substitution(self):
        plan = self.plan()
        host = demo()
        base = run(plan, host, FINANCE_GRANTS)
        node = next(step for step in plan.steps if step.contract.name == "ReadExpense")
        alt = run(plan, host, FINANCE_GRANTS, replacements={node.id: "beta.expense"})
        self.assertEqual(base.result, alt.result)
        self.assertEqual(base.verification, "VERIFIED")
        self.assertIn("surplus=300.00", base.result.payload)
        self.assertIn("beta.expense", [entry["implementation"] for entry in alt.trace])

    def test_four_static_attribute_mismatches(self):
        attrs = ["H1", "Q1", "Accrual", "CNY"]
        for index, invalid in enumerate(["H2", "Q2", "Cash", "USD"]):
            with self.subTest(attribute=index):
                bad = attrs.copy()
                bad[index] = invalid
                with self.assertRaisesRegex(CompileError, "attribute|type"):
                    self.plan(self.fact_program(",".join(bad)))

    def fact_program(self, expense):
        return f"""
        use finance;
        given rev: Revenue<H1,Q1,Accrual,CNY>;
        given exp: Expense<{expense}>;
        goal Compute {{
            output: Surplus<H1,Q1,Accrual,CNY>;
            allow: pure;
            resolve: registry;
            compose: auto;
        }}
        """

    def test_dynamic_attributes_and_unverified(self):
        plan = self.plan(self.fact_program("?,Q1,Accrual,CNY"))
        self.assertTrue(plan.steps[-1].pending)
        facts = {
            "rev": Value("Revenue", ("H1", "Q1", "Accrual", "CNY"), Decimal("12")),
            "exp": Value("Expense", ("H1", "Q1", "Accrual", "CNY"), Decimal("2")),
        }
        result = run(plan, demo(), FINANCE_GRANTS, facts=facts)
        self.assertEqual(result.result.payload, Decimal("10"))
        self.assertEqual(result.verification, "UNVERIFIED")
        facts["exp"] = replace(facts["exp"], attrs=("H2", "Q1", "Accrual", "CNY"))
        with self.assertRaisesRegex(RuntimeErrorANCL, "attribute"):
            run(plan, demo(), FINANCE_GRANTS, facts=facts)

    def test_asset_domain(self):
        source = """
        use assets;
        goal Stock {
            output: Available<Depot1,Gloves>;
            allow: pure, read;
            resolve: registry;
            compose: auto;
        }
        """
        plan = self.plan(source, frozenset({"assets.read"}))
        self.assertEqual(run(plan, demo(), frozenset({"assets.read"})).result.payload, Decimal(32))

    def test_permission_and_effect(self):
        with self.assertRaisesRegex(CompileError, "permission"):
            self.plan(grants=frozenset())
        with self.assertRaisesRegex(CompileError, "effect"):
            self.plan(FINANCE.replace("pure, read", "pure"))
        with self.assertRaisesRegex(RuntimeErrorANCL, "permission"):
            run(self.plan(), demo(), frozenset())

    def test_bad_verification_and_type(self):
        for fault, pattern in [("reference", "verification"), ("metadata", "attribute")]:
            with self.subTest(fault=fault), self.assertRaisesRegex(RuntimeErrorANCL, pattern):
                run(self.plan(), demo(fault=fault), FINANCE_GRANTS)

    def test_reconciliation_cannot_overwrite_calculated_result(self):
        host = demo(fault="reference")
        provider = host.implementations["finance.reconcile"]
        overwritten = replace(provider, call=lambda inputs, _: replace(
            inputs["reference"], type_name="CheckedSurplus"))
        host = replace(host, implementations={**host.implementations, provider.id: overwritten})
        with self.assertRaisesRegex(RuntimeErrorANCL, "verification unchanged"):
            run(self.plan(), host, FINANCE_GRANTS)

    def test_negative_and_replace_contract(self):
        with self.assertRaisesRegex(RuntimeErrorANCL, "require"):
            run(self.plan(), demo(fault="negative"), FINANCE_GRANTS)
        node = next(step for step in self.plan().steps if step.contract.name == "ReadExpense")
        with self.assertRaisesRegex(RuntimeErrorANCL, "equivalent"):
            run(self.plan(), demo(), FINANCE_GRANTS, replacements={node.id: "alpha.revenue"})

    def test_missing_and_parse_failure(self):
        with self.assertRaisesRegex(CompileError, "no producer"):
            self.plan(FINANCE.replace("use finance;", "type Report<Org,Period,Basis,Currency>: text;"))
        with self.assertRaises(SyntaxErrorANCL):
            parse(FINANCE.replace("compose: auto;", "compose auto;"))

    def test_registry_resolution_when_provider_is_unavailable(self):
        compiled = self.plan()
        expense = next(step for step in compiled.steps if step.contract.name == "ReadExpense")
        host = demo()
        without_primary = replace(host, implementations={
            key: impl for key, impl in host.implementations.items() if key != "alpha.expense"
        })
        alternative = compile_goal(parse(FINANCE), without_primary, FINANCE_GRANTS)
        replacement = next(step for step in alternative.steps if step.contract.name == "ReadExpense")
        self.assertEqual(replacement.implementation, "beta.expense")
        result = run(compiled, without_primary, FINANCE_GRANTS,
                     replacements={expense.id: "beta.expense"})
        self.assertEqual(result.verification, "VERIFIED")
        without_either = replace(without_primary, implementations={
            key: impl for key, impl in without_primary.implementations.items() if key != "beta.expense"
        })
        with self.assertRaisesRegex(CompileError, "missing implementation"):
            compile_goal(parse(FINANCE), without_either, FINANCE_GRANTS)

    def test_independence_is_distinct_from_value_equality(self):
        host = demo()
        same_source = replace(host.implementations["archive.close"], source="alpha-ledger")
        host = replace(host, implementations={**host.implementations, "archive.close": same_source})
        outcome = run(self.plan(), host, FINANCE_GRANTS)
        self.assertEqual(outcome.verification, "UNVERIFIED")
        self.assertIn("surplus=300.00", outcome.result.payload)

    def test_static_require_and_hard_effect_ceiling(self):
        assets = read_example("assets.ancl")
        with self.assertRaisesRegex(CompileError, "Depot2 != Depot1"):
            self.plan(assets.replace("Depot1", "Depot2"), frozenset({"assets.read"}))
        with self.assertRaisesRegex(CompileError, "effect external"):
            self.plan(read_example("rejected.ancl"), FINANCE_GRANTS | {"finance.publish"})

    def test_malformed_predicate_is_rejected_semantically(self):
        inline = """
        type Left<Scope>: decimal;
        capability Bad<S>@1 {
            input {}
            output result: Left<$S>;
            effect: pure;
            require attribute_eq(A);
        }
        goal Test { output: Left<A>; allow: pure; resolve: registry; compose: auto; }
        """
        with self.assertRaisesRegex(CompileError, "invalid requirement"):
            self.plan(inline)

    def test_python_reference_parity(self):
        result = run(self.plan(), demo(), FINANCE_GRANTS)
        for provider in (PRIMARY, SECONDARY):
            self.assertEqual(quarterly_report(provider=provider), (result.result, result.verification))
        grants = FINANCE_GRANTS | {"assets.read"}
        for name, reference in (("budget.ancl", budget_spend), ("assets.ancl", available_stock)):
            with self.subTest(example=name):
                execution = run(self.plan(read_example(name), grants), demo(), grants)
                self.assertEqual(reference(grants=grants), (execution.result, execution.verification))
        with self.assertRaisesRegex(ReferenceError, "verification"):
            quarterly_report(closed_amount=Decimal("301"))
        with self.assertRaisesRegex(ReferenceError, "permission"):
            quarterly_report(grants=frozenset())
        for index, wrong in enumerate(("H2", "Q2", "Budget", "USD")):
            def bad_provider(scope, index=index, wrong=wrong):
                attrs = list(scope)
                attrs[index] = wrong
                return replace(PRIMARY.read(scope), attrs=tuple(attrs))
            with self.subTest(index=index), self.assertRaisesRegex(ReferenceError, "scope"):
                quarterly_report(provider=replace(PRIMARY, read=bad_provider))


ROOT = Path(__file__).resolve().parents[1]


def read_example(name):
    return (ROOT / "examples" / name).read_text(encoding="utf-8")


COMPOSITION = """
type Left<Scope>: decimal;
type Right<Scope>: decimal;
type Total: decimal;
capability Combine<S>@1 {
    input { left: Left<$S>; right: Right<$S>; }
    output result: Total;
    effect: pure;
}
implement Combine@1 = scope.combine;
goal Join {
    output: Total;
    allow: pure;
    resolve: registry;
    compose: auto;
}
"""


class GenericCompilerTests(unittest.TestCase):
    def compile(self, givens, source=COMPOSITION):
        program = parse(source + givens)
        impl = Implementation("scope.combine", program.capabilities[0],
                              lambda ins, _: Value("Total", (), sum(v.payload for v in ins.values())))
        host = Host({}, {impl.id: impl})
        return compile_goal(program, host, frozenset()), host

    def test_search_backtracks_earlier_input(self):
        plan, host = self.compile("given first: Left<A>; given second: Left<B>; given right: Right<B>;")
        self.assertEqual(plan.steps[0].inputs[0].source, "given:second")
        facts = {"second": Value("Left", ("B",), Decimal(20)),
                 "right": Value("Right", ("B",), Decimal(3))}
        self.assertEqual(run(plan, host, frozenset(), facts=facts).result.payload, Decimal(23))

    def test_runtime_binds_shared_unknown(self):
        plan, host = self.compile("given left: Left<?>; given right: Right<?>;")
        left, right = plan.steps[0].inputs
        self.assertTrue(left.expected.attrs[0].startswith("?"))
        self.assertEqual(left.expected.attrs, right.expected.attrs)
        facts = {"left": Value("Left", ("A",), Decimal(20)),
                 "right": Value("Right", ("B",), Decimal(3))}
        with self.assertRaisesRegex(RuntimeErrorANCL, "attribute Scope"):
            run(plan, host, frozenset(), facts=facts)
        facts["right"] = replace(facts["right"], attrs=("A",))
        self.assertEqual(run(plan, host, frozenset(), facts=facts).result.payload, Decimal(23))

    def test_semantic_checks_do_not_let_source_relabel_adapter(self):
        host = demo()
        catalog = host.catalogs["finance"]
        first = replace(catalog.capabilities[0], permission="finance.fake")
        hostile = replace(catalog, capabilities=(first, *catalog.capabilities[1:]))
        with self.assertRaisesRegex(CompileError, "no equivalent host contract"):
            compile_goal(parse(FINANCE), replace(host, catalogs={**host.catalogs, "finance": hostile}),
                         FINANCE_GRANTS | {"finance.fake"})

    def test_semantic_checks_protect_nominal_host_type(self):
        source = FINANCE.replace("use finance;", "type Report<Org,Period,Currency,Basis>: text;")
        with self.assertRaisesRegex(CompileError, "cannot redefine a host type"):
            compile_goal(parse(source), demo(), FINANCE_GRANTS)

    def test_read_needs_bound_scope_before_call(self):
        source = COMPOSITION.replace("allow: pure;", "allow: pure, read;") + """
        capability ReadLeft<S>@1 {
            input {}
            output result: Left<$S>;
            effect: read;
            permission: scope.read;
        }
        implement ReadLeft@1 = scope.read;
        given right: Right<?>;
        """
        program = parse(source)
        combine, read = program.capabilities
        host = Host({}, {
            "scope.combine": Implementation("scope.combine", combine, lambda *_: None),
            "scope.read": Implementation("scope.read", read, lambda *_: None, "fixture"),
        })
        with self.assertRaisesRegex(CompileError, r"ReadLeft: parameter \$S unavailable"):
            compile_goal(program, host, frozenset({"scope.read"}))
        # Knowledge from a later input can still ground an earlier branch statically.
        plan = compile_goal(parse(source.replace("Right<?>", "Right<B>")),
                            host, frozenset({"scope.read"}))
        self.assertEqual(dict(plan.steps[0].parameters), {"S": "B"})

    def test_cycle_reports_cause(self):
        source = """
        type A: decimal;
        capability Loop@1 {
            input { a: A; }
            output result: A;
            effect: pure;
        }
        implement Loop@1 = scope.loop;
        goal Cycle { output: A; allow: pure; resolve: registry; compose: auto; }
        """
        program = parse(source)
        impl = Implementation("scope.loop", program.capabilities[0], lambda ins, _: ins["a"])
        with self.assertRaisesRegex(CompileError, "dependency cycle"):
            compile_goal(program, Host({}, {impl.id: impl}), frozenset())

    def test_cli_executes_real_source(self):
        def command(*args):
            return subprocess.run([sys.executable, "-B", "-m", "ancl", *args], cwd=ROOT,
                                  text=True, capture_output=True, timeout=10)

        checked = command("check", "examples/finance.ancl")
        plan = command("compile", "examples/finance.ancl")
        answer = command("run", "examples/budget.ancl")
        denied = command("check", "examples/rejected.ancl")
        bad = command("run", "examples/finance.ancl", "--fault", "reference")
        self.assertEqual([r.returncode for r in (checked, plan, answer, denied, bad)], [0, 0, 0, 2, 3])
        self.assertEqual(json.loads(checked.stdout)["status"], "CHECKED")
        self.assertEqual(json.loads(plan.stdout)["schema"], "ancl.plan.v0.2")
        self.assertEqual(json.loads(plan.stdout)["goal"]["schema"], "ancl.goal.v0.2")
        self.assertEqual(json.loads(answer.stdout)["result"]["payload"], "700.00")
        self.assertIn("effect external", denied.stderr)
        self.assertIn("verification", bad.stderr)
