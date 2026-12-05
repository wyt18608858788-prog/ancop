# ANCOP Reference Architecture V1.0 Draft

**Research owner** · ShengTai AI

**Research baseline** · V0.1 at `449de36efd1a1633b13af89db3aaae5414030ee0`

**Status** · V0.2 implementation candidate for independent review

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
| I-04 | **Bounded Completeness** enumerates unpruned candidates within the declared search and resource scope. | A small in-range oracle witness is missed, or a cutoff is reported as `UNSAT`. |
| I-05 | **Authority Non-escalation** requires both goal effect allowance and actual host authority for each call. | A modified plan or replacement executes a forbidden or ungranted effect. |
| I-06 | **Evidence Non-inflation** attaches independence only to a validated assertion with adequate origin support. | A known irrelevant input masks an unknown origin, distinct labels with the same root become independent, or a wrong report field inherits verification. |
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

## Reproducible experiment record

**Environment** · Windows and Python 3.14.3. Costs below are deterministic
counts from the scripts, with the visit counter defined in [LANGUAGE.md](LANGUAGE.md).

```powershell
py -3 -B -m experiments.planning --baseline
py -3 -B -m experiments.planning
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

| Probe and scope | V0.1 | V0.2 |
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
invalid presentation projection. The 21 baseline tests remain. Their IR
serialization expectation now follows the explicit V0.2 version. The
research branch also includes 20 additional tests.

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
实际读取仍按发生次数记录。证据以经过检查的值、断言和来源为边界，报表只承接经过
字段核验的勾稽结论。

实验记录列出了 V0.1 基线、固定生成规则、随机种子、判定分母和失败反例。
2,048 次重建判定和 297 次新增判定只支持所记录的有限范围。
更广泛的完备性、最优性、实现行为等价和真实来源独立性仍待研究。
