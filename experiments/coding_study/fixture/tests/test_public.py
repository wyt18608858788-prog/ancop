from decimal import Decimal
from pathlib import Path
import unittest

from depot.catalog import load_catalog
from depot.service import available_units, quote


class DepotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(Path(__file__).resolve().parents[1] / "catalog.csv")

    def test_stock_is_scoped(self):
        self.assertEqual(available_units(self.catalog, "North", "Bolt"), 7)
        self.assertEqual(available_units(self.catalog, "South", "Bolt"), 9)

    def test_unreserved_stock_has_a_zero_floor(self):
        self.assertEqual(available_units(self.catalog, "South", "Seal"), 0)

    def test_two_units_are_undiscounted(self):
        self.assertEqual(quote(self.catalog, "North", "Bolt", 2), Decimal("4.70"))

    def test_invalid_quantity_rejected(self):
        with self.assertRaises(ValueError):
            quote(self.catalog, "North", "Bolt", -1)

    def test_missing_scoped_stock_raises(self):
        with self.assertRaises(KeyError):
            available_units(self.catalog, "West", "Bolt")
