"""Independent finite reference over fixture shapes. No compiler imports."""
from dataclasses import dataclass
from itertools import product


@dataclass(frozen=True)
class Shape:
    name: str
    attrs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Rule:
    name: str
    inputs: tuple[Shape, ...]
    output: Shape
    effect: str = "pure"
    permission: str | None = None
    equalities: tuple[tuple[str, str], ...] = ()
    implementations: int = 1
    deterministic: bool = True


@dataclass(frozen=True)
class Proof:
    source: int | Rule
    children: tuple["Proof", ...] = ()


def _attributes(shapes):
    return (attr for shape in shapes for attr in shape.attrs)


def valid_proof(proof, goal, givens):
    """Check an occurrence tree using equality graph components."""
    graph = {}
    required = []
    next_node = 0

    def connect(left, right):
        graph.setdefault(left, set()).add(right)
        graph.setdefault(right, set()).add(left)

    def visit(node, requested):
        nonlocal next_node
        if isinstance(node.source, int):
            source = node.source
            shape = givens[source]
            if shape.name != requested.name or len(shape.attrs) != len(requested.attrs) or node.children:
                raise ValueError("fact shape mismatch")
            return tuple(("given", source, i) if a == "?" else a for i, a in enumerate(shape.attrs))

        rule = node.source
        if (rule.output.name != requested.name or len(rule.output.attrs) != len(requested.attrs)
                or len(rule.inputs) != len(node.children)):
            raise ValueError("rule shape mismatch")
        next_node += 1
        node_id = next_node

        def term(attr):
            return ("param", node_id, attr) if attr.startswith("$") else attr

        input_terms = set()
        for shape, child in zip(rule.inputs, node.children):
            actual = visit(child, shape)
            expected = tuple(map(term, shape.attrs))
            input_terms.update(expected)
            for left, right in zip(actual, expected):
                connect(left, right)
        for left, right in rule.equalities:
            connect(term(left), term(right))
        anchors = {a for equality in rule.equalities for a in equality if a.startswith("$")}
        if rule.effect == "read":
            anchors.update(a for a in _attributes((*rule.inputs, rule.output)) if a.startswith("$"))
        required.extend((term(attr), input_terms) for attr in anchors)
        return tuple(map(term, rule.output.attrs))

    try:
        for left, right in zip(visit(proof, goal), goal.attrs):
            connect(left, right)
    except ValueError:
        return False
    components = {}
    for item in graph:
        if item in components:
            continue
        members = set()
        todo = [item]
        while todo:
            current = todo.pop()
            if current in members:
                continue
            members.add(current)
            todo.extend(graph[current] - members)
        if sum(isinstance(member, str) for member in members) > 1:
            return False
        components.update((member, members) for member in members)
    for param, inputs in required:
        group = components.get(param, {param})
        if not group.intersection(inputs) and not any(isinstance(member, str) for member in group):
            return False
    return True


def reachable(givens, rules, goal, allow, grants, *, proof_height=4):
    """Decide ground reachability or exhaust a bounded symbolic fixture space."""
    rules = tuple(rule for rule in rules if rule.implementations
                  and rule.effect in {"pure", "read"} and rule.effect in allow
                  and (rule.permission is None or rule.permission in grants))
    shapes = (*givens, *(shape for rule in rules for shape in (*rule.inputs, rule.output)))
    if not any(attr == "?" or attr.startswith("$") for attr in _attributes(shapes)):
        reached = set(givens)
        while True:
            new = {rule.output for rule in rules if reached.issuperset(rule.inputs)
                   and all(left == right for left, right in rule.equalities)} - reached
            if not new:
                return goal in reached
            reached.update(new)

    by_name = {}
    for i, shape in enumerate(givens):
        by_name.setdefault(shape.name, set()).add(Proof(i))
    for depth in range(proof_height + 1):
        if any(valid_proof(proof, goal, givens) for proof in by_name.get(goal.name, ())):
            return True
        if depth == proof_height:
            break
        new = {name: proofs.copy() for name, proofs in by_name.items()}
        for rule in rules:
            sources = [by_name.get(shape.name, ()) for shape in rule.inputs]
            for children in product(*sources):
                new.setdefault(rule.output.name, set()).add(Proof(rule, children))
        if new == by_name:
            break
        by_name = new
    return False
