# ANCOP Reference Architecture V1.0 Draft

**Research owner** · ShengTai AI

**Research baseline** · V0.1 at `449de36efd1a1633b13af89db3aaae5414030ee0`

**Status** · V0.2 R3 implementation candidate for independent review

ANCOP studies how typed business goals and capability contracts become
checked execution plans with traceable evidence. ANCL is the representation
used to describe those goals and contracts. The reference architecture gives
future work a common vocabulary.

## Architecture axes

| Axis | Implemented in this prototype | Reserved or long-term research |
| --- | --- | --- |
| ANCL Language | Minimal grammar, named ports, typed goals, versioned contracts and effect declarations | Language evolution and portability |
| Semantic Core | Nominal attribute types, scoped equality, preconditions, versioned evidence identities and effect ceiling | Units, temporal scopes, refinements and explicit semantic mappings |
| Capability Compiler | Bounded regression, joint local binding support and conditional executable DAG construction | Additional search strategies and optimization evidence |
| Capability Registry | Trusted in-process catalog and contract-to-adapter bindings | Version compatibility, trust, publishing and discovery |
| Canonical IR | Versioned Goal IR and Plan IR with complete check obligations and independent checking | Stable external exchange and proof formats |
| Capability Runtime | Checked fixed plans, distinct read invocations, pure/read effects, assertion traces and controlled replacement | Isolation, qualified snapshots, transactions and replanning |
| Interoperability | Python host adapter boundary and JSON inspection | External type bridges, runtime targets and imports |
| Capability Ecosystem | Fictional catalogs and independently reproducible tests | Community catalogs, trust, conformance and distribution |

**Cross-cutting concerns**

- **Data semantics** carry nominal identity, scope, period, basis, currency
  and payload kind. Unknown and conflicting bindings have distinct meanings.
- **Verification evidence** distinguishes typed values, business scope, value
  preservation, origin support, reconciliation and scope-preserving
  projection. Real-world source claims need additional evidence.
- **Scientific experiment** uses fixed baseline commits, independently
  implemented references, reproducible fixtures and explicit denominators.

### Research invariants and falsifiers

| ID | Invariant | Representative falsifier |
| --- | --- | --- |
| I-01 | **Semantic Preservation** preserves type, attributes and scoped check obligations from source to invocation and goal. | A cross-period result passes a goal. A zero-step fact skips validation. |
| I-02 | **Composition Correctness** checks each named port, source, binding, dependency and result type before execution. | A missing edge, an extra unreachable call or inconsistent shared fact executes. |
| I-03 | **Conditional Reuse** requires deterministic implementations, full equivalent bindings and reusable transitive inputs in one authority scope. | Two independent observations collapse. Two different concrete bindings share a node. |
| I-04 | **Bounded Completeness** preserves legal candidates under semantic pruning and separates exhaustive decisions, discovery under a fixed budget and efficiency measurements. | An admissible witness is pruned, a resource cutoff is reported as `UNSAT`, or a shallow witness is missed in the recorded budget regression. |
| I-05 | **Authority Non-escalation** requires both goal effect allowance and actual host authority for each call. | A modified plan or replacement executes a forbidden or ungranted effect. |
| I-06 | **Evidence Non-inflation** preserves identity, business scope, observable representation and original support across checked transfers. | Equal numbers at different scales establish whole representation verification, a changed field retains an old claim, or field lineage upgrades a whole value. |
| I-07 | **Implementation Substitutability** permits a registered full-contract alternative subject to runtime checks. | A different contract can substitute, or contractual compatibility is represented as proved behavior equivalence. |

## ADR-001 · Bounded regression search and checked execution

