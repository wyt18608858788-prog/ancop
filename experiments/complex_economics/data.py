"""Shared synthetic ledger and source-selection rules for 016B."""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from types import MappingProxyType

from ancl.semantics import Value
from ancl.syntax import atom
from experiments.semantic_finance.data import Scope, finance_amount
from experiments.standard_tools.data import MONTH

DIMENSIONS = ("Org", "Period", "Basis", "Currency")
DEFAULT = ("Surgery", "M2026_03", "Accrual", "CNY")
SOURCES = MappingProxyType({
    "hrp": ("Revenue", "Accrual", "finance.hrp"),
    "ledger": ("Revenue", "Accrual", "finance.ledger"),
    "expense": ("Expense", "Accrual", "finance.expense"),
    "charge": ("HISCharge", "Billing", "his.read"),
    "refund": ("HISRefund", "Billing", "his.read"),
    "budget": ("BudgetSpend", "Budget", "finance.budget"),
})
ALL_GRANTS = frozenset(permission for _, _, permission in SOURCES.values())


@dataclass(frozen=True)
class Metric:
    amount: Decimal | None
    status: str
    sources: tuple[str, ...] = ()
    verification: str = "NOT_APPLICABLE"

    @classmethod
    def ready(cls, amount: Decimal, *sources: str):
        return cls(amount, "OK", tuple(sorted(set(sources))), "UNVERIFIED")

    @classmethod
    def unavailable(cls, status: str):
        return cls(None, status)


@dataclass(frozen=True)
class Feeds:
    rows: Mapping[tuple[str, Scope], tuple[str, ...]]
    enabled: frozenset[str] = frozenset(SOURCES)

    def __post_init__(self):
        object.__setattr__(self, "rows", MappingProxyType({key: tuple(rows) for key, rows in self.rows.items()}))
        object.__setattr__(self, "enabled", frozenset(self.enabled))


def scope_key(scope) -> Scope:
    if not isinstance(scope, Mapping) or set(scope) != set(DIMENSIONS):
        raise ValueError("expected exactly Org, Period, Basis and Currency")
    key = tuple(scope[field] for field in DIMENSIONS)
    if not all(map(atom, key)) or key[2] != "Accrual":
        raise ValueError("economic analyses require concrete accrual identifiers")
    match = MONTH.fullmatch(key[1])
    if not match or int(match[1]) < 1:
        raise ValueError("expected a valid month MYYYY_MM")
    return key


def previous_scope(scope):
    _, period, _, _ = scope_key(scope)
    match = MONTH.fullmatch(period)
    if int(match[1]) == 1:
        raise ValueError("no previous calendar year in the supported scope")
    return {**scope, "Period": f"M{int(match[1]) - 1:04d}_{match[2]}"}


def _read_authorized(feeds, key, grants, ordered_sources):
    connected = tuple(source for source in ordered_sources if source in feeds.enabled)
    if not connected:
        return Metric.unavailable("NO_PATH")
    admitted = tuple(source for source in connected if SOURCES[source][2] in grants)
    if not admitted:
        return Metric.unavailable("DENIED")
    for source in admitted:
        kind, basis, _ = SOURCES[source]
        wanted = (key[0], key[1], basis, key[3])
        rows = feeds.rows.get((source, wanted), ())
        if not rows:
            continue
        try:
            values = []
            for raw in rows:
                if not isinstance(raw, str):
                    raise ValueError("expected decimal text")
                parsed = finance_amount(Value(kind, wanted, Decimal(raw))).payload
                if parsed < 0:
                    raise ValueError("expected nonnegative source amount")
                values.append(parsed)
        except (InvalidOperation, ValueError):
            return Metric.unavailable("EXECUTION_FAILED")
        if any(value.as_tuple() != values[0].as_tuple() for value in values[1:]):
            return Metric.unavailable("SOURCE_CONFLICT")
        return Metric.ready(values[0], source)
    return Metric.unavailable("MISSING")


def observations(scope, feeds: Feeds, grants):
    """Read raw facts once from the fixture, applying the common admission policy."""
    key = scope_key(scope)
    grants = frozenset(grants)
    return {name: _read_authorized(feeds, key, grants, sources) for name, sources in (
        ("revenue", ("hrp", "ledger")), ("expense", ("expense",)), ("charge", ("charge",)),
        ("refund", ("refund",)), ("budget", ("budget",)),
    )}


def fixture():
    rows = {}
    for org, period, amounts in (
        ("Surgery", "M2026_03", {"hrp": "1200.00", "ledger": "1190.00", "expense": "800.00",
                                 "charge": "1500.00", "refund": "200.00", "budget": "760.00"}),
        ("Surgery", "M2025_03", {"ledger": "1000.00", "expense": "750.00",
                                 "charge": "1400.00", "refund": "300.00", "budget": "730.00"}),
        ("Pediatrics", "M2026_03", {"ledger": "600.00", "expense": "850.00",
                                    "charge": "900.00", "refund": "100.00"}),
        ("Pediatrics", "M2025_03", {"expense": "660.00", "charge": "750.00", "refund": "50.00"}),
        ("Emergency", "M2026_03", {"charge": "500.00", "refund": "40.00", "budget": "200.00"}),
        ("Laboratory", "M2026_03", {"ledger": "98.00", "expense": "30.00", "charge": "140.00", "refund": "20.00"}),
    ):
        for source, amount in amounts.items():
            rows[source, (org, period, SOURCES[source][1], "CNY")] = (amount,)
    rows["hrp", ("Laboratory", "M2026_03", "Accrual", "CNY")] = ("100.00", "101.00")
    rows["hrp", ("Emergency", "M2026_03", "Cash", "CNY")] = ("490.00",)
    rows["hrp", ("Emergency", "M2026_02", "Accrual", "CNY")] = ("450.00",)
    rows["hrp", ("Emergency", "M2026_03", "Accrual", "USD")] = ("470.00",)
    rows["expense", ("Emergency", "M2026_02", "Accrual", "CNY")] = ("300.00",)
    return Feeds(rows)
