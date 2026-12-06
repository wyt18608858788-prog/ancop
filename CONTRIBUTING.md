# Contributing to ANCOP

ANCOP is open to developers, researchers, domain professionals, and people
who simply want better software. You do not need to know how to program to
participate. We welcome testable research hypotheses, reproducible
counterexamples, language semantics research, compiler and planning algorithms,
fair comparisons, improvements to code or documentation, and practical tool
proposals from any industry.

## Choose how to participate

| Contribution | Where to start |
| --- | --- |
| Real software needs or missing tools | Describe the goal, inputs, expected outputs, constraints, and examples in an Issue |
| Industry knowledge | Explain applicable rules, scope, terminology, and relevant standard versions or authorized references |
| Language or framework design | Discuss a concrete proposal, alternatives, and how it could be tested in Discussions |
| Reusable software tools | Propose a tool and its contract; submit a small, working implementation and focused tests in a Pull Request |
| Research and verification | Provide reproducible experiments, counterexamples, performance results, or documentation improvements |

Start at [Issues](https://github.com/wyt18608858788-prog/ancop/issues) or
[Discussions](https://github.com/wyt18608858788-prog/ancop/discussions).
Use a pull request for concrete changes. A useful contribution can be a short
description of a real problem; it need not begin with an implementation.

## Help build the future tool ecosystem

The ANCOP Tool Store is a planned open tool catalog, not a live marketplace.
Early contributions may be small tools or examples in the repository. We
particularly welcome useful, independently callable capabilities that can
participate in larger workflows.

For a tool proposal, explain what it does, who needs it, and why it belongs
in a reusable tool rather than a one-off application. Include the input and
output meanings, dimensions, assumptions, permissions/effects, limitations,
and applicable standards (with versions and references where available).
Identify the license and provide synthetic examples and focused checks.
Prefer reusing existing capabilities. Show how the tool can be composed or
customized without silently changing standard semantics or breaking existing
consumers. A tool need not be written entirely in ANCL.

Use applicable industry standards where appropriate; do not claim compliance
or certification that has not been established. Research prototypes should
be labeled as such. Do not upload restricted data, customer records, or
proprietary implementations without authorization.

## Propose and reproduce

- Use an issue or discussion to describe the claim, its scope, and what
  evidence would refute it. For a defect, include the expected and observed
  behavior and the smallest synthetic example that preserves the problem.
- Record the commit or tag, Python version, platform, commands, and configuration.
  For generated experiments, include the seed, denominators, and failing cases.
  Identify separately measured outcomes and proposed guarantees.
- Keep comparison rules, inputs, and verification conditions aligned. Report
  differences and limitations even when they favor the comparison system.
- In a pull request, explain the change and its evidence. Run the relevant
  [reproduction commands](README.md#reproduce-the-research) and report them.

## Rights and confidentiality

Submit only material you are authorized to contribute and share. Identify any
third-party material, its source, license, and required notices before
proposing its inclusion. Use synthetic data. Keep personal data, credentials,
customer or hospital records, and restricted source or documents out of issues,
discussion posts, patches, and logs.

ANCOP uses the Apache License, Version 2.0. Submit contributions you have the
right to make under those terms. Use the standard GitHub issue, discussion, and
pull request workflow. [Project license](LICENSE)

Follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## 中文说明

欢迎各行各业的开发者、研究人员、专业人员与普通用户共同参与 ANCOP。
不懂编程也可以贡献：提出实际软件需求、说明业务规则、提供合成使用场景和预期
结果，反馈已有工具的不足。开发者可以参与 ANCL 语言、语义契约、编译器、规划器、
运行时、验证机制及可复用工具的设计和完善。

未来的 ANCOP Tool Store 将研究开放的软件工具发现、组合、共享及个性化机制。
当前尚无正式商店；欢迎先提交能够独立使用并与其他工具组合的标准工具原型。
请说明业务意义、输入输出、范围、约束、权限、适用行业标准及版本、许可和限制，
提供合成案例与必要验证。不强制公开私有工具或业务数据，不提交无权公开的材料，
不把研究原型宣称为已经认证的行业软件。

通过 [Issues](https://github.com/wyt18608858788-prog/ancop/issues) 提出需求与问题，
[Discussions](https://github.com/wyt18608858788-prog/ancop/discussions) 讨论设计，
Pull Requests 贡献实现与文档。欢迎可证伪的研究假设、可复现反例、公平对照实验，
并明确实验边界及不足。确认有权按项目 Apache 2.0 许可条款提交贡献，
遵守[行为准则](CODE_OF_CONDUCT.md)。
