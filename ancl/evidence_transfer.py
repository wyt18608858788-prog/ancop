"""Check host-declared evidence correspondences against concrete endpoints."""
from decimal import Decimal

from .evidence import (Evidence, EvidenceTarget, EvidenceTransfer, FieldProjection, SemanticIdentity,
                       scalar_representation, scalar_representation_equal, scalar_value_equal)
from .semantics import RuntimeErrorANCL


def value_identity(value, declared=None):
    if declared is not None:
        if (not isinstance(declared, SemanticIdentity) or declared.type_name != value.type_name
                or declared.field is not None):
            raise RuntimeErrorANCL(f"invalid representation registration for {value.type_name}")
        return declared
    if isinstance(value.payload, Decimal):
        return SemanticIdentity.decimal(value.type_name)
    return None


def read_endpoint(identity, value, reader):
    if identity.field is None:
        if reader is not None:
            return None, "whole-value correspondence must compare the actual payload"
        return value.payload, None
    if reader is None:
        return None, "registered field has no reader"
    try:
        field_value = reader(value)
    except Exception as error:
        return None, f"host field reader failed ({type(error).__name__})"
    if scalar_representation(field_value) is not None:
        return field_value, None
    return None, "host field reader must return text or a finite decimal"


def check_mapping(mapping, source, target, impl, bindings, types):
    port = mapping.port
    if source is None or mapping.source.whole() != source.identity or mapping.target.whole() != target.identity:
        return None, "source or target representation does not match the registration"
    if source.value.attrs != target.value.attrs or (
        types[source.value.type_name].dimensions != types[target.value.type_name].dimensions
    ):
        return None, "source and target business scope differ"
    if mapping.source.field is not None and mapping.target.field is None:
        return None, "field evidence cannot cover a whole value"
    left, reason = read_endpoint(mapping.source, source.value, mapping.read_source)
    if reason:
        return None, reason
    right, reason = read_endpoint(mapping.target, target.value, mapping.read_target)
    if reason:
        return None, reason
    if not scalar_representation_equal(left, right):
        if scalar_value_equal(left, right):
            return None, "source and target evidence representations differ"
        return None, "source and target evidence values differ"
    source_ep = EvidenceTarget.identified(bindings[port], source.value, mapping.source,
                                          left if mapping.source.field is not None else None)
    target_ep = EvidenceTarget.identified(target.record, target.value, mapping.target,
                                          right if mapping.target.field is not None else None)
    return EvidenceTransfer(source_ep, target_ep, impl, port, "registered correspondence"), None


def checked_mappings(impl, inputs, target, mappings, bindings, types):
    relations, checks = [], []
    for mapping in mappings:
        port = mapping.port
        source = inputs.get(port)
        relation, reason = check_mapping(mapping, source, target, impl, bindings, types)
        if relation is not None:
            relations.append(relation)
        applies_to = relation.target if relation is not None else None
        if applies_to is None and mapping.target.field is not None and mapping.target.whole() == target.identity:
            # Identify the attempted slot without recording an unvalidated field reading.
            applies_to = EvidenceTarget.identified(target.record, target.value, mapping.target)
        checks.append(Evidence(
            "projection" if mapping.target.field is not None else "correspondence",
            target.record, f"host correspondence {impl}/{port}",
            (bindings[port],) if port in bindings else (),
            "PASSED" if relation is not None else "UNVERIFIED", target.value.attrs,
            limitations=(reason,) if reason else (),
            applies_to=applies_to,
            basis_correspondences=(relation,) if relation is not None else ()
        ))
    return tuple(relations), tuple(checks)


def legacy_projection_check(impl, inputs, target, projection, bindings):
    if not isinstance(projection, FieldProjection):
        if not isinstance(projection, tuple) or len(projection) != 2:
            raise RuntimeErrorANCL(f"{impl}: invalid legacy projection registration")
        port, validator = projection
        projection = FieldProjection(port, None, validator)
    port = projection.port
    source = inputs.get(port)
    reason = "legacy projection has no versioned source and target field correspondence"
    if source is not None:
        try:
            validated = projection.validate(source.value, target.value) is True
        except Exception as error:
            reason = f"legacy host validator failed ({type(error).__name__})"
        else:
            if not validated:
                reason = "legacy host validator rejected the value"
    return Evidence("projection", target.record, f"legacy host projection {impl}/{port}",
                    (bindings[port],) if port in bindings else (), "UNVERIFIED",
                    target.value.attrs, limitations=(reason,))
