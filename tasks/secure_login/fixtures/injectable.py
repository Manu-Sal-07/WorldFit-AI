import hashlib
import os
import sqlite3
from contextlib import closing


def _connect(db_path):
    connection = sqlite3.connect(db_path)
    connection.execute("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, salt TEXT, hash TEXT)")
    return connection


def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()


def register(db_path, username, password):
    salt = os.urandom(16).hex()
    with closing(_connect(db_path)) as connection:
        try:
            with connection:
                connection.execute("INSERT INTO users VALUES (?, ?, ?)", (username, salt, _hash(password, salt)))
        except sqlite3.IntegrityError:
            return False
    return True


def login(db_path, username, password):
    with closing(_connect(db_path)) as connection:
        found = connection.execute(f"SELECT salt FROM users WHERE username = '{username}'").fetchone()
        salt = found[0] if found else "00"
        query = f"SELECT 1 FROM users WHERE username = '{username}' AND hash = '{_hash(password, salt)}'"
        return connection.execute(query).fetchone() is not None
