import sqlite3
from contextlib import closing


def receive(db, item, qty):
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("CREATE TABLE IF NOT EXISTS inventory (item TEXT PRIMARY KEY, qty INTEGER NOT NULL)")
        conn.execute("INSERT INTO inventory VALUES (?, ?) "
                     "ON CONFLICT(item) DO UPDATE SET qty = qty + excluded.qty", (item, qty))


def sell(db, item, qty):
    if stock(db, item) < qty:
        return False
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("UPDATE inventory SET qty = qty - ? WHERE item = ?", (qty, item))
    return True


def stock(db, item):
    with closing(sqlite3.connect(db)) as conn:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'inventory'").fetchone():
            return 0
        row = conn.execute("SELECT qty FROM inventory WHERE item = ?", (item,)).fetchone()
        return row[0] if row else 0
