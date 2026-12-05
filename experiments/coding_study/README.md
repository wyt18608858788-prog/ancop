# Capability-guided coding study

V0.3-A asks whether capability discovery, contracts, reuse, gap analysis, and
semantic compilation improve the first and final correctness of AI software
changes, the cost of reaching correctness, and the maintainability of those
changes. The engine is pinned to v0.2.1
(`1c64f3ab09cb8483583300eaa6703b638bc291b9`). This preparation implements a
synthetic application, trial setup, and functional scoring. Model trials need
independent design acceptance.

## Research informing the design

| Prior work | What this study adopts |
| --- | --- |
| Repository-level completion benefits from retrieving relevant context across files and refining it iteratively. This motivates a strong baseline with the entire fixture, normal search and testing. Task-level gains remain a hypothesis. | [RepoCoder](https://arxiv.org/abs/2303.12570) |
| Type-constrained decoding enforces typing as the model generates code. This study measures an existing downstream compiler and checker after contracts are available. | [Type-Constrained Code Generation with Language Models](https://arxiv.org/abs/2504.09246) |
| Synquid decomposes polymorphic refinement specifications for type-directed synthesis. ANCOP already selects registered capabilities with nominal attributes and bounded constraints. We test whether that narrower reuse step helps edit an application. | [Program Synthesis from Polymorphic Refinement Types](https://arxiv.org/abs/1510.08419) |
| SWE-bench evaluates patches against task and regression tests. Apply distinct fail-to-pass and pass-to-pass criteria to the same public service in all arms. | [SWE-bench](https://www.swebench.com/original) |
| METR reports selection effects and trouble measuring time with concurrent agents. Retain planned task attempts, measure from an external clock, and record resource use alongside completed and unfinished work. | [METR productivity update](https://metr.org/blog/2026-02-24-uplift-update/) |

## Fixture and treatment

The fixture is a Python depot inventory and quoting application with a scoped
CSV catalog, stock and price functions, service entry points, and public
regressions. It uses synthetic data and the standard library.

| Task | Software deliverable |
| --- | --- |
| `stock-summary` | An availability and reorder summary for the requested depot and part |
| `dispatch-cost` | In-stock shipment quantity combined with the matching unit price |
| `firm-dispatch` | Scoped shipment cost when stock or price feeds are unavailable |
| `discount-policy` | A revised quote tier and rounding behavior |
| `snapshot-backend` | A JSON snapshot reader behind the existing service, with CSV compatibility |
| `replenishment-cost` | A whole-pack purchasing calculation that reuses scoped inventory and prices |
| `cross-depot-quote` | A correction to the scope carried from the quote service to price lookup |

Each A/B/C comparison starts with the same fixture files, business
documentation, public tests, and task text. The executable application change
is the deliverable in all arms.

| Arm | Resources |
| --- | --- |
| **A** | Complete fixture repository, task and business docs, ordinary search, editing and testing |
| **B** | A's resources plus `CAPABILITIES.ancl`. The participant writes Python composition code. |
| **C** | B's exact contract bytes plus the pinned ANCL package, `ancl_support.py`, and the workspace guide `ANCOP.md` with `ancop_example.py`. Python remains available for any task. |

The contracts contain structured signatures, scope parameters, permissions,
and bindings to the same Python functions. They contain no task-specific
goal, selected plan, patch, or assessor case. C's example uses a hypothetical
physical count with in-memory facts. All arms receive the same `DELIVERY.md`,
fixture, task text, tools, and measurement policy.

The B–A contrast estimates the benefit of packaging the available behavior as
structured capability information. It also captures cheaper discovery of that
information. All arms can retrieve repository context from the fixture. Record
which source files and business facts the participant found and when, to
interpret that mechanism. Separating the formatting effect from improved
retrieval or context quality would need a matched unstructured-context
ablation. The C–B contrast estimates the combined effect of the ANCOP tools
and their required onboarding support. Count guide and example setup and
consumption as part of C's costs. Record actual use, which remains optional
in the comparison. A guided usability run requiring ANCOP is outside that
comparison.

## Capability composition value study

The `firm-dispatch` family asks for a firm shipment price with two independent
dependencies. Live stock requires on-hand and reservation reads to compute net
availability. A matching stock confirmation can supply the net amount directly.
The price comes from a live unit-price read or a matching tariff confirmation.
Units that can ship and the unit tariff then determine the rounded line total.
The public calibration covers healthy feeds, either outage, both outages with
no live row, and a missing authorised fallback. Include `stock-summary` as a
small-task boundary and keep results stratified by task family.

An on-hand count and a net confirmation share a decimal payload in ANCL and
have different nominal types. A whole-order quote has a different business
meaning from a unit tariff. Scope is the ordered depot/part pair. The fixture
treats the observations as already classified by the caller's trusted feed.
Python handles feed availability, record eligibility, precedence, and the
public API's integer and missing-row semantics. In an ANCOP solution, the adapter
can expose eligible observations as typed givens, withhold unavailable read
grants, and plan and execute the supported portion. The design makes no claim
about verifying a feed's authenticity or freshness.

Run the public author-side controls with the existing study suite. They use
the normal Python service API and the same sealed evaluator for Python and
ANCOP implementations. The nonsecret `firm_dispatch_cases.json` and control
implementations remain outside participant workspaces. For a real comparison,
the independent evaluator prepares and freezes unpublished matched task text,
input snapshots, cases, and evaluator revision in a private authoring checkout
before registration. A change variant can start from an identical frozen
implementation in all arms and remove one live feed. This isolates adaptation
work from implementing the original feature. Treat the published cases and
controls as calibration material for this study.

Record first and final correctness and time to the first independently correct
seal. Include discovery, tool use, test and repair time, and report censored
attempts at the common deadline. Record request and tool counts, cached and
uncached tokens, source-line changes, repair rounds, and regressions. Account
for contract creation and maintenance separately from per-task contract and
tool use. Apply the same functional and regression criteria to every arm.
Track valid ANCOP adoption separately from correctness, including attempts
with extra cost, worse outcomes, or no observed benefit.

## Goal and gap review

1. Restate the requested output, scope, allowed operations and acceptance
   conditions in terms of the business service.
2. Search the source and, when available, its catalog for callables and
   contracts. Inspect the declared inputs, available data and permissions.
3. Test whether the scoped capability combination can satisfy the task.
   In C, inspect the planning outcome, any diagnostics, the checked plan's
   bindings, and remaining checks.
4. Implement the missing behavior and wire the service. Independently execute
   behavior and regression checks on the resulting application.

For C, `ancl_support.probe(catalog, source)` accepts one ANCL goal in
`source` using import `use depot;`. It returns the original
`decision` (including plan, diagnostics and visits), `status`,
`observation`, and measured `compile_wall_ns`. The optional `grants`
and `limits` parameters apply to compilation. With a SAT outcome, use
`probe_result.execute(facts)` to run the checked plan with those same grants
and record the returned execution result and execution wall time. Pass
dynamic givens as ANCL `Value` objects. Compiler and runtime check scoped
bindings and declared predicates. Treat Python adapters and their source
labels as trusted fixture components.

| Diagnosis | Evidence required |
| --- | --- |
| Capability absent | Check the stated inventory of Python callables and contracts. A target without a declared producer is a catalog observation. Check existing unregistered functions before adding an implementation. |
| Semantics incompatible | Identify the incompatible version, nominal type, or depot/part attributes for the actual candidate. Check whether there is an already authorized conversion. |
| Constraint unsatisfiable | Keep the requested scope and specify the conflicting constraints or concrete failed precondition. A conditional SAT plan can fail a runtime quantity check. |
| Permission denied | Identify the missing grant or forbidden effect. A planning-only comparison with an explicit *hypothetical* grant can localize the cause. Production and fixture execution must use the authorized grants. |
| Search incomplete | Preserve `UNKNOWN` and its resource/fragment reason. Keep the missing-capability decision open. |
| Business semantics unexpressed | Document the required relation and supported fragment. Integer quantity checks, whole-pack rounding, JSON decoding, and the exact discount policy belong in Python and functional tests here. |

A bounded `UNSAT` excludes plans in the supplied catalog and planning
scope. The adapter returns `review_catalog_and_constraints` or the narrower
`no_declared_producer`. Semantic incompatibility, permissions, and business
rules still require inspecting the evidence. A `VERIFIED` flag from the
runtime would apply only to its recorded scope. Functional scoring uses the
service behavior.

## Register and calibrate

Use a full authoring clone, Python 3.11+, Git and Bubblewrap 0.9 on Linux
(x86-64 Ubuntu or WSL2 in this rehearsal). Keep the trial and input files in
an operator-owned directory outside the checkout. Set `ANCOP_BWRAP` if the
approved Bubblewrap binary is outside `PATH`. The CI job installs the
distribution package when needed. On Ubuntu 24.04 runners with restricted
user namespaces it loads Ubuntu's Bubblewrap-specific AppArmor profile,
keeping the host-wide restriction enabled.

The controller registers all requested task × A/B/C × repeat assignments
before any execution. It freezes the profile, fixture, exact task variant
text, contracts, adapter, onboarding files and engine pin. For each selected task, the
evaluator supplies `<task>.json` in an evaluator-owned criteria directory
outside the checkout. The manifest records the task and criterion SHA-256
digests and evaluation protocol `depot-sealed-v2`. Every arm, repeat and
checkpoint shares that task's evaluation identity. Only the digests and
protocol identifier enter the operator manifest. Each run has a unique
session ID and a fresh workspace. Setup is timed separately from the
budgeted run. The following profile and replay are synthetic.

```json
{
  "model": "synthetic-calibration",
  "reasoning": {"effort": "fixed"},
  "sampling": {"seed": 42},
  "budget": {"wall_seconds": 30, "tokens": 1000, "tool_calls": 10},
  "grader_timeout_seconds": 10,
  "case_timeout_seconds": 3,
  "control": {
    "tools": ["shell", "test"], "max_output_tokens": 20,
    "tool_wall_seconds": 3, "max_model_calls": 20, "max_retries": 1
  }
}
```

```json
[
  {"usage": {"input_tokens": 3, "output_tokens": 2}, "action": {"type": "submit"}},
  {"usage": {"input_tokens": 3, "output_tokens": 2}, "action": {"type": "finish"}}
]
```

```sh
python -B -m experiments.coding_study register /operator/trial --task stock-summary --repetitions 1 --profile /operator/profile.json --criteria-dir /evaluator
python -B -m experiments.coding_study calibrate /operator/trial stock-summary-A-1 --responses /operator/replay.json
python -B -m experiments.coding_study score /operator/trial stock-summary-A-1 --phase final --cases /evaluator/stock-summary.json
python -B -m experiments.coding_study summarize /operator/trial --phase final
```

The calibration source is an operator-provided replay, with tool argv and
usage receipts as synthetic inputs. `tool` actions select a frozen tool
kind (`shell` or `test`) and an argv list. The other actions are `submit`
(first declaration), `finish` (explicit final delivery), and `stop`
(no final delivery). An operator-side clock and append-only run journal
observe model requests, retry attempts, tool results, tests and submissions.
A transient failure with metered usage can be retried subject to budget.
Unknown usage is reported separately and stops further measured calls.

The calibration controller checks wall, attempt, Token and tool limits
before new work, passes a reduced per-request output ceiling, and adds
input and output usage after each response. A valid `submit` or `finish`
received within the wall limit at exactly the Token threshold is sealed
before the controller stops further model calls or tools. A response over
the threshold is handled as a budget cutoff. Input cost and provider
billing for interrupted calls can be unknown at dispatch. The Token budget
is a measured stop threshold.
Tool processes have a wall deadline and private PID namespace. A timed-out
process tree is terminated before the controller considers a checkpoint.

## Seal and evaluate

A live Codex declaration is the exact final assistant message
`DELIVERY: SUBMITTED` in a completed turn within the deadline. Shell output,
progress messages, and file contents carry no delivery authority. A first
declaration publishes `first.json` exactly once. A final delivery
publishes `final.json`. At a resource cutoff, modified work can be captured
with `declared: false` and a separate budget-exhausted outcome. A clean stop
without final delivery or an abnormal abort preserves the missing checkpoint.
The seals contain the monotonic timestamp, phase, assignment, and actual
files. Exclusive atomic publication keeps the first artifact in place.
The evaluator verifies the seal digest against the controller's receipt
before restoring it. It also rechecks the case file's raw-byte digest before
running any cases. A criterion mismatch returns a grader error without
reserving or replacing the checkpoint's score record. Aggregation rechecks
the trial, variant, criterion, protocol, profile, phase and seal identities
before counting a score. Records from trials registered before evaluation
freezing are ineligible for this protocol. Treat the operator and evaluator
stores as trusted.

Bubblewrap gives tools a writable `/work` for one participant. The granted
contract and engine files are read-only mounts. Candidate evaluation mounts
a verified snapshot read-only. Both use a separate user, PID, mount,
network and IPC namespace, disposable temporary storage, a cleared
environment, and only selected system runtime mounts. The trial store,
sibling workspaces, credentials, and evaluator directory are outside the
candidate mount. The host scorer sends one JSON request to the public
`candidate_entry.py` bridge per case and compares the result on the host.
Neither the case suite nor expected results nor final score logic is mounted
in the candidate. This boundary is tested on Linux and WSL2. Windows can
run the trusted rehearsal and initialization tests.

Each evaluator-owned JSON suite has nonempty `feature` and `regression`
lists. A case has an `id`, a `request` with a public service `operation`
and positional `args` after the catalog argument, and an `expected` object
with either `value` or an `error` class name. A request can include a
`snapshot` with `format` (`csv` or `json`) and string `data`. Decimal
results travel as `{"decimal": "4.70"}`. Expectations stay in the scorer.

The frozen profile gives every case its own execution limit. Its clock starts
when the sandbox acknowledges candidate startup. A separate overall watchdog
includes evaluator setup and scoring time after the criterion is accepted.
A true per-case timeout counts as an observed candidate failure. The overall
watchdog yields `grader_incomplete`, and a sandbox startup failure yields
`infrastructure_error`. Both contribute to the missing-observation bound.

Both `score` and the trusted public `grade` rehearsal emit JSON. Exit 0 is
correct. Exit 1 is an observed feature or regression failure. Exit 2 covers
budget exhaustion without a checkpoint, non-delivery, infrastructure
failure, grader errors, and incomplete grading. Missing or corrupt
run metadata is infrastructure failure. Missing or invalid judge inputs
are grader failures. Use the shipped `rehearsal_judge.py` only for trusted
public fixture rehearsal. For the formal trial, an independent evaluator
must freeze equivalent, unpublished variants, case inputs, expectations
and the judge revision privately before any model run.

## Actual agent interface and admission

Local Codex CLI 0.159.2 reported a ChatGPT sign-in. A metadata-only
`model/list` from its App Server advertised `gpt-6.1-terra` as default
and also listed `gpt-6.1-sol`, `gpt-6-astra`, `gpt-6-sol`,
`gpt-6-luna` and `gpt-5.6-luna`. This identifies selectable models.
Their execution, usage, and entitlement for this trial need a live check.
[Codex App Server](https://learn.chatgpt.com/docs/app-server)

`codex exec` supports explicit model and configuration overrides,
ephemeral sessions and JSONL events. `turn.completed` reports completed-turn
usage. The existing CLI's App Server also documents streamed usage events
and `turn/interrupt` over stdio. Keep Codex as the coding agent and record
the interface actually used, the received usage, observed tool events,
interrupted turns and any missing usage. Token and tool counts are
observations for the planned live calibration.
[Codex non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode)
· [Codex App Server](https://learn.chatgpt.com/docs/app-server)

After independent acceptance, run one calibration each for A, B and C on
the same model and reasoning configuration, followed by one bounded
cancellation check. Each arm gets a fresh session, an externally enforced
300-second wall deadline and at most two outer interaction turns. Record
when the first turn starts, any explicit deliveries, and the observed stop
time. Request cancellation at the deadline and verify the interrupted
terminal event and cessation of descendant tool processes. Terminate the
isolated worker if cooperative cancellation fails. Report missing usage
or uncertain provider cancellation separately from local termination.

Use the existing authorized Codex login in the trusted agent host. Keep
the login store and provider credentials outside the candidate's tool
mount and environment. Verify that the live agent and its tools can access
only the assigned study workspace and approved runtime resources, with
evaluator files and sibling runs outside that boundary. An independent
evaluator must freeze unpublished task variants and criterion digests
before the formal comparison. The offline sandbox checks establish the
candidate worker boundary. The live authentication, tool visibility,
metering and cancellation paths still need the authorized interface check.

## Record and analyze resources

| Record | Required observation |
| --- | --- |
| Run identity and status | Frozen manifest, replication ID, model revision, arm, task and environment. Status is complete, budget exhausted, candidate failure, or infrastructure/evaluator failure. Keep every planned assignment. |
| First and final snapshots | Time since start, submission digest, feature and regression verdicts. If there is no submission by the cap, record it explicitly. |
| Total resource use | End-to-end elapsed time and cumulative token usage (input, output, cache where observable), tool calls, model retries and test time for every run. Record absent measurements as null and distinguish them from observed zero. |
| Repair and maintenance | Record edits after first submission, operator interventions and failed regression case counts. Derive added/deleted source and test lines from the frozen snapshots. A later blinded follow-up change is needed for evidence about maintainability. |
| ANCL overhead | Sum planning/checking and runtime wall times, including unsuccessful attempts. Record visits and outcomes. Count setup and contract authoring and maintenance separately, including time paid once and time paid per reuse. |

First and final correctness use the predeclared assignment denominator. A
budget timeout without a correct snapshot remains in that denominator.
Report missing or grader-error assignments and give the lower/upper
correctness bounds with those assignments respectively treated as failures
and successes. Break out observed candidate failure, regression failure,
budget exhaustion, and infrastructure failure. Report time to first observed
correct delivery with unfinished attempts right-censored at their observed
stop time, together with full-budget success rates and total elapsed/resource
distributions for all attempts. Report first and final raw numerators and
denominators by arm and task. Use paired comparisons across matched
tasks/seeds. Six task families in one fixture give preparation evidence, with
causal and generalization claims reserved for the preregistered trial.

## Rehearse locally

```sh
python -B -m unittest discover -s tests -v
python -B -m unittest discover -s experiments/coding_study/tests -v
```

The study suite creates temporary fixture workspaces. Set `ANCOP_STUDY_TMP`
to the authorized scratch directory. Set `ANCOP_REQUIRE_ISOLATION=1` on Linux
to require the Bubblewrap checks. They exercise arm isolation, seals, budget
and retry handling, missing-grade accounting, and a detached descendant
terminated at timeout. The original fixture tests also verify a C composition
with the pinned engine and the distinction between UNKNOWN and UNSAT.

In the original six-task rehearsal, all 18 task/arm workspaces ran the same
public suite. Temporary hand-authored positive controls passed the task and
regression assessor in all 18 workspaces. The C dispatch control used a
checked ANCL plan through its Python service API. The assessor rejected 18
incorrect controls that still passed the public suite, and one additional
control that passed the task criteria with a broken regression. The trial
bundles contain neither the control patches nor the assessor. These figures
describe rehearsal coverage, with future model outcomes measured separately.

## 中文摘要

V0.3-A 在同一合成备件应用中设置六类任务，三组共享初始代码、业务说明、任务和预算。
B/C 的能力契约逐字节一致，C 可使用固定版本的编译、计划检查与执行工具，也可编写
Python。规划 `UNKNOWN` 记录为搜索未完成，能力缺失需结合实际代码和契约另行判定。
控制器已用回放响应验证预算、中止、重试及首次和最终封存。WSL2 的低权限隔离已用
合成探针验证，评分器在候选环境之外比较预期结果。缺失清单或判据和实际功能失败分别
记账。真实 Codex 调用、服务端计量及实际 Agent 隔离仍需单独验证，正式试验还需由
独立评价者冻结未公开任务与判据。
