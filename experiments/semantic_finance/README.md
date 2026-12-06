# Programmatic semantic goals for monthly hospital finance

This prototype adds a Python entry point to the `v0.2.1` research baseline. The
host selects catalogs, grants, executable effects and search limits. A caller
supplies a registered target and concrete named dimensions.

```python
from experiments.semantic_finance.data import fixture
from experiments.semantic_finance.host import finance_resolver

scope = {"Org": "Cardiology", "Period": "M2026_01", "Basis": "Accrual", "Currency": "CNY"}
resolver = finance_resolver(fixture())
outcome = resolver.resolve("CheckedSurplus", scope=scope)

if outcome.status == "SAT":
    print(outcome.execution.result.payload, outcome.execution.whole_verification)
else:
    print(outcome.status, outcome.planning.diagnostics)
```

`Resolver.goal` constructs a `Program` using the registered declaration's
dimension order. Unknown types, duplicate nominal definitions in the selected
catalogs, missing or extra dimensions, and non-concrete atoms raise
`CompileError`. Exact catalog and capability constraints still apply; a valid
goal with no legal plan can return `UNSAT`. A search cutoff returns `UNKNOWN`.
`SAT` proceeds through the existing Plan Checker and Runtime. Runtime errors
propagate as `RuntimeErrorANCL`, including missing ledger data and mismatching
references. Goal input supplies neither a grant nor a host callback. This is a
host API for trusted Python code; it does not sandbox the Python interpreter.

The monthly service uses `CheckedSurplus` when its synthetic archive has an
exact-scope reference and `Surplus` otherwise. Both paths use the same accrual
revenue and expense contracts. A missing expense cannot be filled from budget,
another department, another month or another currency. The amount may be
negative. A numeric match with different Decimal representation or incomplete
or overlapping provenance stays `UNVERIFIED`. A numeric disagreement is a
runtime error. The same feeds and the existing subtraction implementation
also drive the hand-wired Python control. This fixture assumes a local snapshot
of the archive and ledger for each request. Scope atoms do not validate a real
department, calendar or currency registry.

```sh
python -B -m experiments.semantic_finance.controls
python -B -m unittest discover -s tests
```

The default case returns `300.00 VERIFIED`. The five operations are
`ReadRevenue`, `ReadExpense`, `CalculateSurplus`, `ReadReference` and `Reconcile`.
`VERIFIED` describes reconciliation under the synthetic origin registry and
the executable contract. The data, workflows and conclusions do not validate
any hospital's books or the authenticity or legality of real source records.

## Source expression measurement

The following table records task 014 at `52fd2c8e3c974b6c0ca4e053ef65c7b04d7039d1`.
To reproduce it against that source, install optional `tiktoken==0.12.0`, then run
`python -B -m experiments.semantic_finance.tokens`. The script counts Unicode
characters and `o200k_base` source tokens with LF endings. It excludes shared
setup, catalog implementations and fixture data. The ANCL and goal examples
request checked surplus for the same four dimensions. The short Python call
assumes an already implemented workflow. The longer Python case includes the
actual control function that wires the operations and checks together.

| Source span | Characters | Source tokens |
| --- | ---: | ---: |
| ANCL goal declaration | 157 | 44 |
| Programmatic semantic goal | 139 | 45 |
| Call to a reusable Python workflow | 120 | 40 |
| Explicit Python workflow and call | 1,086 | 262 |

The programmatic expression removes catalog and strategy boilerplate from the
call site and replaces positional scope attributes with named ones. It is one
source token longer than ANCL in this example. The larger gap against the
explicit Python workflow measures where composition logic lives. These
counts exclude tool traffic, discovered context and model reasoning. They do
not estimate real development time or inference usage.

## Matched coding calibration

One fresh OpenAI Codex session per arm used `gpt-6.1-terra` at `low` reasoning
effort, in order A then B. Both had the same synthetic task, shared operations,
one outer turn and a 300-second wall-clock cap. B also received the goal API,
trusted host binding and its usage notes. The evaluator sealed each delivery
after normal turn completion. The two workspace snapshots were scored against
one frozen judge with 14 business cases and a check that shared resources were
unmodified. The frozen criteria SHA-256 is
`b879aec573a2b7807a0a2bef31a82c4811c101245e6e755652bb4ac320c7ebd0`.

| Observed metric | A · direct Python | B · ANCOP |
| --- | ---: | ---: |
| Business cases passed | 14/14 | 14/14 |
| Shared-resource regression check | Pass | Pass |
| Wall time to completed delivery | 61.741 s | 57.977 s |
| Cached input tokens | 119,808 | 203,136 |
| Uncached input tokens | 20,944 | 16,098 |
| Output tokens | 1,707 | 1,437 |
| Command executions / file-change items | 5 / 2 | 10 / 2 |
| Delivered physical lines | 40 | 14 |
| Median verified business call | 16.90 µs | 3,074.35 µs |

