"""Assertion-scoped results and conservative synthetic source provenance."""
from __future__ import annotations

from dataclasses import dataclass, field as dataclass_field, replace
from decimal import Decimal
from typing import Callable, Literal, TYPE_CHECKING

if TYPE_CHECKING:
    from .semantics import Value


def scalar_representation(value):
    """Return the exact finite scalar representation independent of Decimal context."""
    if isinstance(value, Decimal) and Decimal.is_finite(value):
        return "decimal", Decimal.as_tuple(value)
    if isinstance(value, str):
        return "text", str.__str__(value)
    return None


def scalar_value_equal(left, right):
    """Business equality uses numeric Decimal equality and exact text equality."""
    first, second = scalar_representation(left), scalar_representation(right)
    if first is None or second is None or first[0] != second[0]:
        return False
    return Decimal.__eq__(left, right) is True if first[0] == "decimal" else first == second


def scalar_representation_equal(left, right):
    first = scalar_representation(left)
    return first is not None and first == scalar_representation(right)


def value_representation(value):
    return value.type_name, value.attrs, scalar_representation(value.payload)


@dataclass(frozen=True)
class Lineage:
    labels: frozenset[str] = frozenset()
    roots: frozenset[str] = frozenset()
    complete: bool = False

    @classmethod
    def combine(cls, parents):
        parents = tuple(parents)
        return cls(frozenset().union(*(p.labels for p in parents)),
                   frozenset().union(*(p.roots for p in parents)),
                   all(p.complete for p in parents))

    @classmethod
    def observation(cls, label, origins):
        roots = origins.get(label, frozenset())
        labels = frozenset({label}) if label is not None else frozenset()
        return cls(labels, roots, bool(roots))


@dataclass(frozen=True)
class SemanticIdentity:
    type_name: str
    layout: str
    version: int = 1
    field: str | None = None

    def __post_init__(self):
        if (not self.type_name or not self.layout or self.version < 1
                or self.field is not None and not self.field.strip()):
            raise ValueError("semantic identity requires a type, versioned layout and any named field")

    def whole(self):
        return replace(self, field=None) if self.field is not None else self

    @classmethod
    def decimal(cls, type_name):
        return cls(type_name, "decimal")


@dataclass(frozen=True)
class EvidenceMapping:
    port: str
    source: SemanticIdentity
    target: SemanticIdentity
    read_source: Callable[[Value], Decimal | str] | None = None
    read_target: Callable[[Value], Decimal | str] | None = None


@dataclass(frozen=True, eq=False)
class EvidenceTarget:
    record: str
    value: Value
    boundary: Literal["whole", "field"] = "whole"
    field: str | None = None
    identity: SemanticIdentity | None = None
    field_value: Decimal | str | None = None
    payload_kind: str = dataclass_field(init=False)
    field_value_kind: str | None = dataclass_field(init=False)

    def __post_init__(self):
        payload = scalar_representation(self.value.payload)
        measured = scalar_representation(self.field_value)
        if payload is None or (self.field_value is not None and measured is None):
            raise ValueError("evidence target requires finite decimal or text values")
        if self.identity is not None and (self.identity.type_name != self.value.type_name
                                          or self.identity.field != self.field):
            raise ValueError("evidence target identity must match its value type and field")
        if self.boundary == "whole":
            if self.field is not None or self.field_value is not None:
                raise ValueError("whole evidence target cannot contain a field reading")
        elif self.boundary != "field" or not self.field or self.identity is None:
            raise ValueError("field evidence target requires a stable field identity")
        object.__setattr__(self, "payload_kind", payload[0])
        object.__setattr__(self, "field_value_kind", measured[0] if measured is not None else None)

    def _key(self):
        return (self.record, value_representation(self.value), self.boundary, self.field,
                self.identity, scalar_representation(self.field_value))

    def __eq__(self, other):
        if not isinstance(other, EvidenceTarget):
            return NotImplemented
        return self._key() == other._key()

    def __hash__(self):
        return hash(self._key())

    def matches_record(self, record, value, identity):
        known = self.identity.whole() if self.identity is not None else None
        return (self.record == record and value_representation(self.value) == value_representation(value)
                and known == identity)

    @property
    def observed_value(self):
        return self.field_value if self.boundary == "field" else self.value.payload

    @classmethod
    def identified(cls, record, value, identity, field_value=None):
        field = identity.field if identity is not None else None
        return cls(record, value, "field" if field is not None else "whole", field, identity, field_value)


@dataclass(frozen=True)
class EvidenceTransfer:
    source: EvidenceTarget
    target: EvidenceTarget
    implementation: str
    port: str
    rule: str


@dataclass(frozen=True)
class FieldProjection:
    port: str
    field: str | None
    validate: Callable[[Value, Value], bool]


@dataclass(frozen=True)
class Evidence:
    kind: str
    subject: str
    rule: str
    dependencies: tuple[str, ...]
    conclusion: str
    scope: tuple[str, ...] = ()
    amount: Decimal | None = None
    primary: Lineage | None = None
    reference: Lineage | None = None
    limitations: tuple[str, ...] = ()
    projected_to: str | None = None
    asserted_value: Value | None = None
    applies_to: EvidenceTarget | None = None
    asserted_identity: SemanticIdentity | None = None
    basis_correspondences: tuple[EvidenceTransfer, ...] = ()
    transfers: tuple[EvidenceTransfer, ...] = ()

    def claim_key(self):
        asserted = value_representation(self.asserted_value) if self.asserted_value is not None else None
        return (self.kind, self.subject, self.rule, self.dependencies, self.conclusion, self.scope,
                asserted, self.asserted_identity, self.primary, self.reference, self.limitations, self.applies_to)

    def transfer(self, relation):
        source, target = relation.source, relation.target
        if (self.applies_to != source or source.identity is None or target.identity is None
                or source.value.attrs != target.value.attrs
                or (source.boundary == "field" and target.boundary != "field")
                or not scalar_representation_equal(source.observed_value, target.observed_value)):
            raise ValueError("evidence transfer requires the exact source assertion and preserved target representation")
        return replace(self, applies_to=target, projected_to=target.record,
                       transfers=(*self.transfers, relation))


def assess_independence(primary, reference, *, direct):
    if not direct:
        return "reference is not a direct observation"
    if not primary.complete or not primary.roots:
        return "primary origin is incomplete or unconfirmed"
    if not reference.complete or not reference.roots:
        return "reference origin is incomplete or unconfirmed"
    if not primary.roots.isdisjoint(reference.roots):
        return "primary and reference share at least one origin"
    return None
