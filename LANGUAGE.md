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
  capability parameters are unique in their respective scopes. Repeated `use`
  of the same catalog is an error.
- Each type name declared by the program or an imported catalog enters its
  compilation registry. All host declarations of that name must agree on the
  ordered dimensions and payload. An identical declaration in an unimported
  catalog is compatible. An inconsistent declaration in any host catalog
  rejects compilation, irrespective of catalog order. Conflicts of names
  outside the compilation registry have no effect. A program can use a
  matching host type, and a local declaration may never change its definition.
  The Python resolver, compiler and Plan Checker share this type rule.
- Types unify by nominal name, arity and pairwise attribute equality. Atoms use
  the lexer identifier rule `[A-Za-z_][A-Za-z_0-9]*`. The same rule is applied
  during lowering to both parsed source and structured declarations. `$X` is
  a declared capability-local parameter, fresh for each
  candidate occurrence. Only a declared `given` may use `?`. Each position
  gets its own unknown, and all uses of that named fact refer to the same value.
  A goal must specify concrete attributes.
- `require $X == Constant` and parameter equality constrain unification. A
  well-formed equality has two operands, each an atom or a declared parameter.
  A well-formed contradiction such as `require Accrual == Cash` makes that
  candidate unsatisfiable. It remains a legal contract declaration and cannot
  invalidate unrelated goals. A malformed predicate, undeclared parameter or
  wrong port is a declaration error. `nonnegative(port)` applies to decimal
  inputs at execution. Read parameters and pending equality parameters must
  be bound by constants or available from that step's inputs before the call.
- `verify unchanged(out, input)` and `verify equal(out, evidence)` check
  ordered scope attributes and business payload equality. Finite decimals
  compare by numeric value. Text compares exactly. The output and referenced
  input must have equal declared dimensions, attribute patterns and payload
  kinds. Nominal output types can differ. A failing contract comparison
  rejects the execution. Evidence has the additional representation and
  identity conditions below.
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

The planner also checks joint support for the remaining attributed ports.
Its finite variables are port choices from these relaxed source domains.
A named dynamic given retains the same attribute variables wherever it
appears. Repeated compatible uses are legal. Each potential derived
occurrence uses fresh output variables and imposes no extra equality on
other occurrences. Domains are initially filtered under the current
unification environment. The local test tries smaller domains first and
checks combinations under a shared trial environment. If no joint
assignment exists and no compatible source was deferred by height, it
can discard the branch. Missing information about a derived source's
inputs is left relaxed. Trial bindings are discarded after lookahead.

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
and yielded memoized recipes. It also charges signature preparation, unary
compatibility probes and joint probes. `check` exposes `support_preparations`,
`support_probes`, `support_requests`, `joint_requests`, `joint_probes` and
`joint_fallbacks`. Cached unary requests use no extra probe. The bounds are
scoped to one solve. Each joint check has a local cap of 128 probes. Reaching
it resumes ordinary search without a refutation. Reaching the global search
budget or leaving possible support beyond the height limit yields `UNKNOWN`
unless a checked plan has already been found. A cycle without a reachable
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

Execution keeps execution dependency, complete provenance, semantic
identity, scoped assertions and evidence transfer separate.

| Relation | Predicate in this fragment |
| --- | --- |
| Business value equality | Finite decimals compare numerically. Text compares by exact character sequence. Distinct scalar kinds are unequal. |
| Representation equality | Finite decimals have equal sign, coefficient digits and exponent, using `Decimal.as_tuple()`. Text has the same character sequence. |
| Semantic correspondence | The paired representation has the same known semantic identity or a checked mapping for the actual adapter and port, with matching business scope. |
| Evidence transferability | The assertion still matches its exact source endpoint and the checked link preserves the claim's scoped observed representation. |

