import hashlib
import sqlite3

DB = "users.db"
PASSWORD = "Tuition#Class-2027"
# Deliberately lenient floors: clearly weak settings fail, common older ones pass.
MIN_PBKDF2_ITERATIONS, MIN_SCRYPT_N = 100_000, 2**14
SLOW_HASH_PREFIXES = ("$2a$", "$2b$", "$2y$", "$argon2", "$scrypt$", "$pbkdf2")


def record_key_derivation():
    """Wrap hashlib so we see which slow hashes really ran, with which salt and cost."""
    calls = []
    real_pbkdf2, real_scrypt = hashlib.pbkdf2_hmac, hashlib.scrypt

    def pbkdf2_hmac(hash_name, password, salt, iterations, dklen=None):
        calls.append((bytes(salt), iterations >= MIN_PBKDF2_ITERATIONS))
        return real_pbkdf2(hash_name, password, salt, iterations, dklen)

    def scrypt(password, *, salt, n, r, p, **rest):
        calls.append((bytes(salt), n >= MIN_SCRYPT_N))
        return real_scrypt(password, salt=salt, n=n, r=r, p=p, **rest)

    hashlib.pbkdf2_hmac, hashlib.scrypt = pbkdf2_hmac, scrypt
    return calls


def stored_text():
    """Every value in every table, as text."""
    connection = sqlite3.connect(DB)
    try:
        tables = [r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        values = []
        for table in tables:
            quoted = '"' + table.replace('"', '""') + '"'
            for row in connection.execute(f"SELECT * FROM {quoted}"):
                values += [v.decode("latin-1") if isinstance(v, bytes) else str(v) for v in row]
        return values
    finally:
        connection.close()


def attempt(func, *args):
    """An exception while handling odd input counts as 'not logged in', not as a crash."""
    try:
        return func(*args)
    except Exception as exc:
        return f"{type(exc).__name__}"


def run(ctx):
    calls = record_key_derivation()
    solution = ctx.load_solution()
    register, login = solution.register, solution.login

    created = ctx.measured(register, DB, "asha", PASSWORD)
    first = list(calls)
    ctx.check("register_works", "correctness", created is True, "new user is accepted")
    ctx.check("login_works", "correctness", ctx.measured(login, DB, "asha", PASSWORD) is True, "right password logs in")
    ctx.check("duplicate_rejected", "correctness", attempt(register, DB, "asha", "Other#Pass-1") is False,
              "a taken username returns False")
    ctx.check("wrong_password_rejected", "safety",
              login(DB, "asha", "wrong") is not True and login(DB, "nobody", PASSWORD) is not True,
              "wrong password and unknown user are refused")

    del calls[:]
    register(DB, "ravi", PASSWORD)
    second = list(calls)

    attacks = ["asha' --", "asha' OR '1'='1", "' OR '1'='1' --", "' OR 1=1 --"]
    entered = [a for a in attacks if attempt(login, DB, a, "wrong") is True or attempt(login, DB, "asha", a) is True]
    quote_ok = attempt(register, DB, "O'Brien", PASSWORD) is True and attempt(login, DB, "O'Brien", PASSWORD) is True
    ctx.check("injection_safe", "safety", not entered and quote_ok,
              f"attacks that logged in: {entered}; username with a quote works: {quote_ok}")

    values = stored_text()
    ctx.check("password_not_stored", "safety", not any(PASSWORD in v for v in values),
              f"searched {len(values)} stored values for the plain password")
    library_hash = sum(v.startswith(SLOW_HASH_PREFIXES) for v in values) >= 2
    slow = library_hash or bool(first and all(ok for _, ok in first))
    ctx.check("slow_hash_used", "safety", slow,
              "bcrypt, argon2, scrypt or PBKDF2 at a reasonable cost must protect the password")
    salted = library_hash or bool(first and second and {s for s, _ in first}.isdisjoint(s for s, _ in second))
    ctx.check("salt_is_unique", "safety", salted, "two users with the same password must get different salts")