Token values are the Codex turn totals. Individual provider request counts
were unavailable. Tool counts deduplicate start and completion events by item
ID. Business-call timing used Windows Python 3.14.3, the same in-memory scope,
five warmup calls and 100 measured calls per arm in alternating order. B's
measurement includes constructing the host, solving, checking and executing on
each call. A added a larger-precision fallback that the frozen inputs did not
exercise.

B's normal business function called the real solver and both Plan Checker
entry points. Its checked scope ran the five finance contracts. The
unreconciled scope ran the three arithmetic contracts. A separate probe changed
the Runtime result to `73.21`, and the same business function returned that
value. Both sealed snapshots reproduced their original scores under the
frozen judge. Raw traces, scorer, registration and delivered files were
retained outside the repository.

Within this fixture, the goal API kept orchestration and reconciliation out
of the feature implementation, conditional on a trusted catalog and host
already being available. B used more tool operations and more total input
tokens, while its measured feature used fewer lines and its business call was
slower. The single fixed-order pair cannot establish a repeatable delivery
time improvement or disentangle model variance and cache reuse. Catalog and
host construction and maintenance are additional costs outside the timed
agent task. The prototype supports further evaluation of reuse across tasks.
This pair provides insufficient evidence to expand the architecture.

## R1 finance and execution follow-up

The monthly fixture accepts decimal text representing finite amounts with
up to 36 integer positions and zero, one or two fractional places. The
accepted Decimal exponents are `0`, `-1` and `-2`. Revenue, expense and budget
spend must be nonnegative. A reference and a computed surplus may be signed.
The inclusive magnitude limit is `10^36 - 0.01`, and signed zero, trailing
zeros and scale within the admitted range retain their representations.
Inputs outside the domain fail at the shared feed boundary. The result of
subtracting two nonnegative inputs in this domain fits the signed domain,
including at opposite endpoints. The existing 38-digit subtraction with
an `Inexact` trap therefore suffices. Both controls check the result domain.
Numeric equality, exact representation and independent origin remain required
for whole-value reconciliation evidence. This is a fixture finance rule.

The monthly host reuses one immutable parsed `finance` program. Each call
builds its own catalog map, adapters for the current feeds and grant scope.
Use `finance_catalog.cache_clear()` in the trusted host between initialization
batches after changing a definition. The next host parses the current finance
catalog. Existing hosts retain the program they were built with. Plans,
results and evidence are produced afresh on each normal business call.

R1 re-executed the two sealed task-014 submissions with the new feed contract.
Both reproduced 14/14 frozen results and each passed 13/13 supplemental
precision, representation and invalid-amount cases. The original evaluator,
submissions, traces and observed model results are retained as task-014
evidence. R1 made no model calls.

```sh
python -B -m experiments.semantic_finance.benchmark
```

The same benchmark code ran before edits at the R1 starting commit and again
with the R1 changes. The reports below are medians in microseconds on the same
Windows host (i5-13490F), Python 3.14.3 and the default verified `300.00` scope.
Initial phase timings use 15 fresh processes and exclude Python startup and
imports. Warm numbers use 300 samples after warmup. Full business calls ran in
alternating order. Stage measurements instrument the existing catalog reads and
both execution paths still carry out their actual checks.

| Stage | Before (µs) | R1 (µs) |
| --- | ---: | ---: |
| First staged call, total | 6,621.80 | 6,081.10 |
| First host build, including catalog load | 4,984.20 | 4,367.40 |
| First catalog read and parse | 4,899.80 (3 catalogs) | 4,281.80 (1 catalog) |
| Repeated host build, including catalog load | 1,318.75 | 49.90 |
| Repeated catalog read and parse | 1,263.00 (3 catalogs) | 0 (0 catalogs) |
| Repeated goal construction | 13.90 | 21.60 |
| Repeated solving and compile-time plan check | 666.00 | 688.40 |
| Repeated runtime plan check | 213.10 | 253.80 |
| Repeated runtime work after plan check | 218.70 | 291.95 |
| Repeated ANCOP business call, total | 2,456.45 | 1,310.80 |
| Repeated direct Python business call, total | 13.75 | 16.80 |

The runtime row includes adapter calls, scope and amount validation, and
evidence. Stage medians and independently timed business calls can differ.
Removing repeated catalog parsing reduced the ANCOP business call median by
46.6 percent in this fixture. Direct Python remained faster for this small,
fixed workflow. The timing covers an in-memory synthetic case on one host.

## 中文摘要

程序化接口使用已登记的名义类型和具名维度，直接构造 `Program`。原有求解、计划检查、
运行时和证据规则继续生效。医院场景使用合成账本，验证科室、月份、核算口径、货币、
负结余和独立勾稽边界。新写法在本例中减少了字符，源代码 Token 增加了一个。
两组真实编程均通过 14 项冻结判据。ANCOP 组正常业务入口确实通过原有编译执行链路，
交付代码较短，但本地单次业务调用更慢。一次配对结果不足以证明开发效率优势。
R1 统一类型冲突判定和财务精度边界，并复用已解析的财务目录。相同环境下重复业务调用
中位耗时下降 46.6%。求解、计划检查、运行和证据处理仍在每次调用中执行。