**Decision.** V0.2 keeps finite symbolic regression with first-order attribute
unification. It adds dependency-height iterative deepening, a relaxed nominal
reachability lower bound and per-height lazy memoization of the ground
monomorphic fragment. This combines small working state with priority for
shallower plans. Depth-first-only search remains the historical comparison.
General CSP/SMT, breadth-first materialization of every partial plan and
cross-run caching remain research alternatives. [Regression Planning](https://artint.info/3e/html/ArtInt3e.Ch6.S3.html) · [Korf, Depth-first Iterative-Deepening](https://doi.org/10.1016/0004-3702(85)90084-0)

The lower bound is an over-approximation because it drops attribute
conditions and models only eligible effects and registered producers. A
reachable nominal type is only a search bound. Lookup streams preserve
alternatives. A reuse key contains the concrete request and remaining
height, within one fixed program, catalog, grant set and search iteration.
The cached object describes a proof recipe. Reads still emit a distinct
occurrence even when the compiler replays an identical recipe. The
execution merge additionally compares the contract, binding IDs, parameters,
typed named inputs, corresponding producer identities and authority context.
Reads, unresolved specialization and dependencies with uncertified
determinism retain independent nodes. This conservative reuse boundary
follows the distinction between statically replayable recipes and
observably reusable results. [GCC function attributes and common subexpression elimination](https://gcc.gnu.org/onlinedocs/gcc-15.3.0/gcc/Common-Function-Attributes.html)

Admission uses two distinct checks. The Plan Checker independently lowers
the source against the registry and checks the DAG, complete obligations and
authority. Execution then checks actual facts, adapter identities, values and
assertions. Removing an unavailable provider can leave a preauthorized
alternative usable. Actual replacement readiness is checked before any
callback. A digest identifies serialized contract content. Behavior still
depends on the trusted adapter and is checked only at the expressed
boundaries.

For evidence we use trusted origin identities, sets of root entities and a
lineage-completeness flag. A checked value-preserving assertion provides a
primary value anchor. All execution inputs remain in the trace. Value
equality with an independently anchored reference is an assertion about the
compared value. Its logical support differs from the provenance of every
execution action. A report inherits the claim only after its registered
projection checks the actual scope and amount. [W3C PROV Data Model](https://www.w3.org/TR/prov-dm/)

## ADR-002 · Scope-preserving evidence and semantic forward checking

R1 repairs two uses of a partial fact outside its scope. The previous
runtime used a checked amount projection's input lineage as the full
report's value provenance. A downstream `unchanged` then supplied this
narrowed lineage to an independent full-text comparison. The planner used
nominal reachability to start enumerating a Cartesian product even when a
remaining port had no producer with compatible attributes.

**Evidence decision.** Execution edges and conservative full-value lineage
are recorded independently of assertion support. An assertion binds a typed
original value and its root evidence to a typed application with a whole or
field boundary. A validated exact copy preserves the boundary. A host
projection records a field application of a whole input assertion. It cannot
rewrite full-value lineage or convert a field-only assertion into a
whole-input claim. This deliberately leaves compositions of arbitrary
field selectors outside the supported projection model. [W3C PROV-DM](https://www.w3.org/TR/prov-dm/)

**Search decision.** Add one-hop semantic forward checking alongside the
existing nominal lower bound and iterative deepening. For an attributed
remaining port, only incompatible signatures or a proved height bound can
defer or reject expansion. Each signature is a relaxation of an eligible
source. Fresh symbols preserve equalities in the request and producer while
dropping dependencies beyond nominal height, cross-source correlations and
runtime predicates. Every actual supported match must therefore have a
compatible signature. This sustains sound pruning and permits false
positives to reach ordinary backtracking. Dynamic facts and parameters
retain symbolic support. Recheck after new bindings without changing the
named input or execution order. [Dechter and Meiri, preprocessing for constraint satisfaction](https://www.sciencedirect.com/science/article/pii/000437029490068X)

A full semantic fixed point could find deeper conflicts at higher initial
cost. Minimum-domain port ordering and per-candidate budget interleaving
could improve other search distributions and might change which plan is
selected under a budget. R1 uses none of those three mechanisms. The
one-hop test addresses the observed product before it is constructed and
charges signature preparation and comparison against the 8,000-visit limit.

I-04 tracks four separate questions. Solver correctness requires a checked
`SAT` witness and a sound basis for `UNSAT`. Finite completeness applies
when the modeled search space is exhausted without a cutoff. Fixed-budget
discovery is measured for explicit fixture families. Efficiency is reported
as counted search and support work, without extrapolating to CPU or
unbounded completeness.

## ADR-003 · Semantic identity and joint binding

**Evidence decision.** Payload equality remains an executable ANCL
assertion. It is one condition of evidence transfer. R2 distinguishes the
tested value, its nominal type and representation version, and a field
identity within that representation. Same-identity exact copying can
preserve scope, including an already identified field. All crossed
identities require a mapping declared for the actual selected adapter.
The runtime checks the current identities, typed business dimensions,
scope and extracted values. Whole comparison asserts equivalence only
when both checked sides share a known identity or have checked whole
correspondences. Field-to-field paths can compose through individually
validated links. The original evidence basis and the chain of subsequent
transfers remain distinct.

PROV's typed relations and specialization constraints motivate retaining
the relation and its scope. Avro's separate writer/reader schemas motivate
explicit resolution across representations. R2 uses neither as a proof
of financial equivalence and introduces no external schema engine or
provenance store. [W3C PROV Constraints](https://www.w3.org/TR/prov-constraints/) · [Avro 1.12 Schema Resolution](https://avro.apache.org/docs/1.12.0/specification/#schema-resolution)

**Planning decision.** R1 forward checking relaxed each port independently.
Its copies of the wildcard fact erased the association needed to refute
the conjunction `B<L>` and `B<R>` against a single named `B<?>`. R2 retains
the existing branch unifier and uses its fact identities in a bounded
local domain check. Candidate output shapes stay conservative. Each
abstract derived occurrence is fresh, so two independent reads may supply
different values. The local test uses smaller-domain-first ordering over
the initially filtered domains. Search and Plan IR still bind ports and
schedule execution as before.

An actual proof induces a relaxed support assignment and satisfies the
same equalities on shared givens. Thus an exhaustive local refutation with
no height-deferred support can reject that branch. Local consistency is
only a necessary condition for the full plan. R2 uses forward compatibility
and a capped joint trial instead of a global arc-consistency fixed point,
a domain-wide external solver, or round-robin candidate scheduling. A
local trial cutoff falls back to regression search. Probes are charged to
the original budget. [CS188 Constraint Filtering](https://inst.eecs.berkeley.edu/~cs188/textbook/csp/filtering.html) · [CS188 Variable Ordering](https://inst.eecs.berkeley.edu/~cs188/textbook/csp/ordering.html)

**I-04 claims.** Plan correctness is checked on the emitted IR. An `UNSAT`
decision requires sound refutation or exhaustion without an undecided
cutoff. Completeness within the finite explored fragment concerns that
enumeration. Fixed-budget discovery is demonstrated on the specified
families. Total compile cost includes registry/lowering preparation,
support preprocessing, probes and ordinary exploration. No finite
budget is a general guarantee of discovery.

## ADR-004 · Comparison at the evidence boundary

R2 qualified evidence by semantic identity but used ordinary payload and
dataclass equality during correspondence, matching and inheritance. This
confused two different relations for finite decimals. `5.00` and `5` agree
numerically and carry different precision information. Reconciliation could
use the numeric equality as whole representation evidence. An unchanged
copy could transfer a previously observed precision field after its payload
had been normalized.

R3 defines representation through a tagged key. Finite decimals keep their
sign, coefficient digits and exponent. Text keeps its exact character
sequence. `Decimal.as_tuple()` expresses the key directly. `compare_total()`
supports an independent representation check without numeric rounding.
The tuple gives both equality and a stable identity key without ordering
logic. Numeric business comparisons remain available for contract checks
and arithmetic. [Python Decimal](https://docs.python.org/3/library/decimal.html#decimal.Decimal.compare_total) · [General Decimal Arithmetic](https://speleotrove.com/decimal/damisc.html)

Representation matching is necessary alongside semantic identity or a
checked correspondence. A transfer matches the asserted source endpoint
and checks the observed representation at the target. The default rule
withholds a claim when its observables change. An explicit field mapping
can preserve a field across different containers where the extracted
representation, meaning and scope are checked. A failed field check
blocks inheritance for that target identity at that output. Other
assertions retain independent conclusions. A value-only proof mode or a
general comparison DSL would require a separately specified assertion
scope and stays outside R3.

The direct Python reference uses numeric agreement for the financial
business check and exact representation for the evidence verdict. The
normal 300.00 report preserves its scoped surplus evidence. API targets
have explicit representation-aware equality. JSON provides scalar kinds
and Decimal strings that round-trip the finite abstract representation.

## Reproducible experiment record

**Environment** · Windows and Python 3.14.3. Costs below are deterministic
counts from the scripts, with the visit counter defined in [LANGUAGE.md](LANGUAGE.md).

```powershell
py -3 -B -m experiments.planning --baseline
py -3 -B -m experiments.planning
py -3 -B -m experiments.r1 --baseline
py -3 -B -m experiments.r1
py -3 -B -m experiments.r2 --baseline
py -3 -B -m experiments.r2
py -3 -B -m unittest discover -s tests -v
```

The baseline command reads the fixed V0.1 compiler directly from its Git
object and runs it in memory. There is no checkout or duplicate source file.
The earlier experiment generator was absent from the available history.
The reconstruction enumerates all 1,024 subsets of the ten forward edges
among five types. Each graph has a seed at T0 and two separate goal
judgments at T3 and T4. A bottom-up closure gives the independent oracle for
ground shapes. The symbolic oracle enumerates proof trees in the generated
finite fixture space and checks equalities via graph components, including
shared identities of dynamic facts and required parameter availability.

| Probe and scope | V0.1 | V0.2 planning baseline, retained in R3 |
| --- | --- | --- |
| 12 deterministic pure layers, each above the base consuming its predecessor twice | 4,095 emitted steps | 12 steps, 58 visits, 11 memo hits |
| 13 layers of the same form | Cut off at 8,000 dependency visits | 13 steps, 63 visits, 12 memo hits |
| Deep dead candidate ahead of a shallow producer | Cut off when named ADead, 1 step when named ZDead | Both names found the 1-step result, with 4 and 3 visits |
| Compatible concrete and dynamic givens | Selected the first, dynamic given | Selected the concrete given |
| Reconstructed 1,024 graphs, 2,048 judgments | 2,048/2,048 matched, 1,593 SAT and 455 rejected | 2,048/2,048 matched, 1,593 SAT and 455 UNSAT |
| Generated finite comparison | Outside the historical comparison | 297/297 matched, 76 SAT and 221 UNSAT, 0 UNKNOWN |

The generated corpus uses seed `20261204` for order permutations. It varies
names, registration and branch order, candidates, repeated and dynamic
facts, multi-input/shared dependencies, recursive nominal graphs, equality
conflicts, permissions and all five effects. The symbolic generated graphs
have explicit fixture proof heights from one to three. Ground cases use
closure. The comparison validates selected proofs, compiled plans, actual
result values, invocation sequence, effects and authority. The generated SAT
runs executed 333 steps and the expected 17 read callbacks. A failure reports
the generating case ID and the discrepant outcome.

The separate regression suite covers depth and work truncation as
`UNKNOWN`, zero-step obligations, forged plans, authority changes,
replacement, unknown necessary lineage, shared roots, unrelated inputs and
invalid presentation projection. All 41 tests from the R1 baseline run
with their existing expectations. Nine new test methods cover scoped text
and numeric assertions, replacement and repeated composition, the
same-height search matrix, dynamic support and independent symbolic
compatibility checks.

### R1 experiment record

The comparison uses the exact compiler at
`f7d0f1ec07515f73b599a5391be7968c56ce2cfc`. The 104 cases cross all 13
positions of the incompatible port with two role-bearing capability name
orders, two declaration orders and two host registration orders. The
baseline budget probe at 20,000 visits measures the old workload to obtain
a witness. The actual matrix uses 8,000 for both versions.

| Probe | R1 baseline | R1 |
| --- | --- | --- |
| Same-height matrix | 96 SAT and 8 UNKNOWN | 104 SAT with correct one-step executions |
| Total / worst visits at the default budget | 97,076 / 8,000 | 468 / 6 |
| Dead candidate first, conflicting port last | 8,000 and UNKNOWN. SAT at 16,388 in the separate enlarged-budget probe | SAT at 6 |
| Direct candidate first, or conflicting port first | 3 or 6 visits | 3 or 6 visits |
| New support work for the worst R1 cases | Absent | One signature preparation and one compatibility probe already included in the 6 visits |
| Unknown note or note sharing the full-text reference root, projection on | Full-text VERIFIED with or without a preserving copy | Full-text UNVERIFIED in all four paths. The checked amount field remains VERIFIED |
| Same two note cases, projection off | Full-text UNVERIFIED | Full-text UNVERIFIED with no projected claim |

The independent acceptance's historical graph family reported 840 SAT,
1,184 UNSAT and 24 UNKNOWN in 2,048 judgments. Its generator and per-case
results were not available in the repository or PR. That historical family
was not replayed in R1. It is distinct from the replayed 2,048-judgment
reconstruction and the 297 new generated judgments. The reported historical
UNKNOWN results remain undecided for this delivery.

### R2 experiment record

The search script compares the exact R1 compiler at
`d0d11c4c27db8e2d01961180776bd968ea79858f` with R2. The 40 cases combine
five port orders, including the original trailing conflict, with two
capability name orders, declaration orders and adapter registration
orders. Each R2 witness is executed. Both matrices use 8,000 visits.
The enlarged-budget baseline diagnostic measures the original workload
separately.

| Probe | R1 | R2 |
| --- | --- | --- |
| Original dead-first joint conflict | UNKNOWN at 8,000 and SAT at 14,341 in the enlarged diagnostic | SAT at 10 with the one-step producer |
| Direct-first or both B ports first | SAT at 2 or 10 visits | SAT at 2 or 10 visits |
| All permutations | 28 SAT and 12 UNKNOWN | 40 valid one-step SAT and 0 UNKNOWN |
| Matrix search visits | 96,996 | 240 including 80 joint probes |
| Matrix support preparations and unary probes | 20 and 40 | 20 and 40 |
| Matrix initial preprocessing and total solve time, single Windows/Python 3.14.3 run | 1.7 ms and 134.0 ms | 1.7 ms and 8.0 ms |

Preprocessing timing covers lowering and initial search indexes. Lazy
signature preparation and all lookahead are included in the solve time.
The finance example takes 22 visits at R1 and 36 at R2, with the additional
14 visits charged to joint probes. Times are sample measurements with no
general speed guarantee. Additional
independent oracle cases cover sharing one compatible dynamic fact,
multiple distinct facts, insufficient distinct bindings, independent
read occurrences, multi-attribute equality and depth truncation. The
reconstructed graph family remains 2,048/2,048, the generated family
297/297 and the independent read count 17/17. The separately reported
historical family and its 24 cutoffs were not replayed.

R1 treated an equal cross-type text copy as a field inheritance path and
a legacy boolean validator as an attestation. It also propagated a
host `IndexError`. R2 requires identity-preserving copy or an explicit,
value-checked correspondence. Same nominal type with a different version
stops automatic inheritance. A registered mapping can transfer to a new
field identity only when both declared field readers agree. The financial
amount still verifies at the report field. The 50 R1 tests remain as
regression cases. R1's positive cross-type fixture setups now declare the
correspondences they had previously assumed. Ten R2 methods add negative
and positive coverage.

### R3 evidence experiment record

The paired probe used the R2 runtime and evidence modules at
`8ca345a73029892f016995d59f1e5827e2807a8b` and the R3 evaluator with the
same synthetic quotes and adapters. The regression fixtures are in
`tests/test_r3.py`.

| Probe | R2 | R3 |
| --- | --- | --- |
| Quote 5.00 and independent 5 | Whole VERIFIED | Business equal passes, whole UNVERIFIED |
| Quote 5.00 and independent 5.00 | Whole VERIFIED | Whole VERIFIED with the 5.00 representation |
| Copy of a quote whose verified scale is 2 | Scale remains verified at 5.00 | Scale remains verified at 5.00 |
| Normalizing replacement returns 5 | Verified scale 2 still applied | Numeric unchanged passes and no old scale claim applies |
| A field reader throws or returns a different representation while another field succeeds | Old copied claim can remain applicable | Failure blocks only its target field and the second field retains its own checked assertion |

Run `py -3 -B -m unittest discover -s tests -p test_r3.py -v` or the
full discovery command above. The finite matrix covers sign, exponent,
trailing digits, exact text, mapping across versions, scoped multi-hop
transfer, implementation replacement, stale applications and JSON
round-trips. All 60 preexisting tests remain and 10 R3 methods extend them.
The planner is identical to the R2 baseline. Its existing compile cost
and fixed-budget discovery limits remain research topics.

### Limits and future research

The default planning budgets and supported semantics are defined in the
language specification. The tests exercise examples of I-01 through I-07.
There is no general completeness, optimality, sandbox, production data
independence or implementation behavioral-equivalence proof. Search reuse
outside the closed monomorphic fragment, snapshot-sharing of reads, runtime
replanning, external IR exchange and real production effects remain
unvalidated research. The fixtures contain no operational customer data.

Keep research questions and prospective changes as small RFCs with a
falsifiable claim and a reproduction route. Record accepted design changes
as ADRs and link measured outcomes from the same source tree. Public release,
distribution terms and licensing remain separate decisions.

### 中文说明

这份架构草案区分八条长期主轴与 V0.2 的实际实现。核心决策采用有界反向规划、
独立计划检查和保守复用。缓存复用求解配方，执行共享要求已登记的确定性和完整绑定，
实际读取仍按发生次数记录。R1 在展开组合前以当前绑定检查语义相容性，并区分
正确性、有限范围内的穷尽、固定预算找解和工作量。完整值保留必要输入谱系，
局部字段勾稽不得扩大为全文验证。

实验记录列出了 V0.1 基线、固定生成规则、随机种子、判定分母和失败反例。
2,048 次重建判定和 297 次新增判定只支持所记录的有限范围。
R2 用带版本的表示与字段身份约束证据迁移，用保留事实身份的联合约束检查约束
搜索。两种机制分别保持原始证据与实际执行依赖。历史 24 项深度截断没有重新判定。
R3 区分数值关系、精确表示、语义身份和断言迁移。报价的精度、指数和符号进入
证据比较，字段失败只封锁对应目标。普遍的固定预算找解、通用表示映射、实现行为
等价和真实来源独立性仍待研究。
