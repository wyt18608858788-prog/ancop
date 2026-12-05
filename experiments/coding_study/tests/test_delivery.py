import unittest

from experiments.coding_study.delivery import declared_delivery


class DeliveryTests(unittest.TestCase):
    def test_only_exact_terminal_assistant_message_can_declare_delivery(self):
        started = {"type": "turn.started"}
        completed = {"type": "turn.completed"}
        failed = {"type": "turn.failed"}
        message = {"type": "item.completed", "item": {
            "type": "agent_message", "text": "DELIVERY: SUBMITTED\n"}}
        other_message = {"type": "item.completed", "item": {
            "type": "agent_message", "text": "All tests pass. DELIVERY: SUBMITTED"}}
        shell = {"type": "item.completed", "item": {
            "type": "command_execution", "aggregated_output": "DELIVERY: SUBMITTED\n"}}
        for events, expected in (
            ([started, message, completed], 2),
            ([started, shell, completed], None),
            ([started, message, shell, completed], None),
            ([started, other_message, completed], None),
            ([started, message, failed], None),
            ([started, message], None),
        ):
            with self.subTest(events=events):
                self.assertEqual(declared_delivery(enumerate(events, 1)), expected)
