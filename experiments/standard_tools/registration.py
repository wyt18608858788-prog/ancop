"""Register a pure, trusted experimental extension to an existing resolver."""

from collections.abc import Mapping
from dataclasses import replace

from ancl.semantic import Resolver
from ancl.semantics import CompileError, Implementation, index
from ancl.syntax import Program


def extend(resolver: Resolver, name: str, program: Program, callbacks: Mapping) -> Resolver:
    if name in resolver.host.catalogs:
        raise CompileError(f"catalog already registered: {name}")
    contracts = index(program.capabilities, lambda contract: contract.key, "contract")
    bindings = index(program.bindings, lambda item: item.implementation, "binding")
    if bindings.keys() != callbacks.keys():
        raise CompileError("extension callbacks must match its declared bindings")
    implementations = dict(resolver.host.implementations)
    for key, binding in bindings.items():
        contract = contracts.get((binding.capability, binding.version))
        if contract is None or contract.effect != "pure" or contract.permission is not None:
            raise CompileError(f"{key}: extension binding must name its own permission-free pure contract")
        if key in implementations:
            raise CompileError(f"implementation already registered: {key}")
        implementations[key] = Implementation(key, contract, callbacks[key])
    host = replace(resolver.host, catalogs={**resolver.host.catalogs, name: program},
                   implementations=implementations)
    return replace(resolver, host=host, catalogs=(*resolver.catalogs, name))
