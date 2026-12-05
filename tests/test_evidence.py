import unittest
from dataclasses import replace
from decimal import Decimal

from ancl.core import RuntimeErrorANCL, Value, compile_goal, run
from ancl.demo import DEMO_GRANTS, demo
from ancl.reference import PRIMARY, quarterly_report
from ancl.syntax import parse
from test_prototype import FINANCE


class EvidenceTests(unittest.TestCase):
    def execution(self, source=FINANCE, *, host=None, facts=None):
        host = demo() if host is None else host
        plan = compile_goal(parse(source), host, DEMO_GRANTS)
        return run(plan, host, DEMO_GRANTS, facts=facts)

    def test_unknown_required_input_remains_unknown_with_known_sibling(self):
        attrs = ("H1", "Q1", "Accrual", "CNY")
        for name, kind, payload in (("expense", "Expense", "950"), ("revenue", "Revenue", "1250")):
            with self.subTest(name=name):
                facts = {name: Value(kind, attrs, Decimal(payload))}
                declaration = f"given {name}: {kind}<H1,Q1,Accrual,CNY>;"
                execution = self.execution(FINANCE.replace("use finance;", "use finance;" + declaration), facts=facts)
                self.assertEqual(execution.verification, "UNVERIFIED")
                self.assertIn("surplus=300.00", execution.result.payload)

    def test_distinct_source_labels_may_share_the_same_root(self):
        host = demo()
        archive = replace(host.implementations["archive.close"], source="archive-alias")
        host = replace(host, implementations={**host.implementations, archive.id: archive},
                       source_origins={**host.source_origins, "archive-alias": host.source_origins["alpha-ledger"]})
        self.assertEqual(self.execution(host=host).verification, "UNVERIFIED")

    def test_unrelated_input_cannot_verify_echo_of_reference(self):
        host = demo(fault="reference")
        program = host.catalogs["finance"]
        impl = host.implementations["finance.reconcile"]
        contract = replace(impl.contract, verifies=tuple(c for c in impl.contract.verifies if c.operation == "equal"))
        impl = replace(impl, contract=contract, call=lambda inputs, _: replace(
            inputs["reference"], type_name="CheckedSurplus"))
        program = replace(program, capabilities=tuple(
            contract if cap.key == contract.key else cap for cap in program.capabilities))
        host = replace(host, catalogs={**host.catalogs, "finance": program},
                       implementations={**host.implementations, impl.id: impl})
        execution = self.execution(host=host)
        self.assertIn("surplus=301.00", execution.result.payload)
        self.assertEqual(execution.verification, "UNVERIFIED")

    def test_report_projection_is_checked_against_actual_text(self):
        host = demo()
        impl = host.implementations["finance.format"]
        wrong = replace(impl, call=lambda ins, _: replace(
            impl.call(ins, {}), payload="H1 Q1 Accrual CNY surplus=301.00"))
        host = replace(host, implementations={**host.implementations, wrong.id: wrong})
        execution = self.execution(host=host)
        self.assertEqual(execution.verification, "UNVERIFIED")
        self.assertEqual(execution.trace[-2]["verification_checks"], ["VERIFIED"])

    def test_report_retains_numeric_assertion_with_checked_projection(self):
        execution = self.execution()
        self.assertEqual(execution.verification, "VERIFIED")
        assertion, = [item for item in execution.evidence if item.kind == "reconciliation"]
        self.assertEqual(assertion.amount, Decimal("300.00"))
        self.assertEqual(assertion.scope, ("H1", "Q1", "Accrual", "CNY"))
        self.assertEqual(assertion.subject, "step:5")
        self.assertIsNotNone(assertion.projected_to)

    def test_reference_requires_known_source_and_rejects_mismatch(self):
        for label in (None, "undocumented", "closed-period-book"):
            with self.subTest(label=label):
                _, status = quarterly_report(provider=replace(PRIMARY, source=label))
                self.assertEqual(status, "UNVERIFIED")
        with self.assertRaisesRegex(RuntimeErrorANCL, "verification"):
            self.execution(host=demo(fault="reference"))
