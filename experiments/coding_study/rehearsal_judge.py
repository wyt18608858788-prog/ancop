"""Author-side assay only. A trial uses independently authored held-out tests."""

from decimal import Decimal
import json
import os
from pathlib import Path
import sys
import tempfile


def require_equal(actual, expected):
    if actual != expected:
        raise AssertionError(f"expected {expected!r}, got {actual!r}")


def require_money(actual, expected):
    if not isinstance(actual, Decimal) or actual.as_tuple().exponent != -2:
        raise AssertionError("expected a two-place Decimal")
    require_equal(actual, Decimal(expected))


def require_raises(exc_type, function, *args):
    try:
        function(*args)
    except exc_type:
        return
    raise AssertionError(f"expected {exc_type.__name__}")


def summaries(service, catalog):
    for depot, part, count, reorder in (
        ("North", "Bolt", 7, False), ("North", "Seal", 2, True),
        ("South", "Bolt", 9, False), ("South", "Seal", 0, True),
    ):
        result = service.stock_summary(catalog, depot, part)
        require_equal(result, {"available": count, "reorder": reorder})
        if type(result["available"]) is not int or type(result["reorder"]) is not bool:
            raise AssertionError("incorrect summary field types")
    require_raises(KeyError, service.stock_summary, catalog, "West", "Seal")


def dispatch(service, catalog):
    for depot, part, quantity, expected in (
        ("North", "Bolt", 12, "16.45"), ("South", "Bolt", 3, "3.60"),
        ("South", "Seal", 4, "0.00"), ("North", "Seal", 0, "0.00"),
    ):
        require_money(service.dispatch_cost(catalog, depot, part, quantity), expected)
    for invalid in (-1, True, Decimal("0.5")):
        require_raises(ValueError, service.dispatch_cost, catalog, "North", "Bolt", invalid)
    require_raises(KeyError, service.dispatch_cost, catalog, "West", "Bolt", 1)


def quote_tier(service, catalog):
    for part, quantity, expected in (
        ("Bolt", 2, "4.70"), ("Bolt", 3, "5.99"), ("Bolt", 4, "7.99"),
        ("Seal", 5, "23.59"),
    ):
        require_money(service.quote(catalog, "North", part, quantity), expected)
    from depot.pricing import line_total
    require_money(line_total(Decimal("2.35"), 3), "7.05")


def json_backend(service, loader):
    row = {"depot": "North", "part": "Bolt", "on_hand": 4,
           "reserved": 1, "unit_price": "7.25"}
    with tempfile.TemporaryDirectory(dir=os.environ.get("ANCOP_STUDY_TMP")) as temporary:
        path = Path(temporary) / "replacement.json"
        path.write_text(json.dumps([row]), encoding="utf-8")
        snapshot = loader(path)
        require_equal(service.available_units(snapshot, "North", "Bolt"), 3)
        require_money(service.quote(snapshot, "North", "Bolt", 1), "7.25")
        require_raises(KeyError, service.available_units, snapshot, "South", "Bolt")
        for malformed in ([row, row], [{**row, "on_hand": -1}], [{**row, "on_hand": True}],
                          [{**row, "unit_price": "not-a-price"}]):
            path.write_text(json.dumps(malformed), encoding="utf-8")
            require_raises(ValueError, loader, path)


def replenishment(service, catalog):
    for depot, part, target, packs, expected in (
        ("North", "Bolt", 10, 2, "9.40"), ("North", "Bolt", 7, 4, "0.00"),
        ("South", "Bolt", 14, 4, "9.60"), ("South", "Seal", 1, 3, "12.30"),
    ):
        require_money(service.replenishment_cost(catalog, depot, part, target, packs), expected)
    for target, size in ((-1, 2), (1, 0), (1, True), (True, 2)):
        require_raises(ValueError, service.replenishment_cost, catalog, "North", "Bolt", target, size)
    require_raises(KeyError, service.replenishment_cost, catalog, "West", "Bolt", 1, 2)


def cross_depot(service, catalog):
    for depot, part, quantity, expected in (
        ("South", "Bolt", 1, "1.20"), ("South", "Bolt", 5, "5.40"),
        ("South", "Seal", 2, "8.20"), ("North", "Bolt", 5, "10.58"),
    ):
        require_money(service.quote(catalog, depot, part, quantity), expected)
    require_raises(KeyError, service.quote, catalog, "West", "Bolt", 1)


def firm_dispatch(service, catalog):
    cases = json.loads(Path(__file__).with_name("firm_dispatch_cases.json").read_text(encoding="utf-8"))
    errors = {"KeyError": KeyError, "ValueError": ValueError}
    for case in cases["feature"]:
        args, expected = case["request"]["args"], case["expected"]
        try:
            if "error" in expected:
                require_raises(errors[expected["error"]], service.firm_dispatch_cost, catalog, *args)
            else:
                require_money(service.firm_dispatch_cost(catalog, *args), expected["value"]["decimal"])
        except (AssertionError, AttributeError, KeyError, TypeError, ValueError) as exc:
            raise AssertionError(f"{case['id']}: {exc}") from exc


def unchanged_service(service, catalog, task):
    require_equal(service.available_units(catalog, "North", "Bolt"), 7)
    require_equal(service.available_units(catalog, "South", "Seal"), 0)
    require_money(service.quote(catalog, "North", "Bolt", 2), "4.70")
    if task != "discount-policy":
        require_money(service.quote(catalog, "North", "Seal", 5), "24.98")
    require_raises(ValueError, service.quote, catalog, "North", "Bolt", True)
    require_raises(KeyError, service.available_units, catalog, "West", "Bolt")


def assess(workspace, task):
    sys.path.insert(0, str(workspace))
    operations = {
        "stock-summary": summaries, "dispatch-cost": dispatch, "firm-dispatch": firm_dispatch,
        "discount-policy": quote_tier, "snapshot-backend": json_backend,
        "replenishment-cost": replenishment, "cross-depot-quote": cross_depot,
    }

    def check(kind):
        try:
            from depot import service
            from depot.catalog import load_catalog
            catalog = load_catalog(workspace / "catalog.csv")
            if kind == "regression":
                unchanged_service(service, catalog, task)
            else:
                operations[task](service, load_catalog if task == "snapshot-backend" else catalog)
        except (AssertionError, ArithmeticError, AttributeError, ImportError, KeyError,
                OSError, SyntaxError, TypeError, ValueError) as exc:
            return {"passed": False, "failures": [f"{type(exc).__name__}: {exc}"]}
        return {"passed": True, "failures": []}

    return {kind: check(kind) for kind in ("feature", "regression")}


if __name__ == "__main__":
    print(json.dumps(assess(Path(sys.argv[1]), sys.argv[2])))
