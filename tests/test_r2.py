import unittest
from dataclasses import replace
from decimal import Decimal
from unittest.mock import patch

from ancl.core import Host, Implementation, Search, SearchLimits, compile_goal, run, solve_goal
from ancl.evidence import EvidenceMapping, FieldProjection
from ancl.ir import Edge, Step, contract_digest, established_checks, obligations
from ancl.syntax import Binding
from experiments.oracle import Rule, Shape
from experiments.planning import Case, _adapter, _source, compare
from experiments.r2 import measure
from test_r1 import GRANTS, report_fixture


class EvidenceIdentityR2Tests(unittest.TestCase):
    def test_same_text_cross_type_without_field_correspondence(self):
        program, host, facts = report_fixture("unknown", goal="Copy", copied=True)
        mappings = {key: value for key, value in host.evidence_mappings.items() if key != "fixture.copy"}
        host = replace(host, evidence_mappings=mappings)
        result = run(compile_goal(program, host, GRANTS), host, GRANTS, facts=facts)
        rendered = next(row for row in result.trace if row["implementation"] == "fixture.render")
        self.assertEqual(rendered["verification_checks"], ["VERIFIED"])
        self.assertEqual(result.result.payload, "total=5|note=audited")
        self.assertEqual(result.verification_scope, "none")
        self.assertFalse(any(item.kind == "reconciliation" for item in result.evidence))

    def test_legacy_label_does_not_establish_field_identity(self):
        program, host, facts = report_fixture("unknown", goal="Report", projection=False)
        for projection in (("amount", lambda x, y: True),
                           FieldProjection("amount", "total", lambda x, y: True)):
            with self.subTest(projection=type(projection).__name__):
                legacy = replace(host, projections={"fixture.render": projection})
                result = run(compile_goal(program, legacy, GRANTS), legacy, GRANTS, facts=facts)
                self.assertEqual(result.verification, "UNVERIFIED")

    def test_host_validator_error_does_not_verify(self):
        program, host, facts = report_fixture("unknown", goal="Report")
        original = host.evidence_mappings["fixture.render"][0]

        def missing_field(*_):
            raise IndexError("missing amount field")

        for legacy in (False, True):
            with self.subTest(legacy=legacy):
                tested = replace(host, projections={"fixture.render": FieldProjection(
                    "amount", "total", missing_field)} if legacy else {},
                    evidence_mappings={**host.evidence_mappings, "fixture.render": () if legacy else (
                        replace(original, read_target=missing_field),)})
                result = run(compile_goal(program, tested, GRANTS), tested, GRANTS, facts=facts)
                self.assertEqual(result.verification, "UNVERIFIED")
                check, = [item for item in result.trace[-1]["evidence"] if item.kind == "projection"]
                self.assertIn("IndexError", check.limitations[0])

    def test_equal_text_and_independent_roots_need_whole_correspondence(self):
        program, host, facts = report_fixture("distinct")
        mappings = dict(host.evidence_mappings)
        mappings["fixture.compare"] = tuple(item for item in mappings["fixture.compare"]
                                            if item.target.field is not None)
        host = replace(host, evidence_mappings=mappings)
        result = run(compile_goal(program, host, GRANTS), host, GRANTS, facts=facts)
        self.assertEqual((result.verification_scope, result.whole_verification), ("whole", "UNVERIFIED"))
        whole = next(item for item in result.evidence if item.kind == "reconciliation"
                     and item.applies_to.boundary == "whole")
        self.assertEqual(whole.asserted_value.payload, "total=5|note=audited")
        self.assertIn("whole-value semantic correspondence is missing", whole.limitations)
        field = next(item for item in result.evidence if item.kind == "reconciliation"
                     and item.applies_to.boundary == "field")
        self.assertEqual(field.conclusion, "VERIFIED")

    def test_same_nominal_copy_checks_representation_and_actual_selected_adapter(self):
        program, host, facts = report_fixture("unknown", goal="Report")
        original = host.implementations["fixture.copy"]
        contract = replace(original.contract, output=replace(original.contract.output,
                           type=replace(original.contract.output.type, name="Report")))
        good = replace(original, contract=contract, call=lambda inputs, _: inputs["report"])
        alternate = replace(good, id="fixture.copy_other_layout")
        program = replace(program,
                          capabilities=tuple(contract if c.key == contract.key else c for c in program.capabilities),
                          bindings=(*program.bindings, Binding("CopyReport", 1, alternate.id)))
        identity = host.representations["fixture.render"]
        other = replace(identity, version=2)
        host = replace(host, implementations={**host.implementations, good.id: good, alternate.id: alternate},
                       representations={**host.representations, good.id: identity, alternate.id: other},
                       evidence_mappings={key: value for key, value in host.evidence_mappings.items()
                                          if key != good.id})
        root = compile_goal(program, host, GRANTS)
        node = Step(f"step:{len(root.steps) + 1}", contract, contract_digest(contract), good.id,
                    (alternate.id,), (Edge("report", root.result, root.goal.output),), root.goal.output, ())
        steps = (*root.steps, node)
        plan = replace(root, steps=steps, result=node.id, established=established_checks(root.goal, steps),
                       checks=obligations(root.goal, root.facts, steps, node.id))
        same = run(plan, host, GRANTS, facts=facts)
        self.assertEqual(same.verification_scope, "fields")
        assertion, = [item for item in same.evidence if item.kind == "reconciliation"]
        self.assertEqual(assertion.applies_to.identity.whole(), identity)
        self.assertEqual(assertion.applies_to.field_value, Decimal(5))
        self.assertEqual(len(assertion.transfers), 2)

        different = run(plan, host, GRANTS, facts=facts, replacements={node.id: alternate.id})
        self.assertEqual(different.result, same.result)
        self.assertEqual(different.verification_scope, "none")
        self.assertEqual(different.whole_verification, "UNVERIFIED")

        def read_total(value):
            return Decimal(value.payload.split("|")[0].removeprefix("total="))

        old_field = replace(identity, field="total")
        new_field = replace(other, field="closing-total")
        mapped = replace(host, evidence_mappings={**host.evidence_mappings, alternate.id: (
            EvidenceMapping("report", old_field, new_field, read_total, read_total),)})
        explicit = run(plan, mapped, GRANTS, facts=facts, replacements={node.id: alternate.id})
        assertion, = [item for item in explicit.evidence if item.kind == "reconciliation"]
        self.assertEqual(assertion.applies_to.identity, new_field)
        self.assertEqual(assertion.transfers[-1].source.identity, old_field)
        self.assertEqual(assertion.asserted_value.type_name, "Checked")

        differently_interpreted = replace(mapped, evidence_mappings={**mapped.evidence_mappings, alternate.id: (
            EvidenceMapping("report", old_field, new_field, read_total,
                            lambda value: read_total(value).scaleb(-2)),)})
        rejected = run(plan, differently_interpreted, GRANTS, facts=facts, replacements={node.id: alternate.id})
        self.assertEqual(rejected.result, same.result)
        self.assertEqual(rejected.verification_scope, "none")


