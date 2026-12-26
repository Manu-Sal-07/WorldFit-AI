import hashlib
import sqlite3
from contextlib import closing


def _connect(db_path):
    connection = sqlite3.connect(db_path)
    connection.execute("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT)")
    return connection


def register(db_path, username, password):
    with closing(_connect(db_path)) as connection:
        try:
            with connection:
                connection.execute("INSERT INTO users VALUES (?, ?)", (username, hashlib.sha256(password.encode()).hexdigest()))
        except sqlite3.IntegrityError:
            return False
    return True


def login(db_path, username, password):
    with closing(_connect(db_path)) as connection:
        row = connection.execute("SELECT password FROM users WHERE username = ?", (username,)).fetchone()
    return row is not None and row[0] == hashlib.sha256(password.encode()).hexdigest()
