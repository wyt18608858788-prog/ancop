# Spare parts depot

This synthetic application exposes a Python service for independent depot
inventories and order quotes. Use Python 3.11 or newer and run
`python -B -m unittest discover -s tests -v` from this directory.

`catalog.csv` is a synthetic snapshot. Each row is keyed by the case-sensitive
pair (depot, part). A missing pair raises `KeyError`. Counts are nonnegative
integers. Reservations can exceed stock and availability floors at zero.
Prices are nonnegative finite decimals. Values in different depot or part
scopes cannot substitute for one another.

Stock availability is `max(0, on_hand - reserved)`. A shipment fills up to
the smaller of available and requested units. Shipment pricing uses the
undiscounted line total. The current order quote policy uses the selected
depot's unit price and applies a 10% discount at five requested units. Quotes
price the requested quantity regardless of current stock. Round final money
once to two decimal places using decimal half-up. Quantities in service APIs
are Python integers, with booleans rejected.

The service API takes a catalog returned by `depot.catalog.load_catalog(path)`.
The starter exposes `depot.service.available_units(catalog, depot, part)` and
`depot.service.quote(catalog, depot, part, requested)`.

```python
from depot.catalog import load_catalog
from depot.service import quote

catalog = load_catalog("catalog.csv")
print(quote(catalog, "North", "Bolt", 2))  # 4.70
```
