"""Fictional monthly hospital feeds shared by both experimental arms."""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from ancl.demo import SOURCE_ORIGINS, subtract
from ancl.semantics import Value

DIMENSIONS = ("Org", "Period", "Basis", "Currency")
Scope = tuple[str, str, str, str]
DEFAULT = ("Cardiology", "M2026_01", "Accrual", "CNY")


def finance_amount(value: Value) -> Value:
    amount = value.payload
    if (not isinstance(amount, Decimal) or not amount.is_finite()
            or not -2 <= amount.as_tuple().exponent <= 0 or amount.adjusted() >= 36):
        raise ValueError(f"{value.type_name}: invalid finance amount (finite, up to 36 integer and 2 fractional digits)")
    if value.type_name in {"Revenue", "Expense", "BudgetSpend"} and amount < 0:
        raise ValueError(f"{value.type_name}: invalid finance amount (must be nonnegative)")
    return value


def calculate_surplus(revenue: Value, expense: Value) -> Value:
    # The difference of two nonnegative amounts in this domain fits the same
    # signed domain. The existing 38-digit subtract traps any inexact operation.
    return finance_amount(subtract(revenue, expense, "Surplus"))


@dataclass(frozen=True)
class Feeds:
    ledger: Mapping[tuple[str, Scope], str]
    archive: Mapping[tuple[str, Scope], str]
    origins: Mapping[str, frozenset[str]]

    def read(self, kind: str, scope: Scope) -> Value:
        rows = self.archive if kind == "Reference" else self.ledger
        try:
            raw = rows[kind, scope]
        except KeyError:
            raise ValueError(f"missing {kind} for {scope}") from None
        if not isinstance(raw, str):
            raise ValueError(f"{kind}: invalid finance amount (expected decimal text)")
        try:
            value = Decimal(raw)
        except InvalidOperation:
            raise ValueError(f"{kind}: invalid finance amount (invalid decimal text)") from None
        return finance_amount(Value(kind, scope, value))

    def has_reference(self, scope: Scope) -> bool:
        return ("Reference", scope) in self.archive


def scope_key(scope: Mapping[str, str]) -> Scope:
    if set(scope) != set(DIMENSIONS):
        raise ValueError("expected exactly Org, Period, Basis and Currency")
    org, period, basis, currency = (scope[name] for name in DIMENSIONS)
    if basis != "Accrual":
        raise ValueError("monthly operating surplus requires an accrual scope")
    return org, period, basis, currency


def fixture() -> Feeds:
    other_dept = ("Neurology", *DEFAULT[1:])
    other_month = (DEFAULT[0], "M2026_02", *DEFAULT[2:])
    other_currency = (*DEFAULT[:3], "USD")
    budget = (*DEFAULT[:2], "Budget", DEFAULT[3])
    gap = ("Oncology", *DEFAULT[1:])
    return Feeds(
        {("Revenue", DEFAULT): "1250.00", ("Expense", DEFAULT): "950.00",
         ("Revenue", other_dept): "500.00", ("Expense", other_dept): "750.00",
         ("Revenue", other_month): "600.00", ("Expense", other_month): "100.00",
         ("Revenue", other_currency): "100.00", ("Expense", other_currency): "90.00",
         ("BudgetSpend", budget): "700.00", ("Revenue", gap): "1100.00",
         ("BudgetSpend", (*gap[:2], "Budget", gap[3])): "650.00"},
        {("Reference", DEFAULT): "300.00", ("Reference", other_dept): "-250.00",
         ("Reference", other_month): "501.00"},
        SOURCE_ORIGINS.copy(),
    )
