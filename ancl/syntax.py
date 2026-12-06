"""Lex and parse ANCL v0.1 without evaluating source as host code."""

import re
from dataclasses import dataclass


class SyntaxErrorANCL(ValueError):
    pass


@dataclass(frozen=True)
class Token:
    kind: str
    text: str
    line: int
    column: int


ATOM_PATTERN = r"[A-Za-z_][A-Za-z_0-9]*"
TOKEN = re.compile(
    rf"(?P<space>\s+|\#[^\n]*)|(?P<id>{ATOM_PATTERN})|"
    r"(?P<int>[0-9]+)|(?P<symbol>==|[{}<>?,:;@$.()=])"
)


def atom(value):
    return isinstance(value, str) and bool(re.fullmatch(ATOM_PATTERN, value))


def valid_version(value):
    return type(value) is int and 1 <= value <= 999_999_999


def lex(source: str):
    line, column, offset = 1, 1, 0
    while offset < len(source):
        match = TOKEN.match(source, offset)
        if match is None:
            raise SyntaxErrorANCL(f"{line}:{column}: unexpected character {source[offset]!r}")
        kind, text = match.lastgroup, match[0]
        if kind != "space":
            yield Token(kind, text, line, column)
        lines = text.count("\n")
        line += lines
        column = len(text.rsplit("\n", 1)[-1]) + 1 if lines else column + len(text)
        offset = match.end()
    yield Token("eof", "", line, column)


@dataclass(frozen=True)
class TypeRef:
    name: str
    attrs: tuple[str, ...]

    def __str__(self):
        return f"{self.name}<{','.join(self.attrs)}>" if self.attrs else self.name


@dataclass(frozen=True)
class TypeDecl:
    name: str
    dimensions: tuple[str, ...]
    payload: str


@dataclass(frozen=True)
class Port:
    name: str
    type: TypeRef


@dataclass(frozen=True)
class Condition:
    operation: str
    args: tuple[str, ...]

    def __str__(self):
        if self.operation == "==":
            return " == ".join(self.args)
        return f"{self.operation}({', '.join(self.args)})"


@dataclass(frozen=True)
class Capability:
    name: str
    version: int
    parameters: tuple[str, ...]
    inputs: tuple[Port, ...]
    output: Port
    effect: str
    permission: str | None
    requires: tuple[Condition, ...]
    verifies: tuple[Condition, ...]

    @property
    def key(self):
        return self.name, self.version


@dataclass(frozen=True)
class Binding:
    capability: str
    version: int
    implementation: str


@dataclass(frozen=True)
class Goal:
    name: str
    output: TypeRef
    allow: tuple[str, ...]
    resolve: str
    compose: str


@dataclass(frozen=True)
class Program:
    imports: tuple[str, ...]
    types: tuple[TypeDecl, ...]
    capabilities: tuple[Capability, ...]
    bindings: tuple[Binding, ...]
    givens: tuple[Port, ...]
    goals: tuple[Goal, ...]


class Parser:
    def __init__(self, source):
        self.tokens = iter(lex(source))
        self.current = next(self.tokens)

    def fail(self, message):
        t = self.current
        raise SyntaxErrorANCL(f"{t.line}:{t.column}: {message}; got {t.text or 'end of source'!r}")

    def take(self):
        text = self.current.text
        self.current = next(self.tokens)
        return text

    def accept(self, text):
        if self.current.text == text:
            self.take()
            return True
        return False

    def expect(self, text):
        if not self.accept(text):
            self.fail(f"expected {text!r}")

    def identifier(self):
        if self.current.kind != "id":
            self.fail("expected identifier")
        return self.take()

    def dotted(self):
        names = [self.identifier()]
        while self.accept("."):
            names.append(self.identifier())
        return ".".join(names)

    def version(self):
        self.expect("@")
        if self.current.kind != "int" or len(self.current.text) > 9:
            self.fail("expected version integer (1 to 9 digits)")
        return int(self.take())

    def separated(self, parse_item):
        items = [parse_item()]
        while self.accept(","):
            items.append(parse_item())
        return tuple(items)

    def generic(self, parse_item):
        if not self.accept("<"):
            return ()
        items = self.separated(parse_item)
        self.expect(">")
        return items

    def attribute(self):
        if self.accept("$"):
            return "$" + self.identifier()
        if self.accept("?"):
            return "?"
        return self.identifier()

    def type_ref(self):
        return TypeRef(self.identifier(), self.generic(self.attribute))

    def port(self):
        name = self.identifier()
        self.expect(":")
        result = Port(name, self.type_ref())
        self.expect(";")
        return result

    def condition(self):
        first = self.attribute()
        if self.accept("=="):
            value = Condition("==", (first, self.attribute()))
        else:
            self.expect("(")
            value = Condition(first, self.separated(self.attribute))
            self.expect(")")
        self.expect(";")
        return value

    def capability(self):
        name = self.identifier()
        params = self.generic(self.identifier)
        version = self.version()
        self.expect("{")
        self.expect("input")
        self.expect("{")
        inputs = []
        while not self.accept("}"):
            inputs.append(self.port())
        self.expect("output")
        output = self.port()
        self.expect("effect")
        self.expect(":")
        effect = self.identifier()
        self.expect(";")
        permission = None
        if self.accept("permission"):
            self.expect(":")
            permission = self.dotted()
            self.expect(";")
        requires, verifies = [], []
        while not self.accept("}"):
            if self.accept("require"):
                requires.append(self.condition())
            elif self.accept("verify"):
                verifies.append(self.condition())
            else:
                self.fail("expected require, verify, or '}'")
        return Capability(name, version, params, tuple(inputs), output, effect,
                          permission, tuple(requires), tuple(verifies))

    def goal(self):
        name = self.identifier()
        self.expect("{")
        self.expect("output")
        self.expect(":")
        output = self.type_ref()
        self.expect(";")
        self.expect("allow")
        self.expect(":")
        allow = self.separated(self.identifier)
        self.expect(";")
        self.expect("resolve")
        self.expect(":")
        resolve = self.identifier()
        self.expect(";")
        self.expect("compose")
        self.expect(":")
        compose = self.identifier()
        self.expect(";")
        self.expect("}")
        return Goal(name, output, allow, resolve, compose)

    def program(self):
        imports, types, capabilities, bindings, givens, goals = [], [], [], [], [], []
        while self.current.kind != "eof":
            if self.accept("use"):
                imports.append(self.identifier())
                self.expect(";")
            elif self.accept("type"):
                name = self.identifier()
                dimensions = self.generic(self.identifier)
                self.expect(":")
                types.append(TypeDecl(name, dimensions, self.identifier()))
                self.expect(";")
            elif self.accept("capability"):
                capabilities.append(self.capability())
            elif self.accept("implement"):
                name = self.identifier()
                version = self.version()
                self.expect("=")
                bindings.append(Binding(name, version, self.dotted()))
                self.expect(";")
            elif self.accept("given"):
                givens.append(self.port())
            elif self.accept("goal"):
                goals.append(self.goal())
            else:
                self.fail("expected use, type, capability, implement, given, or goal")
        return Program(*(tuple(group) for group in (imports, types, capabilities, bindings, givens, goals)))


def parse(source: str) -> Program:
    return Parser(source).program()
