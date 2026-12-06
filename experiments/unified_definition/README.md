# Single-source capability definition

016A uses one trusted Python definition to create a pure ANCL capability.
The compiler still checks the nominal types, scoped parameters, contracts and
implementation binding. The solver, Plan Checker and Runtime receive the same
AST and IR formats used by text ANCL. The 015 comparison uses the sealed ANCOP
submission on the same synthetic finance tasks.

## Authoring

```python
from __future__ import annotations

from ancl.capability_definition import build_catalog, capability
from ancl.syntax import TypeDecl

@capability("LabelStock", version=1, effect="pure")
def label_stock(stock: "Available<$Depot,$Item>") -> "StockLabel<$Depot,$Item>":
    return f"Available: {stock.payload:f}"

tools = build_catalog("stock_labels", label_stock,
                      types=(TypeDecl("StockLabel", ("Depot", "Item"), "text"),))
# A trusted host selects this catalog and supplies an existing resolver.
resolver = tools.register(resolver)
```

Use required named parameters, quoted ANCL references and one output. Declare
new types once and refer to existing types by name. Function inputs are checked
`Value` objects. Return a Decimal or string for the declared output, or return a
`Value` that already satisfies the output type and scope. The checked plan
supplies attribute bindings. `requires` and `verifies` accept existing
`Condition` objects for explicitly declared constraints. Resolve a goal as
usual and handle its planning status and execution evidence.

## 016A R1 output and execution rules

The output port defaults to `result`. When `result` is an input parameter,
declare a different output with `output_name="value"`, for example
`@capability("Transform", version=1, effect="pure", output_name="value")`.
Names must be ANCL identifiers. A collision is rejected when the function is
decorated. `nonnegative(result)` refers to that input, and
`unchanged(value, result)` names the actual output and input respectively.
Structured equality requirements use the same atom and declared-parameter
rules as text ANCL.

Return a scalar when the output attributes have concrete bindings from the
contract, plan or checked inputs. If an intermediate output still has an
unbound attribute that the implementation must determine, return a `Value`
with the output's actual nominal type, attributes and payload. Returning a
scalar in that case raises a runtime error naming the missing parameter and
the required return form. A returned `Value` retains its type and attributes.
The Runtime checks them against all bindings already established by the plan
and earlier execution before carrying any new attribute binding downstream.
The public goal continues to require concrete attributes. `SAT` identifies a
checked plan, and the execution may still fail on a return value or a runtime
check.

The comparison below records the original 016A measurements at
`68854bab523e3b4f533a30eb4aefeec6cc34cd42`.

## Design boundary

015 repeated identity in the capability declaration and `implement`, repeated
the implementation ID again in Python registration, and restated the output
identity and attributes when constructing `Value`. Python also unpacked a
generic `(inputs, parameters)` dictionary before computing the result.

016A derives input port names from the actual function signature and reads
one quoted ANCL type reference per input and output. The order of capability
variables is their first occurrence across the output and then the inputs.
The binding ID is `<catalog>.<capability>.v<version>`. Building the catalog
creates the existing `Program`, `Binding` and `Implementation` objects once.
Registration attaches them to a selected resolver, retaining the host's
existing grants, effects and search limits. Semantic lowering remains the
authority for contract and cross-catalog validation before execution.

The prototype requires Python's postponed string annotations and parses
only string literal syntax with the Python AST, then reads the ANCL reference
with the existing parser. Ordinary lazy function annotations in Python 3.14
are outside this interface. Trusted Python source and author-controlled
functions are a prerequisite. The decorator makes no trust, determinism or
evidence attestation. A returned `Value` reaches Runtime without relabeling.
Scalar results receive only the type and attributes already checked in the
plan. Runtime then validates their nominal type, scope and payload.

The use of postponed string annotations is a prototype constraint. Their
eventual deprecation is tracked by [PEP 749](https://peps.python.org/pep-0749/#the-future-of-from-future-import-annotations).

## Measured comparison

The finance tools reuse the same 015 period policy and exact Decimal
arithmetic. Their generated type declarations and capability contracts match
015. Generated binding IDs are different. The report plan consumes the same
registered `CompareSurplus@1` as the independent standard entry. On the default
fixture both return the original surplus change of `100.00` and direction
`增加`. The report also gives `50.00` revenue and `-50.00` expense changes.
In a perturbation test the report follows the registered standard tool's
changed result of `107.00`. Its whole-value verification remains `UNVERIFIED`.
The original finance reconciliation still returns `VERIFIED` with its trusted
matching reference. Both new finance tools matched 14/14 of the original
frozen business scenarios. The inventory example composes over existing stock
capabilities and returns `Depot1/Gloves: 32 available` with `assets.read`.

| Measured span | 015 lines / tokens | 016A lines / tokens |
| --- | ---: | ---: |
| Finance tool sources | 97 / 936 | 71 / 690 |
| Callback bodies, including old output construction | 23 / 286 | 13 / 191 |
| Semantic declarations | 23 / 245 | 15 / 238 |
| Binding and host registration | 8 / 123 | 6 / 69 |
| Reusable registration or definition module | 28 / 303 | 118 / 1,286 |
| Author-facing interface guide | 6 / 217 | 23 / 237 |

The source spans preserve line endings as LF. Tokens use `tiktoken 0.12.0`
and `o200k_base`. Subspans compare corresponding sections. They exclude
imports, shared business helpers and public entry code, which are handled by
the full-source comparison where applicable. The guide comparison uses the
actual 015 ANCOP guide and this page's Authoring section. It measures supplied
text, without measuring what a model would choose to read. The finance line
count excludes the demonstration launcher for 016A. The 015 files remain the
sealed originals.

The two authored capability identities go from four explicit name and version
pairs to two. The four explicit binding-ID occurrences and two manually
reconstructed output type/scope envelopes are generated. The independent
capability parameter lists also disappear. Input types, the current/prior
relationship, finance rules and report text still require explicit authoring.
The new guide introduces postponed annotations and the scalar return rule.
It is slightly longer in tokens, while separate textual declarations,
binding dictionaries and manual output tagging drop from the workflow.

| Median of 100 warm calls (µs) | 015 | 016A |
| --- | ---: | ---: |
| Standard business entry | 1,786.25 | 1,540.60 |
| Report business entry | 2,923.15 | 2,426.80 |
| Standard with pre-registered hosts | 1,428.80 | 1,432.05 |
| Report with pre-registered hosts | 2,270.35 | 2,301.20 |

The timing alternates both implementations on the same Windows i5-13490F,
Python 3.14.3 and in-memory scope after five warmups. The 015 business entry
still loads its extension files per call. The 016A definitions are prepared
once. When both implementations reuse their registered hosts, the difference
is small in this fixture. All cases still plan, check and execute.

The authoring hypothesis is supported in this fixture at the level of source
and manual coordination. The reusable framework grew more than these two
tools shrank. Even before counting the guides, tool and framework source
together rose from 125 to 189 lines in this comparison. Maintenance effort and
model delivery cost remain unmeasured. A 016B comparison can hold the new
interface fixed and test whether the removed coordination matters across
several new types, candidate paths and downstream changes.

## Reproduce

```sh
python -X utf8 -B -m experiments.unified_definition.finance
python -B -m experiments.unified_definition.inventory
python -B -m unittest discover -s tests
python -B -m experiments.unified_definition.measure
```

With optional `tiktoken==0.12.0`, add `--tokens` to the measurement command.
`--legacy-controller` can also point to the operator's sealed 015 `trial.py`
to recount the original interface guide. The frozen 015 evaluation materials
stay outside the repository. This phase uses offline source and execution
measurements.
