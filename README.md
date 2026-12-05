# ANCOP · AI-Native Capability-Oriented Programming

ANCOP is an open research project initiated and maintained by ShengTai AI. It
explores AI-native capability-oriented programming, semantic contracts, dynamic
compilation, and verifiable execution. It asks whether
programs that declare a goal, the meaning of their data, and constraints on
permitted capabilities can produce execution plans that are easier to inspect,
check independently, and adapt when implementations change. The research also
asks where explicit orchestration remains simpler.

ANCL, the AI-Native Capability Language, is the experimental language for these
goals, capability contracts, constraints, and execution relationships. V0.2.1 is
the first public research release and carries forward the technical implementation
from the v0.2.0 research baseline. The Python prototype has been evaluated on
bounded, synthetic cases.

The prototype parses and resolves ANCL declarations, plans within explicit
search bounds, and emits versioned Plan IR with typed bindings and check
obligations. An independent plan checker validates the plan. The runtime
enforces the supported effects and permissions, invokes registered implementations,
and records provenance and scoped evidence. The same core runs synthetic finance,
inventory, and service-capacity workflows.

## Walk through a quarterly finance goal

Run these commands from a full repository checkout. On Windows, select Python
3.11 or 3.14 with the Python launcher. These examples use 3.14. On other systems,
use the corresponding `python3` interpreter. The prototype uses Python 3.11 or
newer syntax and the standard library. The CI matrix covers 3.11 and 3.14.

```powershell
py -3.14 -B -m ancl check examples/finance.ancl
py -3.14 -B -m ancl compile examples/finance.ancl
py -3.14 -B -m ancl run examples/finance.ancl
```

**Goal.** [The finance example](examples/finance.ancl) requests a report with
a fixed organization, quarter, accounting basis, and currency. The goal permits
pure operations and reads.

```ancl
use finance;
goal Quarterly {
    output: Report<H1,Q1,Accrual,CNY>;
    allow: pure, read;
    resolve: registry;
    compose: auto;
}
```

**Capability contract.** [The finance catalog](ancl/catalogs/finance.ancl)
defines `Reconcile@1`. Its input and output attributes bind the same scope
parameters. It declares checks for the calculated surplus and reference amount.

```ancl
capability Reconcile<O,P,C>@1 {
    input {
        surplus: Surplus<$O,$P,Accrual,$C>;
        reference: Reference<$O,$P,Accrual,$C>;
    }
    output result: CheckedSurplus<$O,$P,Accrual,$C>;
    effect: pure;
    verify unchanged(result, surplus);
    verify equal(result, reference);
}
implement Reconcile@1 = finance.reconcile;
```

**Plan IR.** `check` reports `SAT` for the default fixture, with six steps and
sixteen runtime check obligations. `compile` emits JSON with schema
`ancl.plan.v0.2`. The plan binds the calculated surplus and the archive
reference to the named inputs of `Reconcile@1` (`step:5`). It records the
selected implementations, contract digests, and check obligations.

**Runtime and evidence.** `run` executes the checked plan and returns
`H1 Q1 Accrual CNY surplus=300.00`. Under the registered synthetic lineage,
the reconciliation assertion applies to the report's `surplus` field with
value `300.00`. The result records `verification_scope: "fields"` and
`whole_verification: "UNVERIFIED"`. Inspect `evidence` and `trace` for the
assertion's target, dependencies, and correspondence.

### More examples

```powershell
py -3.14 -B -m ancl run examples/finance.ancl --replace step:2=beta.expense
py -3.14 -B -m ancl run examples/budget.ancl
py -3.14 -B -m ancl run examples/assets.ancl
py -3.14 -B -m ancl run examples/dynamic.ancl --facts examples/facts.json
py -3.14 -B -m ancl run examples/service.ancl --facts examples/service_facts.json
py -3.14 -B -m ancl.reference
```

The replacement example exercises a registered alternative under the same
contract. The budget, inventory, and service fixtures yield `700.00`, `32`,
and `9` respectively, without independent reconciliation.

```powershell
py -3.14 -B -m ancl run examples/finance.ancl --fault metadata
py -3.14 -B -m ancl run examples/finance.ancl --fault reference
py -3.14 -B -m ancl run examples/finance.ancl --fault negative
py -3.14 -B -m ancl check examples/finance.ancl --deny finance.reference
py -3.14 -B -m ancl check examples/rejected.ancl
```

