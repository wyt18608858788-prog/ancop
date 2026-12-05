# ANCL V0.2 Language Specification

ANCL describes typed goals and capability contracts. The host supplies catalogs,
implementation bindings and authority. A value has a nominal type, an ordered
attribute tuple and a finite decimal or text payload.

## Grammar

```ebnf
source      = { declaration } ;
declaration = "use" id ";"
            | "type" id [ "<" ids ">" ] ":" payload ";"
            | "given" port
            | "implement" id "@" integer "=" dotted ";"
            | capability | goal ;
capability  = "capability" id [ "<" ids ">" ] "@" integer "{"
              "input" "{" { port } "}" "output" port
              "effect" ":" effect ";" [ "permission" ":" dotted ";" ]
              { "require" predicate ";" | "verify" predicate ";" } "}" ;
goal        = "goal" id "{"
              "output" ":" type ";" "allow" ":" ids ";"
              "resolve" ":" "registry" ";" "compose" ":" "auto" ";" "}" ;
port        = id ":" type ";" ;
type        = id [ "<" attr { "," attr } ">" ] ;
attr        = id | "$" id | "?" ;
predicate   = attr "==" attr | id "(" attr { "," attr } ")" ;
payload     = "decimal" | "text" ;
effect      = "pure" | "read" | "write" | "transaction" | "external" ;
dotted      = id { "." id } ;
ids         = id { "," id } ;
```

Identifiers are case-sensitive ASCII letters, digits and underscores, with an
initial letter or underscore. Whitespace and comments from `#` to end of line
are ignored. Version tokens contain at most nine digits. Capability versions
must be positive. User programs and catalog declarations use the same parser.

## Static semantics

- `use` selects a known host catalog. Type names and capability name-version
  pairs are unique in the selected declarations. Port names, dimensions and
  capability parameters are unique in their respective scopes. A program cannot
  redefine a trusted host type with a different declaration.
- Types unify by nominal name, arity and pairwise attribute equality. Ordinary
  identifiers are atoms. `$X` is a capability-local parameter, fresh for each
  candidate occurrence. Only a declared `given` may use `?`. Each position
  gets its own unknown, and all uses of that named fact refer to the same value.
  A goal must specify concrete attributes.
- `require $X == Constant` and parameter equality constrain unification. A
  well-formed contradiction such as `require Accrual == Cash` makes that
  candidate unsatisfiable. It remains a legal contract declaration and cannot
  invalidate unrelated goals. A malformed predicate, undeclared parameter or
  wrong port is a declaration error. `nonnegative(port)` applies to decimal
  inputs at execution. Read parameters and pending equality parameters must
  be bound by constants or available from that step's inputs before the call.
- `verify unchanged(out, input)` and `verify equal(out, evidence)` compare
  attribute tuples and payloads. The output and referenced input must have
  equal declared dimensions, attribute patterns and payload kinds. Nominal
  output types can differ. A failing assertion rejects the execution.
- `implement` binds a name-version pair to an implementation ID. The host's
  registered implementation must carry the same contract content. An absent
  implementation makes a binding unavailable. The effect ceiling is `pure`
  and `read`. Every non-pure effect requires a permission. A candidate also
  needs the goal to allow its effect and the host to grant any named permission.
  `resolve: registry` and `compose: auto` are the two fixed clause values.
- A source label is permitted only for `read`. A read may have unknown lineage.
  The trusted host separately registers synthetic root identities and
  determinism attestations. A `pure` effect declaration alone grants no reuse.

## Planning outcomes and bounds

A given has height zero. A capability adds one to its maximum input height,
with zero-input capabilities at height one. Planning tries increasing heights.
A nominal reachability relaxation supplies a lower bound. Before enumerating
a product of input choices, forward checking tests the remaining attributed
ports against compatible fact and producer signatures. The planner repeats
this check when a preceding input extends the current bindings. It keeps
distinct positions and repeated parameter equalities when normalizing a
port's terms. It treats each prospective source independently, leaves
unresolved values symbolic and ignores correlations with its dependencies
beyond their nominal minimum height. This relaxation can reject a branch
when no signature is compatible. A compatible signature supplies only a
possible source and a height lower bound.

The planner continues to unify actual choices and backtrack in declared
input order. It preserves the identities of named facts and the occurrence
of each independent read. Compatible concrete facts precede facts with
unresolved positions. Discovery within a fixed budget can still depend on
the order and complexity of genuinely compatible candidates.

| Outcome | Meaning |
| --- | --- |
| `SAT` | The independent checker accepted a plan for the static and conditional constraints. Runtime predicates and unknown facts still have obligations. |
| `UNSAT` | A sound impossibility result, or complete enumeration with no eligible plan and no unexplored cutoff. This applies to the current program, bindings, effects and grants. |
| `UNKNOWN` | A size, height, recursion or work limit left the search unable to decide. |

