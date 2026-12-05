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
class EvidenceTarget:
    record: str
    value: Value
    boundary: Literal["whole", "field"] = "whole"
    field: str | None = None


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

    def transfer(self, target):
        return replace(self, applies_to=target, projected_to=target.record)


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
