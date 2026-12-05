"""Plan and execute a hypothetical physical count with two in-memory facts."""

from decimal import Decimal

from ancl.semantics import Value
from ancl_support import probe


def main():
    source = """
    use depot;
    given counted: OnHand<Workshop,Sample>;
    given held: Reserved<Workshop,Sample>;
    goal CountAudit {
        output: Available<Workshop,Sample>;
        allow: pure;
        resolve: registry;
        compose: auto;
    }
    """
    checked = probe({}, source)
    if checked.status != "SAT":
        raise SystemExit(f"{checked.status}: {checked.decision.diagnostics}")
    scope = ("Workshop", "Sample")
    execution, _ = checked.execute({
        "counted": Value("OnHand", scope, Decimal("14")),
        "held": Value("Reserved", scope, Decimal("3")),
    })
    print(checked.status)
    print(execution.result.payload)


if __name__ == "__main__":
    main()
