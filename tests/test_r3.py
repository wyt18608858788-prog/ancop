"""R3 counterexamples and finite representation/evidence matrix."""
import json
import unittest
from dataclasses import replace
from decimal import Decimal, localcontext
from pathlib import Path
import subprocess
import sys

from ancl.__main__ import encode
from ancl.core import Implementation, RuntimeErrorANCL, Value, compile_goal, run
from ancl.evidence import (EvidenceMapping, EvidenceTarget, SemanticIdentity, scalar_representation_equal,
                           scalar_value_equal)
from ancl.ir import Edge, Step, contract_digest, established_checks, obligations
from ancl.reference import quarterly_report
from ancl.runtime import Record, applicable_assertions
from ancl.syntax import Binding
from test_semantic_core import fixture


GRANTS = frozenset({"fixture.read"})
SCOPE = ("Site",)


def comparison_fixture(primary, reference):
    program, host = fixture("""type Primary<S>: decimal; type Reference<S>: decimal;
        type Quote<S>: decimal;
        capability ReadPrimary@1 {
            input {} output out: Primary<Site>; effect: read; permission: fixture.read;
        }
        implement ReadPrimary@1 = quote.primary;
        capability ReadReference@1 {
            input {} output out: Reference<Site>; effect: read; permission: fixture.read;
        }
        implement ReadReference@1 = quote.reference;
        capability Compare@1 {
            input { main: Primary<Site>; ref: Reference<Site>; }
            output out: Quote<Site>; effect: pure;
            verify unchanged(out, main); verify equal(out, ref);
        }
        implement Compare@1 = quote.compare;
        goal G { output: Quote<Site>; allow: read, pure; resolve: registry; compose: auto; }
        """, {
            "quote.primary": lambda _, __: Value("Primary", SCOPE, Decimal(primary)),
            "quote.reference": lambda _, __: Value("Reference", SCOPE, Decimal(reference)),
            "quote.compare": lambda inputs, _: replace(inputs["main"], type_name="Quote"),
        }, origins={"quote.primary": frozenset({"main"}), "quote.reference": frozenset({"ref"})})
    quote = SemanticIdentity("Quote", "priced-quote")
    relations = (EvidenceMapping("main", SemanticIdentity.decimal("Primary"), quote),
                 EvidenceMapping("ref", SemanticIdentity.decimal("Reference"), quote))
    return program, replace(host, representations={"quote.compare": quote},
                            evidence_mappings={"quote.compare": relations})


def price_scale(value):
    return Decimal(-value.payload.as_tuple().exponent)


def copy_fixture(*, scale_field=True, price="5.00"):
    program, host = fixture("""type Source<S>: decimal; type Archive<S>: decimal;
        type Checked<S>: decimal; type Quote<S>: decimal;
        capability Observe@1 {
            input {} output out: Source<Site>; effect: read; permission: fixture.read;
        }
        implement Observe@1 = quote.primary;
        capability ArchiveRead@1 {
            input {} output out: Archive<Site>; effect: read; permission: fixture.read;
        }
        implement ArchiveRead@1 = quote.reference;
        capability Check@1 {
            input { main: Source<Site>; ref: Archive<Site>; } output out: Checked<Site>;
            effect: pure; verify unchanged(out, main); verify equal(out, ref);
        }
        implement Check@1 = quote.check;
        capability MakeQuote@1 {
            input { checked: Checked<Site>; } output out: Quote<Site>; effect: pure;
        }
        implement MakeQuote@1 = quote.make;
        capability Copy@1 {
            input { quote: Quote<Site>; } output out: Quote<Site>; effect: pure;
            verify unchanged(out, quote);
        }
        implement Copy@1 = quote.copy;
        goal G { output: Quote<Site>; allow: pure, read; resolve: registry; compose: auto; }
        """, {
            "quote.primary": lambda _, __: Value("Source", SCOPE, Decimal(2) if scale_field else Decimal(price)),
            "quote.reference": lambda _, __: Value("Archive", SCOPE, Decimal(2) if scale_field else Decimal(price)),
            "quote.check": lambda inputs, _: replace(inputs["main"], type_name="Checked"),
            "quote.make": lambda _, __: Value("Quote", SCOPE, Decimal(price)),
            "quote.copy": lambda inputs, _: inputs["quote"],
        }, origins={"quote.primary": frozenset({"main"}), "quote.reference": frozenset({"ref"})})
    original = host.implementations["quote.copy"]
    normalize = Implementation("quote.normalized", original.contract, lambda inputs, _: replace(
        inputs["quote"], payload=inputs["quote"].payload.normalize()))
    program = replace(program, bindings=(*program.bindings, Binding("Copy", 1, normalize.id)))
    quote = SemanticIdentity("Quote", "priced-quote")
    checked = SemanticIdentity.decimal("Checked")
    scale = replace(quote, field="scale")
    observed = replace(quote, field="observed-scale")
    make = (EvidenceMapping("checked", checked, scale, read_target=price_scale),
            EvidenceMapping("checked", checked, observed, read_target=price_scale)) if scale_field else (
        EvidenceMapping("checked", checked, quote),)
    host = replace(host, representations={name: quote for name in
                   ("quote.make", original.id, normalize.id)},
                   implementations={**host.implementations, normalize.id: normalize},
                   evidence_mappings={
                       "quote.check": (EvidenceMapping("main", SemanticIdentity.decimal("Source"), checked),
                                       EvidenceMapping("ref", SemanticIdentity.decimal("Archive"), checked)),
                       "quote.make": make,
                   })
    base = compile_goal(program, host, GRANTS)
    contract = original.contract
    step = Step(f"step:{len(base.steps) + 1}", contract, contract_digest(contract), original.id,
                (normalize.id,), (Edge("quote", base.result, base.goal.output),), base.goal.output, ())
    steps = (*base.steps, step)
    plan = replace(base, steps=steps, result=step.id, established=established_checks(base.goal, steps),
                   checks=obligations(base.goal, base.facts, steps, step.id))
    return plan, host, quote


