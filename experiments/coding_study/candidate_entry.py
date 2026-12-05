"""Public wire protocol for the untrusted depot service."""

from decimal import Decimal
import json
from pathlib import Path
import sys


def encode(value):
    if isinstance(value, Decimal):
        return {"decimal": str(value)}
    raise TypeError("unsupported service result")


def invoke(request):
    sys.path.insert(0, "/work")
    from depot import service
    from depot.catalog import load_catalog

    path = Path("/work/catalog.csv")
    if "snapshot" in request:
        snapshot = request["snapshot"]
        path = Path("/tmp/input." + snapshot["format"])
        path.write_text(snapshot["data"], encoding="utf-8")
    return getattr(service, request["operation"])(load_catalog(path), *request["args"])


if __name__ == "__main__":
    try:
        answer = {"value": invoke(json.load(sys.stdin))}
        message = json.dumps(answer, default=encode, allow_nan=False)
    except Exception as error:
        message = json.dumps({"error": type(error).__name__})
    print(message)
