# 018 · Explicit shared scope

The prototype expands a capability's declared shared scope against selected
nominal types. It follows the type-inference practice of resolving variables
from known declarations and explicit equality constraints. Python's quoted
annotations remain the authoring surface. See the [Rust inference guide](
https://rustc-dev-guide.rust-lang.org/type-inference.html) and [PEP 484](
https://peps.python.org/pep-0484/).

## Authoring

```python
from __future__ import annotations
from decimal import Decimal
from ancl import TypeDecl, build_catalog, capability

@capability("Replenish", version=1, effect="pure", same_scope=("Depot", "Item", "Unit"))
def replenish(available: "AvailableStock", target: "TargetStock") -> "Replenishment":
    return max(Decimal(0), target.payload - available.payload)

quantity = TypeDecl("Replenishment", ("Depot", "Item", "Unit"), "decimal")
resolver = build_catalog("restock", replenish, types=(quantity,)).register(resolver)
```

Each listed dimension shares one ANCL parameter, such as `$Depot`, across all
ports. Every type must declare exactly the named dimensions. The compiler
places parameters in each type's own order. Use `fixed={"Basis": "Accrual"}`
alongside the shared dimensions to set one common constant. A dimension can
appear only once across those declarations. The author affirms that each
shared dimension has the same business role. For distinct periods, units or
other independent bindings, keep full ANCL annotations on that definition.
The caller still supplies the concrete target scope to `resolve`.

## Expansion and boundary

Python annotations alone provide type names. At trusted `register()`, the
existing type index checks selected and local declarations against the host.
Only then do the expanded ports create a normal `Capability`, which passes
the existing contract validator before its `Program` and implementation
binding enter the host. Each registration derives its own contract from its
selected host. Layout ordering across different type names is supported, and
conflicting declarations of one nominal type remain errors. An undiscovered
type, a missing or extra dimension, an invalid atom or a mix of abbreviated
and full port annotations in one definition raises a compile error.

Expansion adds no nominal dimension identity beyond the declared names and
the author's explicit scope. It infers neither shared meaning from names
alone nor domain membership of a fixed atom. Existing runtime and business
checks remain the authority on values and evidence. Selection and grants
remain with the trusted caller. Tools using the full spelling keep the 017
registration and public calling path.

## Reproduce

```console
python -B -m experiments.scope_inference
python -B -m unittest discover -s tests -p test_scope_inference.py -v
python -B -m experiments.scope_inference --tokens
```

The last command requires OpenAI `tiktoken==0.12.0` and the public
`o200k_base` encoding data. Counts use the actual decorators and function
bodies with the paired function names harmonized. The short-parameter
comparison renames only ANCL variables. The registration-inclusive count
adds imports, the new type or requirement declaration, and catalog
registration with an existing authorized resolver. Token counts exclude
pre-existing catalogs, host setup, and model context.

## Results

| Case | Scoped result | Explicit result |
|---|---|---|
| Replenish, WardA / Gloves / Each | 20, UNVERIFIED | 20, UNVERIFIED |
| Reconciled monthly surplus, Cardiology / M2026_01 / CNY | 300.00, VERIFIED | 300.00, VERIFIED |
| Prior-year difference | Requires independent period bindings | 100.00, UNVERIFIED |
| Glove boxes to individual items | Requires distinct unit atoms | 100, UNVERIFIED |

For both shared pairs, the registered programs, checked plans, and complete
executions compare equal. Tests additionally exercise differing type layouts,
wrong scope, denied stock target reads, budgets outside the accrual contract,
negative surplus, and a rejected reconciliation mismatch. Verification refers
to the synthetic assertions and origins only.

| Definition | Explicit with short parameters | Shared | With registration, explicit → shared |
|---|---:|---:|---:|
| Replenish | 72 tokens / 253 chars | 62 tokens / 238 chars | 136 → 126 tokens |
| CalculateSurplus | 85 tokens / 284 chars | 73 tokens / 291 chars | 151 → 139 tokens |

The stock definition expresses 9 dimension occurrences as 3 named entries.
Finance expresses 12 occurrences as 3 shared entries and 1 fixed atom. Full
dimension names in the explicit spelling produce the same token counts in
these two examples. The explicit prior-year and unit-conversion definitions
cost 121 and 71 source tokens respectively. The authoring section, including
the example, costs 252 tokens. Core support adds 73 net lines across the
capability authoring module and the existing port validator. New work at
registration includes one type-index check and validation of expanded
contracts. No new inference runs during planning or execution.

The reductions support retaining the prototype for repeated, homogeneous
capability definitions. The complete registration examples save about 7–8%
of source tokens. Those counts establish neither a learning advantage nor
lower model usage. Finance even uses more characters with the shared
spelling against short parameters. Before broader adoption, compare the two
spellings under identical 017 tooling and budgets on multi-capability
authoring and maintenance tasks, with mismatched scopes among the evaluation
cases. Measure correct declarations, time, doc reads and repair rounds.
There were no model calls in 018.
