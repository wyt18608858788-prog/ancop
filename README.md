# ANCOP Research Prototype V0.2

ANCOP (AI-Native Capability-Oriented Programming) is a ShengTai AI research
project on composing capability contracts into checked executable plans.
ANCL (AI-Native Capability Language) describes typed goals, capabilities and
constraints. The prototype uses Python 3.11+ and fictional finance, inventory
and service-capacity data.

## Run

```powershell
py -3 -B -m ancl check examples/finance.ancl
py -3 -B -m ancl compile examples/finance.ancl
py -3 -B -m ancl run examples/finance.ancl
py -3 -B -m ancl run examples/finance.ancl --replace step:2=beta.expense
py -3 -B -m ancl run examples/budget.ancl
py -3 -B -m ancl run examples/assets.ancl
py -3 -B -m ancl run examples/dynamic.ancl --facts examples/facts.json
py -3 -B -m ancl run examples/service.ancl --facts examples/service_facts.json
py -3 -B -m ancl.reference
py -3 -B -m unittest discover -s tests -v
py -3 -B -m experiments.planning
py -3 -B -m experiments.planning --baseline
```

Use `python3` in place of `py -3` on non-Windows systems. Use `--goal NAME`
for a program with several goals. `compile` displays the JSON Plan IR.
`check` reports the planning outcome, step count, obligation count and
search counters. Failed static decisions report `UNSAT` or `UNKNOWN` on
standard error. Exit 2 covers syntax, declaration, input and `UNSAT` errors.
Exit 3 indicates execution failure. Exit 4 indicates `UNKNOWN`.

The financial report contains `H1 Q1 Accrual CNY surplus=300.00`. The checked
numeric assertion is `VERIFIED` within the synthetic source model. Budget
spend is `700.00`, available inventory is `32` and service capacity is
`9`. These other outputs have no independent reconciliation. Use the
finance example with `--fault metadata`, `--fault reference` or
`--fault negative` to see separate output scope, reconciliation and
precondition failures. Use `check examples/finance.ancl --deny finance.reference`
or `check examples/rejected.ancl` to exercise authority and effect rejection.

## Implementation map

- [Language specification](LANGUAGE.md) defines declaration, planning, IR,
  authority and evidence semantics.
- [Reference architecture and experimental record](ARCHITECTURE.md) traces
  the research invariants and the results of the independent bounded oracle.
- `ancl/syntax.py` parses ANCL. `ancl/semantics.py` lowers declarations,
  resolves trusted bindings and defines the executable effect policy.
- `ancl/core.py` searches and emits plans. `ancl/ir.py` defines canonical IR.
  `ancl/checker.py` verifies plans separately from search.
- `ancl/runtime.py` executes the fixed graph. `ancl/evidence.py` defines
  value-scoped assertions and conservative origin propagation.
- `ancl/reference.py` directly implements the matched Python workflows.
  `experiments/` contains the independent model and reproduction commands.

## Matched Python comparison

Both paths use the same fixture values, business functions, permissions and
numeric reconciliation requirements. The Python path wires functions and
scope explicitly and does not invoke the ANCOP planner.

| Dimension | ANCL | Direct Python |
| --- | --- | --- |
| Constraint expression | Named ports, contract predicates and attributes in inspectable declarations | Typed values, functions and explicit guards |
| Plan construction | Planner chooses a producer and publishes a checked dependency graph | The reference author writes the call graph |
| Change surface | A new goal can reuse existing contracts. A new operation needs its contract and adapter | A new goal can reuse existing functions. Its call path is written explicitly |
| Replacement | Registered full-contract alternatives are rechecked before invocation | Provider injection with explicit constraints and lineage checks |
| Error detection | Known scope and authority errors may fail during planning. Payload and factual checks run at execution | Scope, authority, and payload checks run at the reference entry points and calls |

These are observed implementation differences. No time-to-change,
throughput or general superiority claim follows from the fixture comparison.

## 中文说明

ANCOP 研究如何把带业务语义的目标组合成可核验的执行计划。V0.2 用同一套
编译、计划检查和运行核心处理财务、库存与服务容量。虚构财务报告的
`VERIFIED` 仅指经过核验并投影到报告中的数值勾稽。独立 oracle 用于有限语料
对照，适用范围与未验证命题见研究记录。仓库的正式开放时间和许可证另行决定。
