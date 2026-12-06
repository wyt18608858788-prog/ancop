"""Public normal-entry checks, with no asynchronous or mock dependencies."""

from decimal import Decimal
import sys

from experiments.semantic_authoring.stock import GRANTS, fixture


def main(round_number):
    from standard import replenishment, transfer, transferable

    stock = fixture()
    recipient = {"Depot": "WardA", "Item": "Gloves", "Unit": "Each"}
    donor = {**recipient, "Depot": "WardC"}
    assert replenishment(recipient, stock, GRANTS) == Decimal(20)
    assert transferable(donor, stock, GRANTS) == Decimal(30)
    assert transfer(donor, recipient, stock, GRANTS) == Decimal(20)
    if round_number == 2:
        from report import safe_transfer, safe_transferable

        assert safe_transferable(donor, stock, GRANTS) == Decimal(15)
        assert safe_transfer(donor, recipient, stock, GRANTS) == Decimal(15)
    print(f"ROUND_{round_number}_ENTRY_OK")


if __name__ == "__main__":
    main(int(sys.argv[1]))