The default bounds are 128 visible types, 128 givens, 512 visible capability
contracts, 16 input ports per contract, 24 units of capability dependency
height, 8,000 search visits and 4,096 emitted steps. The visit counter
retains charges for match entries, relevant fact or candidate inspections
and yielded memoized recipes. It charges one additional visit per relaxed
signature preparation and per compatibility probe. `check` exposes
`support_preparations`, `support_probes` and `support_requests`. Requests
include cached lookups. The bounds cached by normalized signature are scoped
to one solve. Height and resource cutoffs produce `UNKNOWN`. A cycle without a reachable
nominal base can be rejected by the relaxation. Other recursive dependencies
are explored to the stated height and may remain undecided. Ground monomorphic
dependency cones can replay recipes within one search height. Generic and
dynamic cones use constraint backtracking. No runtime numeric predicate is
treated as statically proved.

## Canonical IR and execution

Goal IR `ancl.goal.v0.2` carries the chosen goal, concrete output type, effect
allow-list and declared givens. Plan IR `ancl.plan.v0.2` carries the lowered
program context, type declarations, grant scope, specialized fact bindings,
topological steps, result reference, static checks and runtime obligations.
Each step names its input dependencies and specialized types, parameter
bindings, output type, full contract and SHA-256 content digest, primary
implementation and permitted alternatives. Contract version and content digest
identify a declaration and do not attest to implementation behavior.

The plan checker can be called with the source program and goal supplied
separately. It reconstructs declarations and validates result scope,
topological dependencies, contract content, bindings, mandatory checks and
authority independently of search. Used givens and the final goal each have
explicit obligations, including zero-step plans. The runtime rechecks the plan
against current host registrations and actual grants before any callback. It
validates input and output values, evaluates preconditions and assertions, and
checks the final result. JSON output is for inspection. Execution accepts an
in-process Plan IR.

Execution shares only full bindings to host-attested deterministic pure
implementations, including their allowed alternatives, within one plan's
authority scope. Every transitive dependency must also be reusable. Source
identity is the named fact or prior step, together with port and specialized
type. Reads and pure implementations without a determinism attestation retain distinct occurrences.
Equivalent contracts allow preflight-checked substitution. They furnish no
proof of observational equivalence. Plans use a fixed execution graph.

## Evidence

Execution keeps four concepts separate.

- **Execution Dependency** records the actual incoming edges and adapter
  invocation. Authority and execution order come from the checked plan.
- **Value Provenance** combines the roots and completeness of every input
  conservatively, plus the registered roots of a direct observation. A
  caller-provided fact or unregistered observation carries unknown lineage.
  A projection, a local assertion or a copy cannot discard those deps or
  make an incomplete whole value complete.
- **Scoped Assertion** names the original subject and rule, its exact
  typed value including attributes and decimal or text payload, its
  supporting dependencies and roots, and its conclusion. It also identifies
  the current value and the whole or field boundary to which the claim applies.
- **Evidence Projection** associates a verified source assertion with a
  declared output field after checking the actual values and business scope.
  The original typed subject and support remain intact. An `unchanged`
  copy transfers the existing boundary. A field-only assertion cannot
  serve as a whole-input claim for a subsequent projection. Legacy
  validators that omit the field name retain a field-only boundary.

An independent reconciliation requires successful equality and a distinct
primary value anchor established by the sole checked `unchanged` input on a
pure step. It compares that anchor's complete value provenance with a direct
reference observation. Both sides need complete, nonempty and disjoint
registered root sets. The resulting whole-value assertion is about the
compared value. Its narrower logical support never replaces the output's
conservative value provenance. A failed or unavailable field validator
carries no assertion to its target.

`whole_verification` summarizes only whole-value reconciliation assertions.
Field reconciliation results are in the assertion records. The compatible
`verification` summary carries an explicit `verification_scope` of
`whole`, `fields` or `none`. When whole assertions exist, they determine
that summary. A field-only `VERIFIED` states the status of those fields.

## 中文说明

- 类型统一使用名义类型与属性原子。未知事实共享同名事实的运行时绑定。
  合法恒假条件只淘汰所属候选。语法错误和非法目录声明仍报错。
- 规划按依赖高度搜索。展开输入组合前，以当前绑定对剩余端口做相容签名检查。
  已证实无支持或完整穷尽可报告 `UNSAT`。动态条件保持可能，资源或范围截断为
  `UNKNOWN`。存在受检计划为 `SAT`，运行时仍核验事实、权限和契约。
- 求解配方可缓存。执行复用还要求宿主认可确定性、绑定完整、权限环境一致、
  传递依赖可复用。独立读取各执行一次。
- 完整值保留全部输入谱系。局部投影和精确复制只能延续已核验的断言边界。
  全文状态由 `whole_verification` 表示，字段断言单独记录原始类型、业务范围、
  实际验证值及来源。来源登记用于虚构实验，真实数据的真实性与独立性仍需验证。
