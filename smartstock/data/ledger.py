"""SQLite inventory ledger with atomic stock updates and idempotent transactions.

The ledger is operational/demo data, not historical inventory from the Kaggle dataset.
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class LedgerError(Exception):
    """Base exception for ledger operations."""


class InsufficientStockError(LedgerError):
    pass


class IdempotencyConflictError(LedgerError):
    """An idempotency key was reused with a different transaction payload."""


@dataclass(frozen=True)
class TransactionResult:
    transaction_id: str
    item_id: int
    transaction_type: str
    quantity: int
    balance_after: int
    created_at: str
    duplicate: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "transaction_id": self.transaction_id,
            "item_id": self.item_id,
            "transaction_type": self.transaction_type,
            "quantity": self.quantity,
            "balance_after": self.balance_after,
            "created_at": self.created_at,
            "duplicate": self.duplicate,
        }


class InventoryLedger:
    """Persist IN/OUT transactions and calculate stock from the transaction log."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        if db_path is None:
            configured = os.getenv("SMARTSTOCK_LEDGER_DB")
            if configured:
                db_path = configured
            else:
                root = Path(__file__).resolve().parents[2]
                db_path = root / "smartstock" / "data" / "processed" / "inventory.sqlite3"
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=15, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 15000")
        return conn

    def _initialize(self) -> None:
        with closing(self._connect()) as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS inventory_transactions (
                transaction_id TEXT PRIMARY KEY,
                item_id INTEGER NOT NULL CHECK(item_id > 0),
                transaction_type TEXT NOT NULL CHECK(transaction_type IN ('IN','OUT')),
                quantity INTEGER NOT NULL CHECK(quantity > 0),
                balance_after INTEGER NOT NULL CHECK(balance_after >= 0),
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )""")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_inventory_item_created ON inventory_transactions(item_id, created_at)")

    @staticmethod
    def _balance(conn: sqlite3.Connection, item_id: int) -> int:
        row = conn.execute(
            "SELECT COALESCE(SUM(CASE transaction_type WHEN 'IN' THEN quantity ELSE -quantity END), 0) AS balance "
            "FROM inventory_transactions WHERE item_id = ?", (item_id,)
        ).fetchone()
        return int(row["balance"])

    def add_transaction(
        self, *, transaction_id: str, item_id: int, transaction_type: str,
        quantity: int, note: str = "",
    ) -> TransactionResult:
        transaction_type = transaction_type.upper()
        if not transaction_id or not transaction_id.strip():
            raise ValueError("transaction_id must not be empty")
        if item_id <= 0:
            raise ValueError("item_id must be greater than zero")
        if quantity <= 0:
            raise ValueError("quantity must be greater than zero")
        if transaction_type not in {"IN", "OUT"}:
            raise ValueError("transaction_type must be IN or OUT")

        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute(
                "SELECT * FROM inventory_transactions WHERE transaction_id = ?", (transaction_id,)
            ).fetchone()
            if existing:
                same = (
                    existing["item_id"] == item_id
                    and existing["transaction_type"] == transaction_type
                    and existing["quantity"] == quantity
                    and existing["note"] == note
                )
                if not same:
                    conn.rollback()
                    raise IdempotencyConflictError(
                        "transaction_id already exists with a different payload"
                    )
                conn.commit()
                return TransactionResult(
                    transaction_id, item_id, transaction_type, quantity,
                    int(existing["balance_after"]), existing["created_at"], True,
                )

            current = self._balance(conn, item_id)
            new_balance = current + quantity if transaction_type == "IN" else current - quantity
            if new_balance < 0:
                conn.rollback()
                raise InsufficientStockError(
                    f"insufficient stock for item {item_id}: available={current}, requested={quantity}"
                )
            created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
            conn.execute(
                "INSERT INTO inventory_transactions "
                "(transaction_id,item_id,transaction_type,quantity,balance_after,note,created_at) "
                "VALUES (?,?,?,?,?,?,?)",
                (transaction_id, item_id, transaction_type, quantity, new_balance, note, created_at),
            )
            conn.commit()
            return TransactionResult(
                transaction_id, item_id, transaction_type, quantity, new_balance, created_at, False
            )

    def get_inventory(self, item_id: int | None = None) -> list[dict[str, int]]:
        with closing(self._connect()) as conn:
            if item_id is None:
                rows = conn.execute(
                    "SELECT item_id, COALESCE(SUM(CASE transaction_type WHEN 'IN' THEN quantity ELSE -quantity END),0) AS on_hand "
                    "FROM inventory_transactions GROUP BY item_id ORDER BY item_id"
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT ? AS item_id, COALESCE(SUM(CASE transaction_type WHEN 'IN' THEN quantity ELSE -quantity END),0) AS on_hand "
                    "FROM inventory_transactions WHERE item_id = ?", (item_id, item_id)
                ).fetchall()
        return [{"item_id": int(r["item_id"]), "on_hand": int(r["on_hand"])} for r in rows]

    def list_transactions(self, item_id: int | None = None, limit: int = 100) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn:
            if item_id is None:
                rows = conn.execute(
                    "SELECT transaction_id,item_id,transaction_type,quantity,balance_after,note,created_at "
                    "FROM inventory_transactions ORDER BY rowid DESC LIMIT ?", (limit,)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT transaction_id,item_id,transaction_type,quantity,balance_after,note,created_at "
                    "FROM inventory_transactions WHERE item_id=? ORDER BY rowid DESC LIMIT ?",
                    (item_id, limit),
                ).fetchall()
        return [dict(r) for r in rows]
