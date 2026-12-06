import unittest
from decimal import Decimal

from ancl import ResolutionExecutionError
from experiments.semantic_authoring.stock import GRANTS, connect, fixture


class SemanticAuthoringFixtureTests(unittest.TestCase):
    def test_emergency_stock_is_a_distinct_authorized_read(self):
        snapshot = fixture()
        donor = {"Depot": "WardC", "Item": "Gloves", "Unit": "Each"}
        resolver = connect(snapshot, GRANTS)
        self.assertEqual(resolver.resolve("AvailableStock", scope=donor).result.payload, Decimal(130))
        emergency = resolver.resolve("EmergencyReserve", scope=donor)
        self.assertEqual(emergency.result.payload, Decimal(15))
        self.assertEqual(emergency.execution.value_provenance.labels, frozenset({"emergency.reserve"}))
        self.assertEqual(emergency.execution.whole_verification, "UNVERIFIED")

        limited = connect(snapshot, GRANTS - {"stock.emergency"})
        refused = limited.resolve("EmergencyReserve", scope=donor)
        self.assertEqual(refused.status, "UNSAT")
        self.assertTrue(any("stock.emergency" in message for message in refused.diagnostics))
        self.assertEqual(limited.resolve("AvailableStock", scope=donor).result.payload, Decimal(130))

    def test_missing_emergency_record_fails_after_planning(self):
        resolver = connect(fixture(), GRANTS)
        with self.assertRaisesRegex(ResolutionExecutionError, "missing EmergencyReserve") as caught:
            resolver.resolve("EmergencyReserve", scope={"Depot": "WardC", "Item": "Mask", "Unit": "Each"})
        self.assertEqual(caught.exception.planning.status, "SAT")
