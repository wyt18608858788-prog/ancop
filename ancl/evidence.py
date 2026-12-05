"""Assertion-scoped results and conservative synthetic source provenance."""
from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Callable, Literal, TYPE_CHECKING

if TYPE_CHECKING:
    from .semantics import Value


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


@dataclass(frozen=True)
class EvidenceTarget:
    record: str
    value: Value
    boundary: Literal["whole", "field"] = "whole"
    field: str | None = None
    identity: SemanticIdentity | None = None
    field_value: Decimal | str | None = None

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

    def transfer(self, relation):
        return replace(self, applies_to=relation.target, projected_to=relation.target.record,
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
