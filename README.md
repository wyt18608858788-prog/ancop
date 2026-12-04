# ANCOP Research Prototype V0.1

ANCOP（AI-Native Capability-Oriented Programming）研究 AI 如何发现并组合业务能力。ANCL（AI-Native Capability Language）是描述目标、能力和约束的实验语言。本原型验证结构化目标能否经确定性编译变成可执行计划。核心在 Python 3.11+ 标准库上运行，样本为完全虚构数据。

```powershell
py -3 -B -m ancl check examples/finance.ancl
py -3 -B -m ancl compile examples/finance.ancl
py -3 -B -m ancl run examples/finance.ancl
py -3 -B -m ancl run examples/finance.ancl --replace step:2=beta.expense
py -3 -B -m ancl run examples/budget.ancl
py -3 -B -m ancl run examples/assets.ancl
py -3 -B -m ancl run examples/dynamic.ancl --facts examples/facts.json
py -3 -B -m ancl.reference
py -3 -B -m unittest discover -s tests -v
```

非 Windows 环境可使用 `python3` 代替 `py -3`。多目标程序使用 `--goal NAME`。`compile` 显示步骤编号、绑定、依赖和待核验项。财务报告为 `H1 Q1 Accrual CNY surplus=300.00`，勾稽状态为 `VERIFIED`。预算支出为 `700.00`，库存可用量为 `32`，两者未做独立勾稽。

用 `run examples/finance.ancl --fault metadata`、`--fault reference`、`--fault negative` 分别复现输出属性错误、参考金额不一致和前置条件失败。用 `check examples/finance.ancl --deny finance.reference` 验证权限拒绝，用 `check examples/rejected.ancl` 验证外部效果拒绝。语法、编译与输入错误返回 2，运行时错误返回 3。`UNVERIFIED` 是带结果的明确状态。

语法及执行规则见 [LANGUAGE.md](LANGUAGE.md)。`ancl/syntax.py` 生成 AST，`ancl/core.py` 建立能力注册表和 Goal IR，反向求解并产生 Plan IR。`ancl/runtime.py` 执行计划。类型、能力、绑定 ID 在两个 ANCL 目录中声明。适配器、虚构数据和权限配置由演示宿主提供。

## 技术依据与取舍

| 方向 | 本原型采用的机制和边界 |
| --- | --- |
| DSL 与编译器 | 采用词法、递归下降、AST 分层。外层语法规模较小，暂无需解析器生成工具。参考 [LLVM Kaleidoscope](https://llvm.org/docs/tutorial/MyFirstLanguageFrontend/LangImpl02.html)。 |
| 语义类型、精化与统一 | 借用一阶统一的变量绑定与等式求解。只处理原子属性和有限契约谓词。精化类型文献说明了更强谓词验证的方向，V0.1 暂无谓词抽象或 SMT。参考 [Martelli–Montanari](https://ijcai.org/proceedings/1977/124) 和 [Liquid Types](https://doi.org/10.1145/1379022.1375602)。 |
| Design by Contract | 前置条件约束调用，后置检查约束返回值。资产仓的静态条件、非负金额和独立勾稽分别展示不同检查位置。参考 [Eiffel Design by Contract](https://archive.eiffel.com/doc/manuals/technology/contract/)。 |
| 自动规划与约束 | 从目标反向寻找生产者并求解输入，采用有界回溯与等式剪枝。通用 CSP 可作为将来有规模证据时的备选。参考 [Regression Planning](https://artint.info/3e/html/ArtInt3e.Ch6.S3.html) 和 [Planning as a CSP](https://artint.info/3e/html/ArtInt3e.Ch6.S4.html)。 |
| Effect System | 契约显式声明效果，编译和运行都检查白名单与权限。当前标签为受信声明，无 Koka 式效果推断与健全性保证。参考 [Koka](https://arxiv.org/abs/1406.2061)。 |
| IR 与运行时验证 | 从 AST 显式降低到目标和含数据依赖的可检查计划，运行时核验实际值。参考 [MLIR Language Reference](https://mlir.llvm.org/docs/LangRef/) 的 IR 分层思路。 |

## Python 对照观察

`ancl/reference.py` 手工组织同一批业务函数和测试数据，拥有结构化供应商接口、范围与数据约束、权限检查和同一独立参考数据。测试比较两种路径的报告、预算和库存结果，并覆盖参考实现对四维错配、缺权限和勾稽失败的拒绝。

| 维度 | ANCL | 普通 Python |
| --- | --- | --- |
| 契约 | 具名端口、统一变量、效果和验证条件可由编译器读取 | 类型化数据和显式校验函数可直接导航和调试 |
| 依赖 | 从目标和注册表自动求得，Plan IR 可检查 | 调用由函数组织，路径短且容易阅读 |
| 约束复用 | 不同能力共用统一与输入输出验证 | 业务函数共享校验器，可表达复杂条件 |
| 供应商替换 | 版本化契约、运行时再检查及实际调用记录 | 依赖注入同样能换供应商，契约由接口和校验落实 |
| 发现错误 | 已知错配、缺生产者和效果在编译发现，运行时保留真实数据验证 | 因手工工作流已固定，动态数据错配在调用时发现 |
| 扩展业务 | 目标变化可能只改 ANCL。新领域需声明和适配器，库存案例无需改编译器 | 复用校验器和适配器，新增或调整工作流函数 |

这些是小样本的行为与维护差异，尚无吞吐、成本或开发效率测量。反向搜索存在规模上限，首个可行计划不保证最优。当前未评估 LLM 目标生成、真实数据集成、未知事实下的运行时重规划、跨版本契约兼容性及组织级生产授权。下一步适合用第三个业务域构建增长的候选目录，测量搜索失败率并核对选中计划与独立人工基准是否一致。