def claims(result):
    return tuple(item for item in result.evidence if item.kind == "reconciliation")


class RepresentationR3Tests(unittest.TestCase):
    def test_independent_quote_requires_representation_equality(self):
        for left, right, verified in (
            ("5.00", "5", False), ("5.00", "5.00", True), ("5.00", "5.0", False),
            ("5E+1", "50", False), ("5E+1", "5E+1", True),
            ("-0.00", "0.00", False), ("-0.00", "-0.00", True),
            ("0E+3", "0", False), ("0E+3", "0E+3", True),
        ):
            with self.subTest(left=left, right=right):
                program, host = comparison_fixture(left, right)
                result = run(compile_goal(program, host, GRANTS), host, GRANTS)
                assertion, = claims(result)
                self.assertEqual(assertion.asserted_value.payload.as_tuple(), Decimal(left).as_tuple())
                self.assertEqual(assertion.applies_to.value.payload.as_tuple(), Decimal(left).as_tuple())
                self.assertEqual(result.whole_verification, "VERIFIED" if verified else "UNVERIFIED")
                self.assertEqual(len(assertion.basis_correspondences), 2 if verified else 1)

    def test_different_numeric_value_still_fails_contract(self):
        program, host = comparison_fixture("5.00", "4.99")
        with self.assertRaisesRegex(RuntimeErrorANCL, "equal"):
            run(compile_goal(program, host, GRANTS), host, GRANTS)

    def test_same_identity_copy_does_not_relabel_old_precision(self):
        for scale_field in (True, False):
            plan, host, _ = copy_fixture(scale_field=scale_field)
            preserved = run(plan, host, GRANTS)
            self.assertEqual(preserved.verification, "VERIFIED")
            self.assertEqual(preserved.result.payload.as_tuple(), Decimal("5.00").as_tuple())
            self.assertTrue(all(item.applies_to.record == plan.result for item in claims(preserved)))
            if scale_field:
                self.assertEqual({item.applies_to.field_value.as_tuple() for item in claims(preserved)},
                                 {Decimal(2).as_tuple()})
            normalized = run(plan, host, GRANTS, replacements={plan.result: "quote.normalized"})
            self.assertEqual(normalized.result.payload.as_tuple(), Decimal("5").as_tuple())
            self.assertEqual(normalized.verification, "UNVERIFIED")
            self.assertFalse(claims(normalized))
            self.assertTrue(any(check.kind == "computation" and check.conclusion == "PASSED"
                                for check in normalized.trace[-1]["evidence"]))

    def test_failed_field_mapping_blocks_stale_copy_and_preserves_other_field(self):
        plan, host, quote = copy_fixture()
        scale = replace(quote, field="scale")
        def missing(_):
            raise IndexError("missing field")
        failure_readers = (missing, lambda value: Decimal("2.0"))
        for failure in failure_readers:
            with self.subTest(reader=failure):
                relates = (EvidenceMapping("quote", scale, scale, price_scale, price_scale),
                           EvidenceMapping("quote", scale, scale, price_scale, failure))
                tested = replace(host, evidence_mappings={**host.evidence_mappings, "quote.copy": relates})
                result = run(plan, tested, GRANTS)
                assertion, = claims(result)
                self.assertEqual(assertion.applies_to.field, "observed-scale")
                self.assertEqual(assertion.conclusion, "VERIFIED")
                projection_failures = [item for item in result.evidence
                                       if item.kind == "projection" and item.conclusion == "UNVERIFIED"]
                self.assertEqual([item.applies_to.identity for item in projection_failures], [scale])
                self.assertEqual(result.verification, "UNVERIFIED")

    def test_cross_version_field_relation_checks_extracted_representation(self):
        plan, host, quote = copy_fixture()
        scale = replace(quote, field="scale")
        next_version = replace(quote, version=2)
        target = replace(next_version, field="displayed-scale")
        for reader, expected in ((price_scale, True), (lambda _: Decimal("2.0"), False)):
            with self.subTest(expected=expected):
                mapped = replace(host, representations={**host.representations, "quote.copy": next_version},
                                 evidence_mappings={**host.evidence_mappings, "quote.copy": (
                                     EvidenceMapping("quote", scale, target, price_scale, reader),)})
                result = run(plan, mapped, GRANTS)
                self.assertEqual(bool(claims(result)), expected)
                if expected:
                    assertion, = claims(result)
                    self.assertEqual(assertion.applies_to.identity, target)
                    self.assertEqual(assertion.applies_to.field_value.as_tuple(), Decimal("2").as_tuple())
                    self.assertEqual(assertion.transfers[-1].source.identity, scale)
                else:
                    self.assertEqual(result.verification, "UNVERIFIED")

    def test_exact_endpoint_equality_and_serialization(self):
        identity = SemanticIdentity("Quote", "priced-quote", field="scale")
        first = EvidenceTarget.identified("step:1", Value("Quote", SCOPE, Decimal("5.00")),
                                          identity, Decimal("2"))
        self.assertEqual(first, replace(first))
        self.assertNotEqual(first, replace(first, value=Value("Quote", SCOPE, Decimal("5"))))
        signed = replace(first, field_value=Decimal("-0.00"))
        self.assertNotEqual(signed, replace(signed, field_value=Decimal("0.00")))
        encoded = json.loads(json.dumps(signed, default=encode))
        self.assertEqual(Decimal(encoded["value"]["payload"]).as_tuple(), Decimal("5.00").as_tuple())
        self.assertEqual(Decimal(encoded["field_value"]).as_tuple(), Decimal("-0.00").as_tuple())
        self.assertEqual((encoded["payload_kind"], encoded["field_value_kind"]), ("decimal", "decimal"))
        text = replace(signed, field_value="-0.00")
        self.assertNotEqual(signed, text)
        self.assertEqual(json.loads(json.dumps(text, default=encode))["field_value_kind"], "text")

    def test_stale_typed_endpoint_cannot_match_record_or_transfer(self):
        plan, host, quote = copy_fixture()
        result = run(plan, host, GRANTS)
        claim = claims(result)[0]
        self.assertEqual(applicable_assertions(Record(result.result, result.value_provenance,
                                                    assertions=(claim,), identity=quote), plan.result), (claim,))
        condensed = replace(result.result, payload=Decimal("5"))
        self.assertFalse(applicable_assertions(Record(condensed, result.value_provenance,
                                                      assertions=(claim,), identity=quote), plan.result))
        relation = claim.transfers[-1]
        bad_source = replace(relation.source, field_value=Decimal("2.00"))
        stale = replace(claim, applies_to=bad_source)
        with self.assertRaisesRegex(ValueError, "exact source"):
            stale.transfer(relation)

    def test_decimal_context_and_exact_text_matrix(self):
        with localcontext() as context:
            context.prec = 1
            context.clear_flags()
            for left, right in ((Decimal("5.00"), Decimal("5")), (Decimal("-0"), Decimal("0")),
                                (Decimal("123456789.000"), Decimal("123456789"))):
                self.assertTrue(scalar_value_equal(left, right))
                self.assertFalse(scalar_representation_equal(left, right))
                self.assertTrue(scalar_representation_equal(left, Decimal(str(left))))
                self.assertEqual(left.compare_total(right).is_zero(), scalar_representation_equal(left, right))
            self.assertFalse(any(context.flags.values()))
        for left, right in (("5.00", "5"), ("quote ", "quote"), ("quote\n", "quote"),
                            ("\u00e9", "e\u0301"), ("5.00", Decimal("5.00"))):
            self.assertFalse(scalar_value_equal(left, right))
            self.assertFalse(scalar_representation_equal(left, right))
        self.assertTrue(scalar_representation_equal("quote ", "quote "))
        self.assertFalse(scalar_representation_equal(Decimal("Infinity"), Decimal("Infinity")))

    def test_cli_finance_exports_representation_and_field_scope(self):
        root = Path(__file__).resolve().parents[1]
        output = subprocess.check_output(
            [sys.executable, "-B", "-m", "ancl", "run", "examples/finance.ancl"], cwd=root, text=True)
        result = json.loads(output)
        assertion, = [item for item in result["evidence"] if item["kind"] == "reconciliation"]
        target = assertion["applies_to"]
        self.assertEqual((result["verification_scope"], result["whole_verification"]), ("fields", "UNVERIFIED"))
        self.assertEqual((target["payload_kind"], target["field_value_kind"]), ("text", "decimal"))
        self.assertEqual(target["field"], "surplus")
        self.assertEqual(Decimal(target["field_value"]).as_tuple(), Decimal("300.00").as_tuple())

    def test_python_reference_numeric_equality_is_not_representation_evidence(self):
        report, exact = quarterly_report(closed_amount=Decimal("300.00"))
        same_amount, different_scale = quarterly_report(closed_amount=Decimal("300"))
        self.assertEqual(report.payload, same_amount.payload)
        self.assertEqual((exact, different_scale), ("VERIFIED", "UNVERIFIED"))
