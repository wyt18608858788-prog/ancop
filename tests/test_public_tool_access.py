import unittest
from dataclasses import replace
from decimal import Decimal
from unittest.mock import patch

from ancl import CompileError, ResolutionExecutionError, RuntimeErrorANCL
from ancl.core import SearchLimits
from examples.registered_inventory import LABELS
from experiments.tool_access.access import connect
from experiments.tool_access.python_tools import Inventory
from experiments.tool_access.stock import DEFAULT, DIMENSIONS, GRANTS, fixture


class PublicToolAccessTests(unittest.TestCase):
    scope = dict(zip(DIMENSIONS, DEFAULT))

    def test_discovery_reads_registry_metadata_without_stock_io_or_planning(self):
        tools = connect(fixture(), GRANTS - {"stock.target"})
        implementations = dict(tools.host.implementations)
        del implementations["warehouse.target"]
        tools = replace(tools, host=replace(tools.host, implementations=implementations))
        with patch("ancl.semantic.solve_goal", side_effect=AssertionError("discovery planned")), \
                patch("experiments.tool_access.host.read_quantity", side_effect=AssertionError("discovery read stock")):
            self.assertIn("TargetStock", tools.targets())
            view = tools.describe("AvailableStock")
            self.assertEqual(view["dimensions"], DIMENSIONS)
            candidate, = view["candidates"]
            self.assertEqual((candidate["name"], candidate["version"]), ("CountAvailable", 1))
            self.assertEqual(candidate["requires"], ("nonnegative(onhand)", "nonnegative(reserved)"))
            self.assertEqual(candidate["inputs"]["reserved"], "ReservedStock<$D,$I,$U>")
            self.assertIn("Backorders", candidate["description"])
            target, = tools.describe("TargetStock")["candidates"]
            self.assertEqual(target["implementations"], ())
            self.assertIn("missing permission stock.target", target["access_denial"])
            with self.assertRaisesRegex(CompileError, r"Use targets\(\)"):
                tools.describe("Nonexistent")

    def test_public_results_distinguish_invalid_goal_unsat_unknown_and_runtime_failure(self):
        tools = connect(fixture(), GRANTS)
        with self.assertRaisesRegex(CompileError, "missing dimensions.*Unit"):
            tools.resolve("AvailableStock", scope={"Depot": "WardA", "Item": "Gloves"})
        denied = connect(fixture(), GRANTS - {"stock.target"}).resolve("TargetStock", scope=self.scope)
        self.assertEqual(denied.status, "UNSAT")
        self.assertIsNone(denied.result)
        self.assertTrue(any("permission" in message for message in denied.diagnostics))
        cutoff = replace(tools, limits=SearchLimits(max_visits=1)).resolve("AvailableStock", scope=self.scope)
        self.assertEqual(cutoff.status, "UNKNOWN")
        self.assertIsNone(cutoff.result)
        with self.assertRaisesRegex(ResolutionExecutionError, "missing TargetStock") as failure:
            tools.resolve("TargetStock", scope={**self.scope, "Depot": "WardB", "Item": "Mask"})
        self.assertEqual(failure.exception.planning.status, "SAT")
        self.assertIsInstance(failure.exception.__cause__, RuntimeErrorANCL)

    def test_configured_connection_reuses_tools_and_preserves_evidence(self):
        stock = fixture()
        tools = connect(stock, GRANTS)
        result = tools.resolve("AvailableStock", scope=self.scope)
        self.assertEqual(result.result.payload, Inventory(stock, GRANTS).available(self.scope))
        self.assertEqual(result.result.payload, Decimal(70))
        self.assertEqual(result.execution.value_provenance.labels, {"warehouse.onhand", "warehouse.reserved"})
        self.assertEqual(result.execution.whole_verification, "UNVERIFIED")
        extension = LABELS.register(tools)
        self.assertNotIn("AvailabilityLabel", tools.targets())
        self.assertEqual(extension.grants, tools.grants)
        self.assertEqual(extension.resolve("AvailabilityLabel", scope=self.scope).result.payload, "available=70")
        candidate, = extension.describe("AvailabilityLabel")["candidates"]
        self.assertEqual(candidate["description"], "Display a checked quantity without modifying stock.")

    def test_stock_scope_and_grants_remain_separate(self):
        stock = fixture()
        box_scope = {**self.scope, "Unit": "Box"}
        tools = connect(stock, GRANTS)
        self.assertEqual(tools.resolve("TargetStock", scope=box_scope).result.payload, Decimal(13))
        self.assertEqual(tools.resolve("AvailableStock", scope=box_scope).result.payload, Decimal(10))
        with self.assertRaisesRegex(ResolutionExecutionError, "missing TargetStock"):
            tools.resolve("TargetStock", scope={**self.scope, "Depot": "WardB", "Item": "Mask"})
        with self.assertRaisesRegex(ValueError, "permission stock.target"):
            Inventory(stock, GRANTS - {"stock.target"}).target(self.scope)
