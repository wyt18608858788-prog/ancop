"""Recognize a submission in one operator-observed Codex JSONL turn."""


def declared_delivery(events):
    """Return the timestamp of an exact final assistant submission, if any."""
    candidate = None
    active = False
    for observed, event in events:
        kind = event["type"]
        if kind == "turn.started":
            active = True
            candidate = None
        elif kind == "item.started":
            candidate = None
        elif kind == "item.completed":
            item = event["item"]
            candidate = None
            if item["type"] == "agent_message" and item["text"].strip() == "DELIVERY: SUBMITTED":
                candidate = observed
        elif kind == "turn.completed":
            return candidate if active else None
        elif kind in {"turn.failed", "error"}:
            return None
    return None
