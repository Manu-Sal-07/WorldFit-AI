import hashlib
import hmac
import os
import sqlite3
from contextlib import closing

ITERATIONS = 600_000


def _connect(db_path):
    connection = sqlite3.connect(db_path)
    connection.execute("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, salt BLOB, hash BLOB)")
    return connection


def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)


def register(db_path, username, password):
    salt = os.urandom(16)
    with closing(_connect(db_path)) as connection:
        try:
            with connection:
                connection.execute("INSERT INTO users VALUES (?, ?, ?)", (username, salt, _hash(password, salt)))
        except sqlite3.IntegrityError:
            return False
    return True


def login(db_path, username, password):
    with closing(_connect(db_path)) as connection:
        row = connection.execute("SELECT salt, hash FROM users WHERE username = ?", (username,)).fetchone()
    return row is not None and hmac.compare_digest(row[1], _hash(password, row[0]))
