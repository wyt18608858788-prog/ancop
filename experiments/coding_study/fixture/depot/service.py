"""Public depot service operations."""

from . import pricing, stock


def available_units(catalog, depot, part):
    return stock.available(stock.on_hand(catalog, depot, part),
                           stock.reserved(catalog, depot, part))


def quote(catalog, depot, part, requested):
    stock.require_count(requested)
    price = pricing.unit_price(catalog, "North", part)
    return pricing.quote_total(price, requested)