The fault cases demonstrate execution rejection (exit 3). The last two
commands demonstrate planning rejection (exit 2). Exit 2 also covers syntax,
declaration, and input errors. Exit 4 reports `UNKNOWN` when a planning
decision exceeds the supported bounds. Use `--goal NAME` to select a goal in a
program with multiple goals.

## Reproduce the research

```powershell
py -3.14 -B -m unittest discover -s tests -v
py -3.14 -B -m experiments.planning
py -3.14 -B -m experiments.planning --baseline
py -3.14 -B -m experiments.r1
py -3.14 -B -m experiments.r1 --baseline
py -3.14 -B -m experiments.r2
py -3.14 -B -m experiments.r2 --baseline
```

Use a full Git clone for the baseline commands. They load source from fixed
historical commits. The planning experiment uses an independent bounded
reference solver for the repository's reconstructed and generated corpora.
The R1 and R2 experiments vary candidate and port ordering around specific
search failures. The [architecture and experimental record](ARCHITECTURE.md)
documents the case counts, scope, and the distinction between the reconstructed
corpus and the separate historical evaluation. GitHub Actions runs the
regression suite and the experiment commands on Python 3.11 and 3.14.

## Compare with direct Python

The [Python reference](ancl/reference.py) uses the same fixtures, business
functions, permissions, and numeric reconciliation requirements. Its call
graph is written explicitly and independent of the ANCOP planner.

| Research dimension | ANCL | Direct Python reference |
| --- | --- | --- |
| Constraint expression | Named ports, contract predicates, and semantic type attributes | Typed values, explicit guards, and functions |
| Plan construction | Selects producers and emits a checked dependency graph | The author wires the call graph |
| Changes and replacement | Goals can reuse registered capabilities; replacements are checked against the contract | Workflows can reuse functions; the author wires calls and checks injected providers |
| Error discovery | Known scope and authority errors can fail during planning | The workflow checks scope and authority at entry points and calls |
| Execution | Runtime checks inspect actual values, bindings, and evidence | Explicit Python checks inspect values and provenance |

A fair comparison holds rules and input data fixed. Change effort and
throughput have yet to be measured across representative workloads.

## Research limits

- Planning is bounded. `SAT` identifies a checked plan, `UNSAT` excludes
  plans within the supported search model, and `UNKNOWN` preserves unresolved
  cases. Finite oracle agreement gives evidence about the exercised corpus.
- Execution assumes a trusted host registry and registered source roots.
  The fixtures exercise scoped evidence transfer under those assumptions.
  Real-world data authenticity and production safety remain outside the
  evaluation.
- LLM integration, production transactions, cross-system interoperability,
  and an external capability ecosystem are future research directions.

Read the [language specification](LANGUAGE.md) for declaration semantics,
planning outcomes, IR, authority, and evidence. See [how to contribute](CONTRIBUTING.md)
to propose a hypothesis, report a reproducible counterexample, or improve a
comparison. Use [CITATION.cff](CITATION.cff) to cite the research prototype.

## License

Copyright © 2026 晟太人工智能科技（云南）有限公司 (ShengTai AI).

The ANCOP project materials authorized for release in this repository are
licensed under the Apache License, Version 2.0 (SPDX `Apache-2.0`). [Full license text](LICENSE)

## 中文说明

ANCOP 是晟太人工智能科技（云南）有限公司（ShengTai AI）发起和维护的开放研究
项目，研究能否从带业务
语义的目标、能力契约与约束出发，动态生成可检查、可替换的执行计划。ANCL 是表达
这些目标、契约、约束与执行关系的实验性语言。

v0.2.1 是首次公开研究版本，沿用 v0.2.0 的科研实现。同一套规划、独立计划检查和
运行核心处理虚构的财务、库存与服务容量场景。
财务示例中的 `300.00` 验证只适用于报表的 `surplus` 字段及其已登记来源条件。
有限实验的复现方法、适用范围与未验证命题见 [架构与实验记录](ARCHITECTURE.md)。
欢迎提出可检验的研究假设、可复现反例和公平对照实验。本仓库获授权公开的 ANCOP
项目材料采用 [Apache License 2.0](LICENSE)。
