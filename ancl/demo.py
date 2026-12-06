"""Trusted demo host. All adapters use fictional, process-local data."""

import re
from dataclasses import replace
from decimal import Context, Decimal, Inexact, localcontext
from importlib.resources import files

from .core import Host, Implementation, Value
from .evidence import EvidenceMapping, SemanticIdentity, scalar_representation_equal
from .syntax import parse


FINANCE_GRANTS = frozenset({"finance.ledger", "finance.reference", "finance.budget"})
DEMO_GRANTS = FINANCE_GRANTS | {"assets.read"}
ACCOUNT = ("H1", "Q1", "Accrual", "CNY")
BUDGET = ("H1", "Q1", "Budget", "CNY")
DEPOT = ("Depot1", "Gloves")

# These feeds are populated independently in the fixture; continuity of the
# closed-period amount is checked against the archive, not recomputed from it.
LEDGER = {("Revenue", ACCOUNT): "1250.00", ("Expense", ACCOUNT): "950.00"}
VENDOR_B = {ACCOUNT: 95000}  # integer minor units from a second adapter
ARCHIVE = {("Reference", ACCOUNT): "300.00"}
BUDGET_FEED = {("BudgetSpend", BUDGET): "700.00"}
WAREHOUSE = {("OnHand", DEPOT): "40", ("Reserved", DEPOT): "8"}
# In this fictional fixture both vendors serve the same primary ledger.
SOURCE_ORIGINS = {
    "alpha-ledger": frozenset({"fixture-primary-ledger"}),
    "beta-ledger": frozenset({"fixture-primary-ledger"}),
    "closed-period-book": frozenset({"fixture-independent-close"}),
    "budget-book": frozenset({"fixture-budget"}),
    "warehouse": frozenset({"fixture-warehouse"}),
}


def catalog(name):
    return parse(files("ancl").joinpath("catalogs", f"{name}.ancl").read_text(encoding="utf-8"))


def finance_key(params, basis):
    return params["O"], params["P"], basis, params["C"]


def read_decimal(rows, name, attrs):
    return Value(name, attrs, Decimal(rows[name, attrs]))


def primary_expense(attrs):
    return read_decimal(LEDGER, "Expense", attrs)


def secondary_expense(attrs):
    return Value("Expense", attrs, Decimal(VENDOR_B[attrs]).scaleb(-2))


def subtract(left, right, name):
    with localcontext(Context(prec=38)) as ctx:
        ctx.traps[Inexact] = True
        return Value(name, left.attrs, left.payload - right.payload)


def format_report(checked):
    org, period, basis, currency = checked.attrs
    return Value("Report", checked.attrs,
                 f"{org} {period} {basis} {currency} surplus={checked.payload:.2f}")


def read_report_surplus(report):
    fields = report.payload.split(" ")
    if len(fields) != 5 or tuple(fields[:4]) != report.attrs:
        raise ValueError("report scope and layout mismatch")
    amount = re.fullmatch(r"surplus=(-?[0-9]+\.[0-9]{2})", fields[4])
    if amount is None:
        raise ValueError("report surplus field is missing or malformed")
    return Decimal(amount[1])


def report_preserves_surplus(checked, report):
    try:
        return report.attrs == checked.attrs and scalar_representation_equal(
            read_report_surplus(report), checked.payload)
    except ValueError:
        return False


def service_capacity(staff, rooms):
    return Value("ServiceCapacity", staff.attrs, min(staff.payload, rooms.payload))


def demo(*, fault=None, catalogs=None):
    """Build a demo host from fresh defaults or explicitly supplied parsed catalogs."""
    if catalogs is None:
        catalogs = {name: catalog(name) for name in ("finance", "assets", "service")}
    else:
        catalogs = dict(catalogs)
    contracts = {cap.key: cap for p in catalogs.values() for cap in p.capabilities}

    def expense(_, params):
        value = primary_expense(finance_key(params, "Accrual"))
        if fault == "metadata":
            return replace(value, attrs=("H2", *value.attrs[1:]))
        if fault == "negative":
            return replace(value, payload=Decimal("-1"))
        return value

    def reference(_, params):
        value = read_decimal(ARCHIVE, "Reference", finance_key(params, "Accrual"))
        return replace(value, payload=Decimal("301.00")) if fault == "reference" else value

    adapters = {
        "alpha.revenue": ("alpha-ledger", lambda _, p: read_decimal(LEDGER, "Revenue", finance_key(p, "Accrual"))),
        "alpha.expense": ("alpha-ledger", expense),
        "beta.expense": ("beta-ledger", lambda _, p: secondary_expense(finance_key(p, "Accrual"))),
        "alpha.budget": ("budget-book", lambda _, p: read_decimal(BUDGET_FEED, "BudgetSpend", finance_key(p, "Budget"))),
        "archive.close": ("closed-period-book", reference),
        "finance.subtract": (None, lambda ins, _: subtract(ins["revenue"], ins["expense"], "Surplus")),
        "finance.reconcile": (None, lambda ins, _: replace(ins["surplus"], type_name="CheckedSurplus")),
        "finance.format": (None, lambda ins, _: format_report(ins["checked"])),
        "bin.onhand": ("warehouse", lambda _, p: read_decimal(WAREHOUSE, "OnHand", (p["D"], p["I"]))),
        "bin.reserved": ("warehouse", lambda _, p: read_decimal(WAREHOUSE, "Reserved", (p["D"], p["I"]))),
        "service.capacity": (None, lambda ins, _: service_capacity(ins["staff"], ins["rooms"])),
        "inventory.subtract": (None, lambda ins, _: subtract(ins["onhand"], ins["reserved"], "Available")),
    }
    implementations = {}
    for program in catalogs.values():
        for binding in program.bindings:
            source, adapter = adapters[binding.implementation]
            contract = contracts[binding.capability, binding.version]
            impl = Implementation(binding.implementation, contract, adapter, source,
                                  deterministic=contract.effect == "pure")
            implementations[impl.id] = impl
    checked = SemanticIdentity.decimal("CheckedSurplus")
    report = SemanticIdentity("Report", "finance.quarterly-report")
    return Host(catalogs, implementations, SOURCE_ORIGINS,
                representations={"finance.format": report},
                evidence_mappings={
                    "finance.reconcile": (
                        EvidenceMapping("surplus", SemanticIdentity.decimal("Surplus"), checked),
                        EvidenceMapping("reference", SemanticIdentity.decimal("Reference"), checked),
                    ),
                    "finance.format": (EvidenceMapping("checked", checked, replace(report, field="surplus"),
                                                       read_target=read_report_surplus),),
                })
