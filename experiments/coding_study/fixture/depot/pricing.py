"""Scoped prices and monetary rounding."""

from decimal import Decimal, ROUND_HALF_UP


def unit_price(catalog, depot, part):
    return catalog[depot, part].unit_price


def money(amount):
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def line_total(price, units):
    return money(price * units)


def quote_total(price, units):
    rate = Decimal("0.90") if units >= 5 else Decimal(1)
    return money(price * units * rate)
