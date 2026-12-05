import unittest
from dataclasses import replace
from decimal import Decimal

from ancl.core import SearchLimits, Value, compile_goal, run, solve_goal
from ancl.evidence import EvidenceMapping, SemanticIdentity
from ancl.syntax import Binding, parse
from experiments.r1 import search_matrix
from test_semantic_core import fixture


GRANTS = frozenset({"fixture.read"})


def report_fixture(note_origin, *, goal="VerifiedReport", copied=False, projection=True, wrong=False):
    note = "given note: Note<Site>;" if note_origin == "unknown" else """
        capability ReadNote@1 { input {} output out: Note<Site>; effect: read; permission: fixture.read; }
        implement ReadNote@1 = fixture.note;"""
    primary = "Copy" if copied else "Report"
    source = """
        type Amount<S>: decimal; type AmountRef<S>: decimal; type Checked<S>: decimal;
        type Note<S>: text; type Report<S>: text; type Copy<S>: text;
        type ReportRef<S>: text; type VerifiedReport<S>: text;
        capability ReadAmount@1 { input {} output out: Amount<Site>; effect: read; permission: fixture.read; }
        implement ReadAmount@1 = fixture.amount;
        capability ReadAmountRef@1 { input {} output out: AmountRef<Site>; effect: read; permission: fixture.read; }
        implement ReadAmountRef@1 = fixture.amount_ref;
        capability CheckAmount@1 {
            input { amount: Amount<Site>; reference: AmountRef<Site>; } output out: Checked<Site>;
            effect: pure; verify unchanged(out, amount); verify equal(out, reference);
        }
        implement CheckAmount@1 = fixture.check;
        capability Render@1 {
            input { amount: Checked<Site>; note: Note<Site>; } output out: Report<Site>; effect: pure;
        }
        implement Render@1 = fixture.render;
        capability CopyReport@1 {
            input { report: Report<Site>; } output out: Copy<Site>; effect: pure;
            verify unchanged(out, report);
        }
        implement CopyReport@1 = fixture.copy;
        capability ReadReport@1 { input {} output out: ReportRef<Site>; effect: read; permission: fixture.read; }
        implement ReadReport@1 = fixture.report_ref;
    """ + note + f"""
        capability Compare@1 {{
            input {{ report: {primary}<Site>; reference: ReportRef<Site>; }} output out: VerifiedReport<Site>;
            effect: pure; verify unchanged(out, report); verify equal(out, reference);
        }}
        implement Compare@1 = fixture.compare;
        goal G {{ output: {goal}<Site>; allow: pure, read; resolve: registry; compose: auto; }}
    """
    attrs = ("Site",)
    functions = {
        "fixture.amount": lambda _, __: Value("Amount", attrs, Decimal(5)),
        "fixture.amount_ref": lambda _, __: Value("AmountRef", attrs, Decimal(5)),
        "fixture.check": lambda inputs, _: replace(inputs["amount"], type_name="Checked"),
        "fixture.note": lambda _, __: Value("Note", attrs, "audited"),
        "fixture.render": lambda inputs, _: Value(
            "Report", attrs, f"total={6 if wrong else inputs['amount'].payload}|note={inputs['note'].payload}"),
        "fixture.copy": lambda inputs, _: replace(inputs["report"], type_name="Copy"),
        "fixture.report_ref": lambda _, __: Value("ReportRef", attrs, "total=5|note=audited"),
        "fixture.compare": lambda inputs, _: replace(inputs["report"], type_name="VerifiedReport"),
    }
    origins = {
        "fixture.amount": frozenset({"amount-ledger"}),
        "fixture.amount_ref": frozenset({"amount-archive"}),
        "fixture.note": frozenset({"report-archive" if note_origin == "shared" else "notes-ledger"}),
        "fixture.report_ref": frozenset({"report-archive"}),
    }
    program, host = fixture(source, functions, origins=origins)
    def read_total(value):
        amount, note = value.payload.split("|")
        if not note.startswith("note=") or not amount.startswith("total="):
            raise ValueError("incorrect test report layout")
        return Decimal(amount.removeprefix("total="))

    checked = SemanticIdentity.decimal("Checked")
    reports = {name: SemanticIdentity(name, "test.total-note") for name in
               ("Report", "Copy", "ReportRef", "VerifiedReport")}
    field = {name: replace(identity, field="total") for name, identity in reports.items()}
    mappings = {
        "fixture.check": (EvidenceMapping("amount", SemanticIdentity.decimal("Amount"), checked),
                          EvidenceMapping("reference", SemanticIdentity.decimal("AmountRef"), checked)),
        "fixture.copy": (EvidenceMapping("report", field["Report"], field["Copy"], read_total, read_total),),
        "fixture.compare": (
            EvidenceMapping("report", reports[primary], reports["VerifiedReport"]),
            EvidenceMapping("reference", reports["ReportRef"], reports["VerifiedReport"]),
            EvidenceMapping("report", field[primary], field["VerifiedReport"], read_total, read_total),
        ),
    }
    if projection:
        mappings["fixture.render"] = (EvidenceMapping("amount", checked, field["Report"],
                                                      read_target=read_total),)
    host = replace(host, evidence_mappings=mappings, representations={
        "fixture.render": reports["Report"], "fixture.copy": reports["Copy"],
        "fixture.report_ref": reports["ReportRef"], "fixture.compare": reports["VerifiedReport"],
    })
    facts = {"note": Value("Note", attrs, "audited")} if note_origin == "unknown" else {}
    return program, host, facts


