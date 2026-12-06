# Standard finance tools and custom reports

This research fixture studies two consecutive requests over the same project.
The first asks for a reusable monthly operating-surplus comparison against the
same calendar month of the previous year. The second asks for a Chinese
department operations report that keeps the original tool and adds revenue and
expense changes. Standard here describes a shared business contract in the
experiment. All inputs are synthetic.

## Shared contracts

Both arms use the existing monthly finance feeds and surplus logic. The new
scope binds `Org`, `CurrentPeriod`, `ComparisonPeriod`, `Basis` and `Currency`.
An adapter validates the calendar relationship and accrual basis. The ledger
keys then retain the same department, basis and currency for both periods.
Missing rows fail explicitly. A year-over-year comparison uses the raw
surpluses of the two periods. The independently sourced archive belongs to a
separate reconciliation operation.

All deltas use current minus comparison. Two individually valid signed
surpluses can differ by up to `2 × (10^36 − 0.01)`, which fits 37 integer and two
fractional positions. The shared difference operation uses a local 39-digit
Decimal context with an `Inexact` trap. The existing 36-integer-digit input
contract and the ANCL `decimal` type keep their original meanings.

The ANCOP arm can register a pure tool over the existing finance host. The
extension helper binds registered callbacks to declared implementations and
retains the host's grants, allowed effects and search limits. The standard and
report contracts may reference existing nominal types without restating their
definitions. ANCL expresses the typed parameter relationships between ports.
The calendar rule is evaluated at the application boundary in both arms.

## Study protocol

Each arm received the shared data and operations. The ANCOP arm also received
the directory registration helper, language spec and short tool usage
instructions. Both arms had one turn of `gpt-6.1-terra` with `low` reasoning and
a 300-second external deadline per run. Run order was `A1, B1, A2, B2`. Only an
arm with an accepted first delivery was eligible for a follow-up. The second
session started fresh with that arm's sealed source, existing resources and
the new request. The shared starting resources and the first-round
implementation were protected by content comparison.

The frozen judge checks 14 scope and business scenarios per feature, including
both signed limits of the difference domain, unrelated archive data, wrong
periods, wrong basis and missing data. It also tests reuse by perturbing the
result of the earlier tool. For ANCOP it traces the registered implementation
through the normal Plan IR and Runtime. The criteria identity is
`dbdd66c6f031da199af85d4a874610f2b1bf61abae16f496a5956ecef111aaa9` (SHA-256).

## Observed results

All four planned model turns delivered code. Both standard tools scored 14/14
in round one. Both reports scored 14/14 in round two, and both carried standard
tools reproduced 14/14. Each second-round source snapshot retained its first
implementation byte for byte. The sealed source is in `submissions/A` and
`submissions/B`.

| Session | Correct delivery (s) | Cached / uncached input tokens | Output tokens | Commands / changes | Added lines |
| --- | ---: | ---: | ---: | ---: | ---: |
| Python standard | 47.013 | 133,632 / 7,584 | 993 | 8 / 1 | 17 |
| ANCOP standard | 66.803 | 191,616 / 31,008 | 2,260 | 10 / 1 | 47 |
| Python report | 40.103 | 104,576 / 7,831 | 987 | 7 / 1 | 30 |
| ANCOP report | 62.520 | 152,576 / 8,490 | 1,959 | 8 / 1 | 50 |
| Python total | 87.116 | 238,208 / 15,415 | 1,980 | 15 / 2 | 47 |
| ANCOP total | 129.323 | 344,192 / 39,498 | 4,219 | 18 / 2 | 97 |

Counts come from the Codex turn totals and deduplicated tool items. Command
counts include failed attempts. Individual provider request counts were not
available. Added lines include executable code, comments and capability
catalogs. They exclude the 59-line shared fixture and arithmetic module, the
28-line ANCOP registration helper and its six-line interface guide. These
setup and maintenance costs also fall outside the timed model turns.

The Python report imported and called its earlier `surplus_change` function.
The ANCOP report reused `CompareSurplus@1` with `standard.compare` from its
sealed earlier source. The checker accepted the report plan containing this
dependency and the explicit current/prior revenue and expense inputs. For
both arms the reuse probe changed the earlier result from `100.00` to
`107.00`, which changed the report's surplus line. The ANCOP trace kept
`UNVERIFIED` and used no reference archive capability. In the default scope,
both reports produced `100.00`, `50.00` and `-50.00` for surplus, revenue and
expense changes respectively.

## Run the submissions

From the repository root, each command imports one arm's actual delivery in
a separate process.

```sh
python -X utf8 -B -m experiments.standard_tools A standard
python -X utf8 -B -m experiments.standard_tools A report
python -X utf8 -B -m experiments.standard_tools B standard
python -X utf8 -B -m experiments.standard_tools B report
python -B -m unittest discover -s tests
```

Append `--measure` to any of the first four commands to time that feature.
On the same Windows i5-13490F host with Python 3.14.3, five warmups and 100
calls per feature gave median latencies of **14.70 / 1,730.70 µs** (Python /
ANCOP) for the standard tool and **29.95 / 2,787.40 µs** for the report.
Timing includes each invocation of the actual business entry. ANCOP reparsed
its newly authored extension catalogs per call. The report plan also made
eight distinct ledger reads across the direct report inputs and its surplus
dependency. The engine preserves separate observations under its current
contracts. Timings describe a single in-memory fixture.

The study observed actual tool discovery and reuse in both arms. ANCOP made
the dependency and the distinct periods visible in the checked plan. Python
also avoided duplicating the original calculation. For these two requests,
ANCOP required more elapsed development time, tokens and source, and the
second-round result does not show an efficiency gain over direct Python
reuse. The fixed-order single pair cannot isolate repeatable effects from
model behavior and cache state. The sealed artifacts, criteria and raw model
traces are retained by the operator outside the repository.

## 中文摘要

普通 Python 和 ANCOP 都完成了可独立运行的同期结余工具和中文运营报告。两组报告
均复用第一轮实现，报告与标准工具各通过 14 项场景。ANCOP 提供了可检查的具名期间
绑定和组合证据，本次两轮累计开发成本和执行耗时均高于 Python。