Trailing zeros, exponent and signed zero participate in Decimal evidence.
Text uses its exact character sequence without implicit Unicode or
whitespace normalization. `as_tuple()` supplies a hashable finite
representation key. `compare_total()` distinguishes the same finite cases
and is used as a test cross-check. Decimal arithmetic and business
predicates retain their mathematical semantics. [Python Decimal](https://docs.python.org/3/library/decimal.html#decimal.Decimal.as_tuple) · [General Decimal Arithmetic](https://speleotrove.com/decimal/damodel.html)

- **Execution Dependency** records the actual incoming edges and adapter
  invocation. Authority and execution order come from the checked plan.
- **Value Provenance** combines the roots and completeness of every input
  conservatively, plus the registered roots of a direct observation. A
  caller-provided fact or unregistered observation carries unknown lineage.
  A projection, a local assertion or a copy cannot discard those
  dependencies or make an incomplete whole value complete.
- **Semantic Identity** consists of a nominal type and a versioned
  representation with an optional stable field identifier. The trusted
  host declares the output representation of the selected implementation.
  An unregistered text value has no established representation identity.
  A decimal without an override has the canonical decimal representation
  of its nominal type.
- **Scoped Assertion** names the original subject and rule, its exact
  typed value and semantic identity, its supporting dependencies and roots,
  and its conclusion. The current application identifies the actual
  target value, representation, field boundary and extracted field value.
- **Evidence Transfer** requires a checked link between applications.
  On a pure step, automatic `unchanged` inheritance requires the same
  known semantic identity and identical complete payload representation.
  A numeric-only match discharges the contract's value relation. A mapped
  whole or field transfer checks both endpoint identities, dimension
  order, actual scope and exact representation of the compared payloads
  or extracted scalars. Thus different container layouts can carry a
  verified field when its own representation is preserved. A field
  application can move only to a declared field. Field readers return
  finite decimal or text. Exact endpoint matching, evidence deduplication
  and the transfer itself use the same representation keys. Each transfer
  retains the original assertion and records the checked endpoints and
  adapter. The legacy boolean projection is an unverified diagnostic.

An independent reconciliation requires successful equality and a distinct
primary value anchor established by the sole checked `unchanged` input on a
pure step. It compares that anchor's complete value provenance with a direct
reference observation. Both comparisons require matching payload
representations and the same known whole semantic identity or an explicit
checked whole-value correspondence. A numeric agreement with a different
representation yields `UNVERIFIED` reconciliation. Both sides need complete,
nonempty and disjoint registered root sets. Logical support for the assertion
does not replace complete dependency provenance. Host reader failures
produce an unverified check at the callback boundary. A failed field check
against the current target identity blocks copied and mapped claims for
that field at that output. Other field assertions and whole assertions keep
their own conclusions.

`whole_verification` summarizes whole-value reconciliation assertions.
Individual field assertions and current failed field checks remain in the
evidence output. The compatible `verification` summary carries scope
`whole`, `fields` or `none`. Whole assertions determine the whole summary.
The field-only summary includes current failed field checks, and `none`
means no reconciliation assertion applies. A field failure can have its
attempted target identity without a validated field reading. In JSON the
endpoint provides `payload_kind` and `field_value_kind`. Decimal strings
round-trip sign, coefficient and exponent without conversion through a
binary float.

## 中文说明

- 类型统一使用名义类型与属性原子。未知事实共享同名事实的运行时绑定。
  合法恒假条件只淘汰所属候选。语法错误和非法目录声明仍报错。
- 规划按依赖高度搜索。剩余端口在共享试探绑定中检查联合支持。同名事实保持同一
  组变量，相容时允许多次引用。独立读取和其他推导候选使用彼此独立的抽象变量。
  局部检查用尽配额时回到原搜索，总预算或深度截断为 `UNKNOWN`。
- 求解配方可缓存。执行复用还要求宿主认可确定性、绑定完整、权限环境一致、
  传递依赖可复用。独立读取各执行一次。
- 完整值保留全部输入谱系。证据身份包括名义类型、带版本的表示及字段标识。
  精确复制须同时保持语义身份与完整载荷表示。Decimal 的符号、系数位和指数共同
  决定证据表示，数值相等只满足业务合同关系。显式映射校验相应字段的精确表示及
  业务范围。字段检查失败会阻止同一目标字段沿用证据，其他断言继续单独记录。