def run_report(*args, **kwargs):
    program, host, facts = report_fixture(*args, **kwargs)
    return run(compile_goal(program, host, GRANTS), host, GRANTS, facts=facts)


class ScopedEvidenceR1Tests(unittest.TestCase):
    def test_full_equality_keeps_unknown_or_overlapping_necessary_roots(self):
        for origin in ("unknown", "shared"):
            for copied in (False, True):
                for projection in (False, True):
                    with self.subTest(origin=origin, copied=copied, projection=projection):
                        result = run_report(origin, copied=copied, projection=projection)
                        self.assertEqual(result.result.payload, "total=5|note=audited")
                        self.assertEqual(result.verification, "UNVERIFIED")
                        rendered = next(row for row in result.trace if row["implementation"] == "fixture.render")
                        self.assertEqual(rendered["value_provenance"].complete, origin != "unknown")
                        if origin == "shared":
                            self.assertIn("report-archive", rendered["value_provenance"].roots)
                        whole = next(item for item in result.evidence if item.kind == "reconciliation"
                                     and item.applies_to.boundary == "whole")
                        self.assertEqual(whole.asserted_value.payload, "total=5|note=audited")
                        self.assertEqual(whole.conclusion, "UNVERIFIED")
                        self.assertEqual(result.whole_verification, "UNVERIFIED")
                        if projection:
                            field = next(item for item in result.evidence if item.kind == "reconciliation"
                                         and item.applies_to.boundary == "field")
                            self.assertEqual(field.conclusion, "VERIFIED")

    def test_field_assertion_survives_exact_copy_with_original_typed_subject(self):
        program, host, facts = report_fixture("unknown", goal="Copy", copied=True)
        result = run(compile_goal(program, host, GRANTS), host, GRANTS, facts=facts)
        assertion, = [item for item in result.evidence if item.kind == "reconciliation"]
        self.assertEqual(result.verification, "VERIFIED")
        self.assertEqual(result.verification_scope, "fields")
        self.assertEqual(result.whole_verification, "UNVERIFIED")
        self.assertEqual(assertion.asserted_value, Value("Checked", ("Site",), Decimal(5)))
        self.assertEqual(assertion.applies_to.value, result.result)
        self.assertEqual(assertion.applies_to.boundary, "field")
        self.assertEqual(assertion.applies_to.field, "total")
        self.assertNotEqual(assertion.subject, assertion.applies_to.record)
        self.assertEqual(assertion.primary.roots, frozenset({"amount-ledger"}))
        self.assertEqual(assertion.reference.roots, frozenset({"amount-archive"}))

    def test_complete_independent_text_is_a_whole_assertion(self):
        result = run_report("distinct", copied=True)
        self.assertEqual((result.verification_scope, result.whole_verification), ("whole", "VERIFIED"))
        whole = next(item for item in result.evidence if item.kind == "reconciliation"
                     and item.applies_to.boundary == "whole")
        self.assertEqual(whole.asserted_value, result.result)
        self.assertEqual(whole.primary.roots, frozenset({"amount-ledger", "amount-archive", "notes-ledger"}))

    def test_wrong_field_on_replacement_does_not_transfer_assertion(self):
        program, host, facts = report_fixture("unknown", goal="Report", wrong=True)
        corrupt = host.implementations["fixture.render"]
        valid = replace(corrupt, call=lambda inputs, _: Value(
            "Report", ("Site",), f"total={inputs['amount'].payload}|note={inputs['note'].payload}"))
        alternate = replace(corrupt, id="fixture.render_bad")
        program = replace(program, bindings=(*program.bindings, Binding("Render", 1, alternate.id)))
        host = replace(host, implementations={**host.implementations, valid.id: valid, alternate.id: alternate},
                       representations={**host.representations, alternate.id: host.representations[valid.id]},
                       evidence_mappings={**host.evidence_mappings, alternate.id: host.evidence_mappings[valid.id]})
        plan = compile_goal(program, host, GRANTS)
        self.assertEqual(run(plan, host, GRANTS, facts=facts).verification, "VERIFIED")
        step = next(step for step in plan.steps if step.implementation == valid.id)
        outcome = run(plan, host, GRANTS, facts=facts, replacements={step.id: alternate.id})
        self.assertEqual(outcome.verification, "UNVERIFIED")
        self.assertFalse(any(item.kind == "reconciliation" for item in outcome.evidence))


    def test_field_assertion_does_not_satisfy_a_nested_whole_input_projection(self):
        program, host, facts = report_fixture("unknown", goal="Report")
        wrapper = parse("""type Envelope<S>: text;
            capability Wrap@1 {
                input { report: Report<Site>; } output out: Envelope<Site>; effect: pure;
            }
            implement Wrap@1 = fixture.wrap;
            goal G { output: Envelope<Site>; allow: pure, read; resolve: registry; compose: auto; }
        """)
        from ancl.core import Implementation
        wrap = Implementation("fixture.wrap", wrapper.capabilities[0], lambda inputs, _: Value(
            "Envelope", ("Site",), f"<{inputs['report'].payload}>"))
        program = replace(program, types=(*program.types, *wrapper.types),
                          capabilities=(*program.capabilities, *wrapper.capabilities),
                          bindings=(*program.bindings, *wrapper.bindings), goals=wrapper.goals)
        envelope = SemanticIdentity("Envelope", "test.envelope")
        host = replace(host, implementations={**host.implementations, wrap.id: wrap},
                       representations={**host.representations, wrap.id: envelope},
                       evidence_mappings={**host.evidence_mappings, wrap.id: (EvidenceMapping(
                           "report", host.representations["fixture.render"], replace(envelope, field="body"),
                           read_target=lambda value: value.payload[1:-1]),)})
        result = run(compile_goal(program, host, GRANTS), host, GRANTS, facts=facts)
        self.assertEqual(result.verification_scope, "none")
        self.assertEqual(result.whole_verification, "UNVERIFIED")
        self.assertFalse(result.value_provenance.complete)
        projection, = [item for item in result.trace[-1]["evidence"] if item.kind == "projection"]
        self.assertEqual(projection.conclusion, "PASSED")


