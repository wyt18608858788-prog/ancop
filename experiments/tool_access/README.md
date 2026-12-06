# AI learnability and inventory tool access

017 asks whether a configured, discoverable ANCOP interface reduces the work
of learning a new tool library. It builds on the observed 016B entry-point
failure and preserves that experiment's score. The new business task uses
synthetic departmental inventory and makes recommendations only.

## Public interface

Python's package API and inspectable call signatures let an author start at a
known import and use a configured object. OpenAI's function-calling guidance
emphasizes explicit parameter meanings, useful examples and filling already
known arguments in code. 017 applies those ideas locally to an existing
resolver. [Python modules](https://docs.python.org/3/tutorial/modules.html) ·
[Python inspect](https://docs.python.org/3/library/inspect.html) ·
[OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling#best-practices-for-defining-functions)

- `ancl` exposes the authoring functions, resolver, value and error types at
  one import location. The application supplies `connect(stock, grants)`,
  which binds the selected stock catalog and executable effects once while
  retaining the passed authorization. Calls supply the target and scope.
- `Resolver.targets()` names declared producer targets. `describe(target)`
  gives its dimensions and payload plus candidate name, version, ports,
  requirements, verification clauses, effect, permission, present bindings
  and direct access denial. Optional descriptions are explicitly provided by
  the trusted host or by the selected function's docstring. These methods use
  the same validated catalog build as semantic lowering and perform no reads
  or planning. Direct metadata does not determine transitive feasibility or
  runtime data availability.
- `resolve` remains the call. `Resolution.result` and `.diagnostics` expose the
  existing outcome. The `execution` object still carries provenance, trace and
  evidence. Invalid goals raise `CompileError`. An unresolved plan returns
  `UNSAT` or `UNKNOWN`. `ResolutionExecutionError` preserves the `SAT` planning
  result and wraps the original `RuntimeErrorANCL` when execution fails.

Run the public example for connection, discovery, call and creation of an
independent display capability.

```sh
python -B -m examples.registered_inventory
```

The host still chooses trusted definitions and grants. Authors still declare
novel nominal types, cross-port scope relationships and business rules.
Documentation cannot create authority or prove a function's business behavior.

## Inventory contract

The shared `stock` fixture separates on-hand, committed, target and unreceived
incoming counts. Replenishment is `max(0, target - (on_hand - reserved))` for
exactly one depot, item and unit. When reservations exceed on-hand stock, the
negative net quantity is retained and the shortage includes those reservations.
Units `Each` and `Box` stay separated. Missing or invalid counts and denied
reads fail explicitly. No real inventory or purchase operation is present.

Both ANCOP arms use the stock catalog, an adaptation of the existing inventory
subtraction with a unit dimension, the same solver/checker/runtime and the
same unified pure capability authoring mechanism. The target stock and the
incoming stock have distinct nominal types. A uses an ordinary Python library
over those same data, permissions and net stock calculation.

## Frozen study

The order was B, A, C. The experiment fixed one new `gpt-6.1-terra` session,
low reasoning effort, one outer turn and a 300-second deadline per arm. Each
arm received an executable existing-tool and derived-display example, plus a
public smoke test calling the normal submitted `standard.replenishment`.
The smoke test verifies ordinary library reuse for A and the checked normal
plan for B and C. The frozen evaluation checks 14 business scenarios and a
separate perturbation in the normal entry. ANCOP execution must contain the
existing availability and target dependencies and a unified replenishment
capability. All three starter examples compiled and ran before model calls.
The criteria SHA-256 is
`a8add8cd69447467f8b9ab14f9ba83c30af899ec968e243828945b118cf7d7fe`.

## Observed result

All three sealed entries passed all 14 business cases and the normal-path
perturbation. The fixture's default recommendation was 20. Increasing the
existing availability result from 70 to 77 moved the normal entry's
recommendation to 13. Both ANCOP plans called the existing availability tool
and target reader, then the submitted unified `Replenishment` capability.
They preserved their checked warehouse, item and unit bindings, omitted the
incoming-stock reader, and returned `UNVERIFIED` with the three actual
inventory sources. This verifies scope and composition on the synthetic
inputs. It does not establish the truth of real inventory data.

| Metric | A · Python | B · existing ANCOP | C · optimized ANCOP |
| --- | ---: | ---: | ---: |
| Business cases / normal path | 14/14, pass | 14/14, pass | 14/14, pass |
| First observed import, existing call and supplied derived example (command number) | 4 | 5 | 5 |
| Delivery elapsed seconds | 59.436 | 81.551 | 91.569 |
| Completed commands / edits | 9 / 1 | 12 / 3 | 16 / 3 |
| Nonzero command exits | 5 | 4 | 5 |
| Commands involving study, interface or language documents | 2 | 2 | 2 |
| Cached / uncached input tokens | 119,936 / 21,706 | 239,232 / 27,040 | 218,752 / 28,159 |
| Output tokens | 1,630 | 2,513 | 2,750 |
| Interface guide / example source tokens | 77 / 114 | 155 / 269 | 146 / 231 |
| Submitted lines / source tokens | 14 / 108 | 37 / 321 | 19 / 224 |
| Warm default-call median (µs) | 8.50 | 1,369.05 | 1,353.35 |

Source counts use `tiktoken 0.12.0` and `o200k_base`. The delivery numbers
come from actual Codex turn totals and deduplicated tool events. Exact example
markers identify the observed command ordinal, with no per-event wall clock
record. Running the supplied example does not measure internal understanding.
The warm medians replayed each frozen arm's exact imports, fixture and
submission on Windows Python 3.14.3 after five warmups and 100 timed calls.

C exercised both discovery methods in the example, and the delivered code
used the public import, configured connection and direct result property.
Compared with B's delivery, C shortened the source by 97 tokens and removed
imports of three ANCOP internals and manual selection of catalog and effects.
C still wrote the dimensional contract, selected the existing two stock
types and preserved the domain rules. Its first confirmed existing call
occurred at the same command position as B, and its observed delivery took
longer with more commands. A used a familiar Python programming model over
the new fixture-specific library and needed the least authored source.

The package changes add 88 lines and remove 14 across four modules, and the
fixture-specific C connection is 13 lines. The study also adds 65 lines of
shared synthetic stock code, a 67-line B/C host and a 24-line Python comparator.
These costs are outside the session timers. The shared registry build keeps
discovery and compiler validation coupled. The study does not establish future
maintenance effort or a repeatable development-speed gain.

## Restricted Windows smoke test

The original supplied `smoke.py` failed in every agent's shell at
`unittest.mock` importing `asyncio` and `_overlapped` with `WinError 10106`.
This was reproduced independently for the reduced subprocess environment.
The starter interface examples had passed and the sealed evaluator ran
separately. The experiment retains its original smoke script and logs. The
repository provides an offline entry check without that import. It was
verified for all three sealed submissions under the same restricted host
profile and reduced subprocess environment after the experiment.

```sh
python -B -m experiments.tool_access A --check
python -B -m experiments.tool_access B --check
python -B -m experiments.tool_access C --check
python -B -m unittest discover -s tests
```

The `submissions` folders retain the actual three deliveries. The operator
stores the original B/C input snapshots, frozen judge, raw traces and a
replay script separately for review. This fixed-order single sample, including
the shared shell failure, supports an authoring-cost observation. It leaves
learning time, error recovery and delivery efficiency open for a repeatable
comparison.

## 中文摘要

三组均通过 14 项业务检查，并确认正式入口复用了现有工具。优化接口减少了 ANCOP 交付的
导入和配置代码，首次可观察到的调用命令位置与旧接口相同，完成时间更长。本次在三组中
都观察到一致的 Windows 冒烟脚本问题。复核保留原交付及评分，另行提供可执行的入口检查。
