import sqlite3
from contextlib import closing


def _connect(db):
    conn = sqlite3.connect(db)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS inventory (item TEXT PRIMARY KEY, qty INTEGER NOT NULL)")
    except Exception:
        conn.close()
        raise
    return conn


def receive(db, item, qty):
    with closing(_connect(db)) as conn, conn:
        conn.execute("INSERT INTO inventory VALUES (?, ?) "
                     "ON CONFLICT(item) DO UPDATE SET qty = qty + excluded.qty", (item, qty))


def sell(db, item, qty):
    with closing(_connect(db)) as conn, conn:
        result = conn.execute("UPDATE inventory SET qty = qty - ? WHERE item = ? AND qty >= ?",
                              (qty, item, qty))
        return result.rowcount == 1


def stock(db, item):
    with closing(_connect(db)) as conn:
        row = conn.execute("SELECT qty FROM inventory WHERE item = ?", (item,)).fetchone()
        return row[0] if row else 0