class ConstraintPropagationR1Tests(unittest.TestCase):
    def test_same_height_matrix(self):
        matrix = search_matrix()
        self.assertEqual(matrix["counts"], {"SAT": 104})

    def test_binding_propagates_before_later_product_and_dynamic_fact_remains_possible(self):
        ports = " ".join(f"p{i}: A;" for i in range(12))
        for gate in ("Right", "?"):
            with self.subTest(gate=gate):
                source = f"""type Key<S>: decimal; type Gate<S>: decimal;
                    type A: decimal; type Result: decimal;
                    given first: Key<Wrong>; given second: Key<Right>;
                    given a: A; given b: A; given gate: Gate<{gate}>;
                    capability Many<S>@1 {{
                        input {{ key: Key<$S>; {ports} gate: Gate<$S>; }}
                        output out: Result; effect: pure; require $S == $S;
                    }}
                    implement Many@1 = fixture.many;
                    goal G {{ output: Result; allow: pure; resolve: registry; compose: auto; }}
                """
                program, host = fixture(source, {"fixture.many": lambda _, __: Value("Result", (), Decimal(1))})
                result = solve_goal(program, host, frozenset())
                self.assertEqual(result.status, "SAT")
                first = result.plan.steps[0]
                self.assertEqual([e.port for e in first.inputs], ["key", *(f"p{i}" for i in range(12)), "gate"])
                self.assertEqual(first.inputs[0].source, "given:second" if gate == "Right" else "given:first")
                selected_scope = "Right" if gate == "Right" else "Wrong"
                facts = {
                    "first": Value("Key", ("Wrong",), Decimal(1)),
                    "second": Value("Key", ("Right",), Decimal(1)),
                    "a": Value("A", (), Decimal(1)), "b": Value("A", (), Decimal(1)),
                    "gate": Value("Gate", (selected_scope,), Decimal(1)),
                }
                self.assertEqual(run(result.plan, host, frozenset(), facts=facts).result.payload, 1)

    def test_impossible_typed_source_or_nominal_cycle_and_cutoff(self):
        program, host, _ = report_fixture("unknown")
        self.assertEqual(solve_goal(program, host, GRANTS,
                                    limits=SearchLimits(max_visits=1)).status, "UNKNOWN")
        no_input, no_host = fixture("""type A<S>: decimal; type Out: decimal;
            given wrong: A<Wrong>;
            capability Checked@1 { input { only: A<Right>; } output result: Out; effect: pure; }
            implement Checked@1 = fixture.checked;
            goal G { output: Out; allow: pure; resolve: registry; compose: auto; }""",
            {"fixture.checked": lambda _, __: Value("Out", (), Decimal(1))})
        self.assertEqual(solve_goal(no_input, no_host, frozenset()).status, "UNSAT")
        cycle, cycle_host = fixture("""type A<S>: decimal;
            capability Loop@1 { input { prior: A<Right>; } output result: A<Right>; effect: pure; }
            implement Loop@1 = fixture.loop;
            goal G { output: A<Right>; allow: pure; resolve: registry; compose: auto; }""",
            {"fixture.loop": lambda ins, _: ins["prior"]})
        self.assertEqual(solve_goal(cycle, cycle_host, frozenset()).status, "UNSAT")


    def test_symbolic_support_requires_compatible_repeated_parameters(self):
        from experiments.oracle import Rule, Shape
        from experiments.planning import Case, compare

        result = Shape("Result")
        for attrs, equality, status in ((("A", "B"), (), "UNSAT"),
                                        (("A", "A"), (), "SAT"),
                                        (("B", "B"), (("$S", "A"),), "UNSAT")):
            with self.subTest(attrs=attrs, equality=equality):
                rules = (Rule("Diagonal", (), Shape("Gate", ("$S", "$S")), equalities=equality),
                         Rule("Consume", (Shape("Gate", attrs),), result))
                case = Case("r1-diagonal", (), rules, result, result_amount=1, proof_height=2)
                self.assertEqual(compare(case)[0], status)

        unknown, actual = Shape("Gate", ("?", "?")), Shape("Gate", ("A", "B"))
        case = Case("r1-dynamic-support", ((unknown, actual),),
                    (Rule("Consume", (actual,), result),), result, proof_height=1)
        self.assertEqual(compare(case)[0], "SAT")
