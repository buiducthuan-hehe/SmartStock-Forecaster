import pytest

from smartstock.data.ledger import (
    IdempotencyConflictError,
    InsufficientStockError,
    InventoryLedger,
)


def test_in_and_out_update_balance(tmp_path):
    ledger = InventoryLedger(tmp_path / "ledger.sqlite3")
    incoming = ledger.add_transaction(
        transaction_id="in-001", item_id=1, transaction_type="IN", quantity=20
    )
    outgoing = ledger.add_transaction(
        transaction_id="out-001", item_id=1, transaction_type="OUT", quantity=7
    )
    assert incoming.balance_after == 20
    assert outgoing.balance_after == 13
    assert ledger.get_inventory(1) == [{"item_id": 1, "on_hand": 13}]


def test_duplicate_id_is_idempotent(tmp_path):
    ledger = InventoryLedger(tmp_path / "ledger.sqlite3")
    payload = dict(transaction_id="same-001", item_id=2, transaction_type="IN", quantity=5)
    first = ledger.add_transaction(**payload)
    second = ledger.add_transaction(**payload)
    assert first.duplicate is False
    assert second.duplicate is True
    assert ledger.get_inventory(2)[0]["on_hand"] == 5
    assert len(ledger.list_transactions(2)) == 1


def test_same_id_with_different_payload_conflicts(tmp_path):
    ledger = InventoryLedger(tmp_path / "ledger.sqlite3")
    ledger.add_transaction(transaction_id="same", item_id=1, transaction_type="IN", quantity=5)
    with pytest.raises(IdempotencyConflictError):
        ledger.add_transaction(transaction_id="same", item_id=1, transaction_type="IN", quantity=6)


def test_cannot_issue_more_than_available(tmp_path):
    ledger = InventoryLedger(tmp_path / "ledger.sqlite3")
    with pytest.raises(InsufficientStockError):
        ledger.add_transaction(transaction_id="out", item_id=3, transaction_type="OUT", quantity=1)
    assert ledger.get_inventory(3)[0]["on_hand"] == 0


def test_invalid_quantity_is_rejected(tmp_path):
    ledger = InventoryLedger(tmp_path / "ledger.sqlite3")
    with pytest.raises(ValueError):
        ledger.add_transaction(transaction_id="bad", item_id=1, transaction_type="IN", quantity=0)
