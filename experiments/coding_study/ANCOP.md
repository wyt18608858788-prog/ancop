# Using ANCOP in this workspace

Run `python3 -B ancop_example.py` from the workspace root on Linux or WSL for
one synthetic stock count. The example uses the same adapter and engine as
your service.

- `CAPABILITIES.ancl` is a catalog of types, scoped input/output ports,
  effects, permissions, and Python bindings. The adapter registers it as
  `depot`. The generic demo CLI uses a different registry and cannot
  compile this catalog as a goal file.
- Write one goal source beginning with `use depot;`. Declare each runtime
  input with `given name: Type<Depot,Part>;` and request a concrete output
  type and scope in `goal`. Use identifier atoms for the attributes and
  `allow: pure;` or `allow: read, pure;` for the effects the goal needs.
- Call `ancl_support.probe(catalog, source)` with the service's catalog
  mapping and your ANCL goal text. Keep the same scoped inputs in each
  `Value(type_name, (depot, part), Decimal(...))` when you bind dynamic
  facts in the dictionary keyed by their `given` names.
- On `SAT`, call `execution, runtime_ns = checked.execute(facts)`. The
  planner checks the plan and the runtime checks it again before executing.
  Read the business value from `execution.result.payload` and the executed
  steps from `execution.trace`. Preserve the Python API's validation and
  return contract.
- On `UNSAT`, inspect `checked.decision.diagnostics` for a conflict in
  types, scope, effects, or grants. On `UNKNOWN`, the bounded search could
  not decide. Keep that outcome distinct from a missing capability.
  Malformed goal source and runtime input errors raise exceptions.
