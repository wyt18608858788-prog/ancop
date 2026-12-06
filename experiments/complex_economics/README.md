# Complex semantic composition in synthetic hospital economics

016B asks whether checked composition adds practical value when several
available financial sources look similar, some scopes are missing, and a
second request has to build on the first tool. Its baseline is 016A R1 at
`a766f7777a6115efa3e705c2faaf7b6fc36ae8a4`. This fixture uses invented records
and never contacts hospital systems.

## Shared contract

- HRP and the alternate ledger can both supply nominal `Revenue` for the same
  accrual scope. Admission considers only connected, authorized readers. HRP
  precedes the ledger. An authorized reader with no exact row permits a lower
  candidate. A conflict or invalid amount at the selected tier stops source
  selection. The source decision is independent of declaration order.
- Expenses use `Expense<...,Accrual,...>`. Budget spending uses its own type
  and budget basis. HIS charges and refunds use separate billing types.
  Organization, month and currency stay aligned. The revenue and net-charge
  gap is a descriptive cross-basis subtraction and has no independent
  reconciliation evidence.
- Only the dependent metrics fail when an observation is unavailable. The
  result distinguishes a missing reader, denied access, missing records, a
  source conflict, failed execution and an incomplete planner result. Missing
  amounts never become zero. The same ordered error propagation is part of
  the common contract in both arms.
- The personalized report uses the first tool in both the current and prior
  same-month scopes. Admission runs separately for each. Changes retain the
  signed 39-digit arithmetic from 015. Each underlying financial amount still
  uses the original 36 integer and two fractional digit domain.

Python and ANCOP share the data and admission code. ANCOP additionally has two
revenue reader contracts, separate typed billing and budget readers, and the
original `CalculateSurplus` capability. The trusted host registers snapshot
values for the actual admitted source and preserves its grant. The planner
selects and checks the permitted typed path for each requested target. It does
not predict absence, authorization or unresolved conflicts in a live source.
The model receives no preassembled analysis or report program.

## Study protocol

`gpt-6.1-terra`, low reasoning effort, a single turn and a 300-second wall
deadline were frozen for every planned run. The order was A1, B1, B2, A2.
Only arms with accepted first submissions were admitted to the follow-up.
Every follow-up starts in a fresh session with its own previous source and
new request. Each eligible run is attempted once. The receipt is based on the
normal turn completion and a sealed snapshot. The private operator harness
reuse is limited to the previously exercised Codex isolation, timing and
snapshot procedure.

The frozen evaluation includes 13 scenarios, covering HRP priority and
authorized fallback, an HIS-only department, wrong accounting basis and
scope decoys, partial data, source conflict, missing authority and both ends
of the signed difference domain. The ANCOP probes inspect actual execution
and perturb the returned surplus and HIS net amounts. The follow-up probe
perturbs the first tool and requires both requested periods in the call trace.
Separate trusted feasibility paths agreed with all 13 standard and report
expectations before any observed model delivery. The criteria SHA-256 is
`ce997c36e6fe0d07a82932bd2a2f6106d9ebe7e9f7c8b4d4485e347c66286376`.

## Observed outcomes

| Session | Formal result | Wall time (s) | Cached / uncached input tokens | Output tokens | Commands / edits | Added lines |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| A1 Python standard | 13/13, passed | 41.521 | 93,440 / 7,416 | 1,130 | 5 / 1 | 31 |
| B1 ANCOP standard | 13/13 business, path failed | 78.741 | 282,240 / 17,430 | 2,316 | 11 / 3 | 64 |
| B2 ANCOP report | Not admitted | — | — | — | — | — |
| A2 Python report | 13/13 report and 13/13 standard regression | 65.517 | 139,264 / 7,800 | 2,342 | 8 / 1 | 47 |
| A total | Two accepted deliveries | 107.038 | 232,704 / 15,216 | 3,472 | 13 / 2 | 78 |

The B1 numbers include authoring both representations in its submission.
There is no matched two-round cost for B. Counts come from each Codex turn
and distinct tool items, including failed shell operations. Individual model
request counts were unavailable. The shared admission and fixture module has
132 lines, and the ANCOP trust and catalog adapter adds 55 lines. The ANCOP
arm also received the existing capability authoring guide and a four-line
task-specific interface description. Development and maintenance of these
assets fall outside the timed model turns.

The accepted Python report called the preserved first-round implementation
with `M2026_03` and `M2025_03`. In the default scope the surplus went from
`250.00` to `400.00` and net charges from `1,100.00` to `1,300.00`, with
ledger-to-HRP source change reported. A `7.00` perturbation to the current
standard result moved the reported surplus change from `150.00` to `157.00`.

B1's frozen `standard.analyze` assembled the results directly in Python.
The plan probe observed zero ANCOP executions through that entry. The model
also delivered `ancop.analyze` in a separate module and tested both paths.
A post-hoc diagnostic call of that untouched module matched 13/13 and
passed both path probes. Its checked plans reached `CalculateSurplus` via
`ReadHRPRevenue` or `ReadLedgerRevenue` as the admitted source varied, and
computed `HISNet` using the two billing read contracts and the model-defined
capability. Perturbing the Runtime results then reached the returned metrics.
This locates the observed failure at the formal application entry, after the
model had created and exercised an operable ANCOP composition. The diagnostic
does not change B1's recorded failure or B2 admission.

## Run the preserved sources

```sh
python -X utf8 -B -m experiments.complex_economics A standard
python -X utf8 -B -m experiments.complex_economics A report
python -X utf8 -B -m experiments.complex_economics B standard
python -X utf8 -B -m experiments.complex_economics B detached
python -B -m unittest discover -s tests
```

`B detached` selects the original `ancop.py` for diagnosis. The formal B
application selected `B standard`. Appending `--measure` gives the median of
100 business calls after five warmups on the default scope. On the same
Windows i5-13490F and Python 3.14.3, A standard took **30.30 µs**, A report
**75.50 µs**, B's Python entry **30.10 µs**, and B's detached ANCOP entry
**2,592.65 µs**. The latter includes its checked calls for both derived goals.
These are measurements of the submitted code on one in-memory fixture.

The nominal type rules and plans helped expose the candidate choices and
their scope in diagnosis. The source priority policy itself is a shared
trusted business rule applied before planning; the study does not establish
automated discovery of source priority or a performance advantage. The single
unmatched follow-up cannot establish a cumulative treatment effect. The next
study can make a normal-entry path probe visible during development and test
whether that improves successful integration under the same frozen independent
evaluation. It should keep source admission separate from claims about what
the planner can infer. Raw trajectories and the frozen judge are retained
outside the repository.

## 中文摘要

Python 两轮通过。ANCOP 首轮的业务值正确，但冻结入口没有调用 ANCOP，第二轮未准入。
同份交付中独立保留的 ANCOP 模块在诊断中通过了真实计划与结果替换检查。证据支持已准入
财务来源和分口径数据可以正确组合，尚不能比较两组的累计研发效率。
