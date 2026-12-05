# ANCOP Reference Architecture V1.0 Draft

**Research owner** · ShengTai AI

**Research baseline** · V0.1 at `449de36efd1a1633b13af89db3aaae5414030ee0`

**Status** · V0.2 R1 implementation candidate for independent review

ANCOP studies how typed business goals and capability contracts become
checked execution plans with traceable evidence. ANCL is the representation
used to describe those goals and contracts. The reference architecture gives
future work a common vocabulary.

## Architecture axes

| Axis | Implemented in this prototype | Reserved or long-term research |
| --- | --- | --- |
| ANCL Language | Minimal grammar, named ports, typed goals, versioned contracts and effect declarations | Language evolution and portability |
| Semantic Core | Nominal attribute types, scoped equality, preconditions, assertions and effect ceiling | Units, temporal scopes, refinements and explicit semantic mappings |
| Capability Compiler | Bounded regression planning and conditional executable DAG construction | Additional search strategies and optimization evidence |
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
| I-06 | **Evidence Non-inflation** requires capability composition and projection to preserve the original assertion's trusted scope unless corresponding evidence establishes a wider one. | A successful amount projection hides an unknown or overlapping root in the full report, or a field assertion yields whole-text verification. |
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

## Reproducible experiment record

**Environment** · Windows and Python 3.14.3. Costs below are deterministic
counts from the scripts, with the visit counter defined in [LANGUAGE.md](LANGUAGE.md).

```powershell
py -3 -B -m experiments.planning --baseline
py -3 -B -m experiments.planning
py -3 -B -m experiments.r1 --baseline
py -3 -B -m experiments.r1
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

| Probe and scope | V0.1 | V0.2 R1 |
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
更广泛的完备性、最优性、实现行为等价和真实来源独立性仍待研究。