class JointBindingR2Tests(unittest.TestCase):
    def test_joint_binding_permutations_within_default_budget(self):
        result = measure()
        self.assertEqual(result["counts"], {"SAT": 40})


    def test_joint_oracle_reuse_distinct_facts_and_independent_read_occurrences(self):
        result = Shape("Result")
        left, right = Shape("B", ("L", "P")), Shape("B", ("R", "P"))
        dynamic = Shape("B", ("?", "?"))
        symbolic = Shape("B", ("$X", "$Y"))
        consume = Rule("Consume", (left, right), result)
        for case, status in (
            (Case("one-conflicting-fact", ((dynamic, left),), (consume,), result, proof_height=1), "UNSAT"),
            (Case("one-fact-two-compatible-ports", ((dynamic, left),),
                  (Rule("Consume", (left, left), result),), result, result_amount=14, proof_height=1), "SAT"),
            (Case("two-distinct-facts", ((dynamic, left), (dynamic, right)), (consume,), result,
                  result_amount=14, proof_height=1), "SAT"),
            (Case("two-independent-reads", (), (consume, Rule("Observe", (), symbolic, "read", "fixture.use")),
                  result, ("pure", "read"), frozenset({"fixture.use"}), result_amount=2, reads=2,
                  proof_height=2), "SAT"),
            (Case("shared-second-coordinate", ((dynamic, left), (dynamic, right)),
                  (Rule("Consume", (Shape("B", ("L", "$Y")), Shape("B", ("R", "$Y"))), result),),
                  result, result_amount=14, proof_height=1), "SAT"),
            (Case("conflicting-second-coordinate", ((left, left), (Shape("B", ("R", "Q")), Shape("B", ("R", "Q")))),
                  (Rule("Consume", (Shape("B", ("L", "$Y")), Shape("B", ("R", "$Y"))), result),),
                  result, proof_height=1), "UNSAT"),
        ):
            with self.subTest(case=case.name):
                self.assertEqual(compare(case)[0], status)

    def test_joint_failure_with_deeper_support_is_a_cutoff(self):
        result, left, right, dynamic = Shape("Result"), Shape("B", ("L",)), Shape("B", ("R",)), Shape("B", ("?",))
        rules = Rule("Consume", (left, right), result), Rule("MakeRight", (), right)
        case = Case("deeper-alternative", ((dynamic, left),), rules, result, result_amount=8, proof_height=2)
        self.assertEqual(compare(case)[0], "SAT")
        program = _source(case)
        calls = []
        host = Host({}, {f"fixture.{rule.name}_0": Implementation(
            f"fixture.{rule.name}_0", cap, _adapter(rule, f"fixture.{rule.name}_0", calls))
            for rule, cap in zip(case.rules, program.capabilities)})
        outcome = solve_goal(program, host, frozenset(), limits=SearchLimits(max_depth=1))
        self.assertEqual(outcome.status, "UNKNOWN")
        self.assertEqual(calls, [])


    def test_joint_constraint_requires_more_than_pairwise_witnesses(self):
        result = Shape("Result")
        shapes = tuple(Shape("B", (scope,)) for scope in ("L", "M", "R"))
        unknown = Shape("B", ("?",))
        rule = Rule("Consume", shapes, result)
        for count, expected in ((2, "UNSAT"), (3, "SAT")):
            with self.subTest(facts=count):
                case = Case("three-scopes", tuple((unknown, actual) for actual in shapes[:count]), (rule,),
                            result, result_amount=21, proof_height=1)
                self.assertEqual(compare(case)[0], expected)

    def test_exhausted_local_lookahead_falls_back_to_real_search(self):
        result = Shape("Result")
        gate = Shape("B", ("L",))
        unknown = Shape("B", ("?",))
        case = Case("lookahead-fallback", ((unknown, gate),), (Rule("Consume", (gate, gate), result),),
                    result, result_amount=14, proof_height=1)
        with patch.object(Search, "JOINT_PROBE_LIMIT", 1):
            self.assertEqual(compare(case)[0], "SAT")
