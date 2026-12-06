"""The application's selected inventory host and authority, ready to use."""

from dataclasses import replace

from ancl import Resolver

from .host import TOOL_DOCS, inventory_host


def connect(stock, grants) -> Resolver:
    """Bind inventory for this request, retaining exactly the caller's authorized grants."""
    host = replace(inventory_host(stock), capability_docs=TOOL_DOCS.copy())
    return Resolver(host, ("stock",), frozenset(grants), frozenset({"pure", "read"}))
