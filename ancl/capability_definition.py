"""Build pure ANCL catalogs from explicitly selected Python definitions."""

import __future__
import ast
from collections.abc import Callable
from dataclasses import dataclass, replace
from inspect import CO_ASYNC_GENERATOR, CO_COROUTINE, CO_GENERATOR, Parameter, getdoc, signature
from types import FunctionType

from .semantic import Resolver
from .semantics import CompileError, Implementation, RuntimeErrorANCL, Value, check_ports, check_type_declaration, index
from .syntax import Binding, Capability, Condition, Parser, Port, Program, SyntaxErrorANCL, TypeRef, atom, valid_version


def _port_type(annotation, where) -> TypeRef:
    try:
        literal = ast.parse(annotation, mode="eval").body if isinstance(annotation, str) else None
    except (SyntaxError, ValueError):
        literal = None
    if not isinstance(literal, ast.Constant) or not isinstance(literal.value, str):
        raise CompileError(f"{where}: annotation must be an ANCL type reference string literal")
    try:
        parser = Parser(literal.value)
        reference = parser.type_ref()
        if parser.current.kind != "eof":
            parser.fail("expected end of type reference")
    except SyntaxErrorANCL as error:
        raise CompileError(f"{where}: invalid ANCL type reference: {error}") from error
    return reference


@dataclass(frozen=True)
class _Definition:
    contract: Capability
    function: Callable

    def _implementation(self, identifier) -> Implementation:
        output = self.contract.output.type

        def call(inputs, parameters):
            result = self.function(**inputs)
            if isinstance(result, Value):
                return result  # Runtime independently validates the original value.
            try:
                attrs = tuple(parameters[term[1:]] if term.startswith("$") else term for term in output.attrs)
            except KeyError as error:
                raise RuntimeErrorANCL(f"unbound output parameter ${error.args[0]} for {output}. "
                                       "Return a Value with its actual attributes.") from None
            return Value(output.name, attrs, result)

        return Implementation(identifier, self.contract, call)


def capability(name: str, *, version: int, effect: str, output_name: str = "result", requires=(), verifies=()):
    """Declare one pure, single-output capability without registering it."""
    if not atom(name) or not valid_version(version):
        raise CompileError("expected an ANCL capability name and a positive version of up to nine digits")
    if effect != "pure":
        raise CompileError("Python capability definitions support only the pure effect")
    if not atom(output_name):
        raise CompileError(f"{name}: invalid output port name {output_name!r}")
    requires, verifies = tuple(requires), tuple(verifies)
    if not all(isinstance(item, Condition) for item in (*requires, *verifies)):
        raise CompileError("requires and verifies must use explicit ANCL Condition objects")

    def declare(function):
        # Read only annotations stringified by Python's future feature. In 3.14
        # reading ordinary lazy annotations could otherwise run expressions.
        if not isinstance(function, FunctionType) or not function.__code__.co_flags & __future__.annotations.compiler_flag:
            raise CompileError(f"{name}: use a Python function with 'from __future__ import annotations'")
        if function.__code__.co_flags & (CO_COROUTINE | CO_GENERATOR | CO_ASYNC_GENERATOR):
            raise CompileError(f"{name}: expected a synchronous single-result function")
        spec = signature(function, follow_wrapped=False, eval_str=False)
        if any(p.kind not in (Parameter.POSITIONAL_OR_KEYWORD, Parameter.KEYWORD_ONLY)
               or p.default is not Parameter.empty for p in spec.parameters.values()):
            raise CompileError(f"{name}: inputs must be required named parameters")
        inputs = tuple(Port(p.name, _port_type(p.annotation, f"{name}.{p.name}")) for p in spec.parameters.values())
        output = Port(output_name, _port_type(spec.return_annotation, f"{name}.{output_name}"))
        parameters = tuple(dict.fromkeys(term[1:] for port in (output, *inputs) for term in port.type.attrs
                                         if term.startswith("$")))
        contract = Capability(name, version, parameters, inputs, output, effect, None, requires, verifies)
        check_ports(contract)
        return _Definition(contract, function)

    return declare


@dataclass(frozen=True)
class _Catalog:
    name: str
    program: Program
    implementations: tuple[Implementation, ...]
    docs: tuple[tuple[tuple[str, int], str], ...]

    def register(self, resolver: Resolver) -> Resolver:
        """Attach to one host without changing its grants, effects or limits."""
        if self.name in resolver.host.catalogs:
            raise CompileError(f"catalog already registered: {self.name}")
        implementations = dict(resolver.host.implementations)
        for implementation in self.implementations:
            if implementation.id in implementations:
                raise CompileError(f"implementation already registered: {implementation.id}")
            implementations[implementation.id] = implementation
        host = replace(resolver.host, catalogs={**resolver.host.catalogs, self.name: self.program},
                       implementations=implementations,
                       capability_docs={**resolver.host.capability_docs, **dict(self.docs)})
        return replace(resolver, host=host, catalogs=(*resolver.catalogs, self.name))


def build_catalog(name: str, *definitions: _Definition, types=()) -> _Catalog:
    """Prepare immutable declarations and bindings once, independently of host data."""
    if not atom(name) or not all(isinstance(item, _Definition) for item in definitions):
        raise CompileError("expected a catalog identifier and explicit capability definitions")
    types = tuple(types)
    for decl in types:
        check_type_declaration(decl)
    items = index(definitions, lambda item: item.contract.key, "contract")
    implementations = tuple(item._implementation(f"{name}.{cap}.v{version}") for (cap, version), item in items.items())
    bindings = tuple(Binding(impl.contract.name, impl.contract.version, impl.id) for impl in implementations)
    program = Program((), types, tuple(item.contract for item in definitions), bindings, (), ())
    docs = tuple((key, doc) for key, item in items.items() if (doc := getdoc(item.function)))
    return _Catalog(name, program, implementations, docs)
