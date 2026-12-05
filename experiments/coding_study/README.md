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
| **C** | B's exact contract bytes plus the pinned ANCL package and the thin `ancl_support.py` adapter. Python remains available for any task. |

The contracts contain structured signatures, scope parameters, permissions,
and bindings to the same Python functions. They contain no task-specific
goal, selected plan, patch, or assessor case. Provide the adapter interface
below only to C. Use the same tools and measurement policy elsewhere.

The B–A contrast estimates the benefit of packaging the available behavior as
structured capability information. It also captures cheaper discovery of that
information. All arms can retrieve repository context from the fixture. Record
which source files and business facts the participant found and when, to
interpret that mechanism. Separating the formatting effect from improved
retrieval or context quality would need a matched unstructured-context
ablation. The C–B contrast estimates the additional effect of access to the
planner, checker and runtime as a bundle. Actual use is recorded and remains
optional. Report cost and effect by task family as well as across all tasks.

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

## Prepare and score a run

Run the operator commands from a full authoring clone with Python 3.11+ and
Git. Create a profile JSON file outside the repository containing:

- `model` with the pinned model ID, plus `reasoning` and `sampling` objects
  for the full fixed inference settings and seed.
- `budget` with positive integer `wall_seconds`, `tokens`, and
  `tool_calls`, and a positive integer `grader_timeout_seconds` at the top
  level. Freeze these values before measuring any runs.

```sh
python -B -m experiments.coding_study prepare A dispatch-cost /trial-output/run-a --profile /operator/profile.json
python -B -m experiments.coding_study prepare B dispatch-cost /trial-output/run-b --profile /operator/profile.json
python -B -m experiments.coding_study prepare C dispatch-cost /trial-output/run-c --profile /operator/profile.json
python -B -m experiments.coding_study grade /trial-output/run-c --phase final --judge /evaluator/acceptance.py
```

Use new directories outside the authoring checkout and expose only each
run's `workspace/` to its participant. Each `run.json` records the task,
arm, common fixture and task hashes, contract hash where applicable, engine
pin where applicable, full starter hash, profile hash and local setup time.
Check matching fixture, task and profile hashes in each triplet. Match the
B/C contract hashes. Freeze the authoring commit, shared model instructions,
and exact interpreter and tool versions. Use a fresh model session and worker per run, with equivalent
initial tool configuration, no cross-run cache, history or answers, and
access limited to the assigned workspace. Predeclare all task/seed/arm
assignments and randomize arm execution order within task and seed. Start
every planned run or record its infrastructure failure.

The operator stores immutable first-submission and final-at-cap snapshots,
with the original run manifest and a `workspace/` directory in each. Seal the
first checkpoint at the first declared delivery. Continue only within the
fixed budget. The participant may use public tests and its own checks. Score
both snapshots after the run and keep evaluator output outside the participant
workspace. Supply the judge script from evaluator storage. The grader invokes
it with the candidate workspace path and task ID, and expects one JSON object
with `feature` and `regression` blocks. Each block has a boolean `passed`
and a `failures` list of case IDs or descriptions. The `grade` command exits
with status 0 when both
passed, 1 means an observed candidate failure, and 2 means a grader error.
The score records submission and judge hashes and independent grading time.

The included `rehearsal_judge.py` exercises sample acceptance conditions and
rejects the starter's missing or incorrect behavior. It is a public author
check. Before a model trial, an independent evaluator must derive and freeze
additional cases from the same task and business specs, keep their contents
private, and confirm they reject plausible wrong edits while passing correct
solutions. The launcher copies allowed input files and tracks identities.
For model-generated code, the operator must provide an isolated execution
environment with the candidate limited to its snapshot and the evaluator
controlling the test inputs and expected results. The local rehearsal is
for trusted fixture code. The future trial must address exposure to this
public study and its rehearsal cases, for example by selecting held-out
task variants with the same APIs and family definitions.

## Record and analyze resources

The independent run controller must enforce the profile limits and record
events from a monotonic clock, provider usage counters and tool logs. The
starter does not launch a model or enforce a provider budget. Freeze the
controller and score definitions before the real trial.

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
to the authorized scratch directory for the rehearsal. It checks arm parity
and isolation, the independent score boundary, and a real C composition using
the pinned engine, including the distinction between UNKNOWN and UNSAT.

In the implementation rehearsal, all 18 task/arm workspaces ran the same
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
首次和最终交付均依据功能和回归验收，记录失败和预算耗尽。当前只进行夹具与评估流程
自测，正式模型对照需先完成独立设计审查并冻结未公开验收判据。
