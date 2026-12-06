# ANCOP · AI-Native Capability-Oriented Programming

**Make software creation accessible to everyone through AI.**

ANCOP is an open research project initiated and maintained by ShengTai AI.
We are exploring a programming paradigm designed primarily for AI and machines:
one in which AI can create, discover, invoke, compose, and adapt software
capabilities to meet human needs. People should be able to describe the tools
they need without having to become programmers.

Rather than merely adding AI to existing software workflows, ANCOP asks how
software itself can be designed for AI-native creation and use. Its goal is to
combine reusable, industry-aware tools with individual customization, while
preserving explicit semantics, constraints, and reliable execution.

ANCL (AI-Native Capability Language) is the experimental language and semantic
mechanism through which we investigate this vision. Existing programming
languages, libraries, and systems can remain useful implementations of
capabilities; ANCOP does not assume they must be replaced.

[Join the discussion](https://github.com/wyt18608858788-prog/ancop/discussions) ·
[Propose a use case or report a problem](https://github.com/wyt18608858788-prog/ancop/issues) ·
[Contribution guide](CONTRIBUTING.md) ·
[中文说明](#中文说明)

## Our research principles

- **AI-first:** evaluate language and capability design from the perspective of
  AI learning, generation, discovery, composition, and modification.
- **Explicit semantics:** distinguish business meaning, dimensions, constraints,
  authority, and evidence rather than relying on names or numeric types alone.
- **Standard foundations, personal tools:** reuse capabilities with clear
  contracts and applicable industry standards, while allowing users to adapt
  workflows, presentation, and business-specific extensions through AI.
- **Practice-driven research:** build small working prototypes, test against real
  needs using authorized data, investigate failures, and retain only useful
  mechanisms. Correctness and practical value matter more than novelty or
  token counts alone.
- **Open collaboration:** welcome ideas, domain knowledge, use cases, code,
  reproducible experiments, and criticism from anyone.

## A future open tool ecosystem

We envision an ANCOP Tool Store: an open catalog through which users and AI
can discover, use, combine, and adapt reusable software tools. This is a
research direction, not a currently available marketplace.

A tool should be useful on its own and composable when its semantics,
permissions, and contracts are compatible. Tools should document their inputs,
outputs, supported scope, applicable standards and versions, limitations, and
licenses. Users may customize or create new tools without silently changing
the meaning of existing standard capabilities.

We welcome contributors from healthcare, finance, education, surveying and
geospatial work, business, science, public services, and other fields. Domain
experts and ordinary users can contribute needs, examples, expected outcomes,
and feedback even without programming experience. Developers can implement
and improve tools, the ANCL language, compilers, planners, adapters, and
verification methods. Shared contributions require appropriate authorization;
private tools, data, and business software need not be made public.

We intend to grow the tool ecosystem through useful, tested contributions
rather than build a large marketplace before the underlying mechanisms have
demonstrated value. See [CONTRIBUTING.md](CONTRIBUTING.md) for participation.

## Current research status

**Public release:** [v0.2.1](https://github.com/wyt18608858788-prog/ancop/releases/tag/v0.2.1)
is an early research prototype, carrying forward the v0.2.0 technical baseline.
The Python implementation parses and resolves ANCL declarations, plans within
explicit search bounds, and emits versioned Plan IR with typed bindings and
check obligations. An independent plan checker validates the plan. The
runtime enforces supported effects and permissions, invokes registered
implementations, and records provenance and scoped evidence. The same core runs
synthetic finance, inventory, and service-capacity workflows.

**Research progress (2026-12-05):** the independently reviewed 014/R1 research
branch introduces a host-bound, named-dimension semantic goal API. In one
matched OpenAI coding experiment on synthetic hospital finance, both Python
and ANCOP deliveries passed 14/14 frozen business cases. The ANCOP delivery
used the actual solver and runtime and contained 14 physical lines versus
40 for Python. This conditional, single-task result does not establish a
repeatable productivity advantage; direct Python remained faster at runtime.
Follow-up work corrected order-dependent type conflicts, bounded the fixture's
financial precision contract, and eliminated repeated parsing of an immutable
catalog. The final branch passed 84/84 tests in independent validation.
These results are on a separate research branch, not in the v0.2.1 release:
[PR #6](https://github.com/wyt18608858788-prog/ancop/pull/6) ·
[experimental record and reproduction](https://github.com/wyt18608858788-prog/ancop/blob/07c543a40600bd4e79804495fc37f4e3c91b32d6/experiments/semantic_finance/README.md).

**Next research direction:** AI-native creation, discovery, composition, reuse,
and customization of standard tools across successive software tasks. Tool
Store infrastructure, broad industry interoperability, and production readiness
remain future work. We use OpenAI models as an initial research reference
while keeping core semantics and execution independent of any model provider.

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
- The v0.2.1 release does not include the programmatic goal API or the later
  model experiments. General LLM integration, production transactions,
  cross-system interoperability, and an external capability ecosystem remain
  future research directions.

Read the [language specification](LANGUAGE.md) for declaration semantics,
planning outcomes, IR, authority, and evidence. See [how to contribute](CONTRIBUTING.md)
to propose a hypothesis, report a reproducible counterexample, or improve a
comparison. Use [CITATION.cff](CITATION.cff) to cite the research prototype.

## License

Copyright © 2026 晟太人工智能科技（云南）有限公司 (ShengTai AI).

The ANCOP project materials authorized for release in this repository are
licensed under the Apache License, Version 2.0 (SPDX `Apache-2.0`). [Full license text](LICENSE)

## 中文说明

**让每个人都能借助 AI 创造自己需要的软件工具。**

ANCOP（AI 原生面向能力编程）是晟太人工智能科技（云南）有限公司（ShengTai AI）
发起和维护的开放研究项目。我们不是在传统软件体系上简单增加 AI，而是从人工智能
与机器的工作机制、复杂任务及未来软件生产方式出发，研究更适合 AI 学习、开发、
发现、调用、组合和修改软件能力的编程范式。

ANCL 是承载这一研究的实验性语言与语义机制。我们尊重并复用成熟语言及软件生态，
不以取代它们为研究目标。正确性、简单性、效率和实际价值优先，不为追求新颖而增加
复杂性。

### 标准工具与个性化

我们希望逐步建立开放的 ANCOP 软件工具生态（未来的 Tool Store）。工具应具有明确
的业务语义、输入输出、适用范围、权限、契约和许可，并根据适用的行业标准进行设计。
工具既能独立使用，也能在契约相容时自由组合。用户只需提出需求，AI 可以发现已有
工具、组合能力、开发缺失功能，并进行个性化修改；不能在未明确说明的情况下改变
标准业务含义。软件工具商店目前属于研究愿景，尚未作为正式产品发布。

### 欢迎各行各业共同参与

我们诚挚欢迎医疗、财务、教育、测绘、科研、办公、企业管理等各行业的开发者、
研究人员、专业人员和普通用户参与 ANCOP 的设计和完善。

即使不懂编程，也可以提出真实软件需求、业务规则、使用场景、预期结果和改进建议。
开发者可以贡献标准工具、能力契约、适配器、ANCL 语言及编译执行机制；研究人员
可以提出假设、复现实验和发现反例。我们希望每一项有价值的需求及工具贡献都能成为
下一次创新的基础。用户的私有工具、业务软件与数据不必公开；共享内容须取得合法
授权并遵守许可和隐私要求。

通过 [GitHub Issues](https://github.com/wyt18608858788-prog/ancop/issues) 提交需求或问题，
[Discussions](https://github.com/wyt18608858788-prog/ancop/discussions) 讨论设计与研究方向，
通过 Pull Requests 贡献代码和文档。详见[贡献指南](CONTRIBUTING.md)。

### 研究进展与边界

v0.2.1 是首次公开研究版本，沿用 v0.2.0 的科研实现。规划、独立计划检查与运行核心
已在虚构财务、库存与服务容量等有限场景中得到验证。014/R1 独立验收后的研究分支
实现了具名多维语义接口；一次合成医院财务编程对照中，两组均通过 14/14 项冻结
判据，ANCOP 的实际交付从 40 行缩短至 14 行。该结果不证明普遍的开发效率优势，
直接 Python 的运行速度仍更快。R1 消除了类型判定顺序依赖，统一了实验金额契约，
并减少重复目录解析，独立复跑 84/84 项测试通过。
详细记录见 [PR #6](https://github.com/wyt18608858788-prog/ancop/pull/6) 和
[014/R1 实验说明](https://github.com/wyt18608858788-prog/ancop/blob/07c543a40600bd4e79804495fc37f4e3c91b32d6/experiments/semantic_finance/README.md)。
这些研究成果尚未并入 v0.2.1 正式公开版本。

我们将在真实需求和可复现实验中不断发现不足、完善机制。当前以 OpenAI 模型作为
首要实验参考，核心语义与执行不绑定特定模型。下一步重点研究工具创建、发现、组合、
复用和个性化修改。有限实验不代表生产安全或普遍适用性，见
[架构与实验记录](ARCHITECTURE.md)及[语言规范](LANGUAGE.md)。

本仓库获授权公开的 ANCOP 项目材料采用 [Apache License 2.0](LICENSE)。
