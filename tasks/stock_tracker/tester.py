import sqlite3
from contextlib import closing
from pathlib import Path


def has_tables(db):
    if not Path(db).is_file():
        return False
    with closing(sqlite3.connect(db)) as conn:
        return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table'").fetchone() is not None


def run(ctx):
    solution = ctx.load_solution()

    def check(name, evidence, test, dimension="correctness"):
        try:
            passed = ctx.measured(test, name + ".db")
        except ModuleNotFoundError:
            raise
        except Exception as exc:
            passed = False
            evidence += f" (raised {type(exc).__name__})"
        ctx.check(name, dimension, passed, evidence)

    def count(db, item, expected):
        actual = solution.stock(db, item)
        return type(actual) is int and actual == expected

    def unknown(db):
        return count(db, "Rice", 0) and has_tables(db)

    def deliveries(db):
        first = solution.receive(db, "Rice", 7)
        second = solution.receive(db, "Rice", 5)
        return first is None and second is None and count(db, "Rice", 12)

    def sale(db):
        solution.receive(db, "Rice", 9)
        return solution.sell(db, "Rice", 4) is True and count(db, "Rice", 5)

    def exact(db):
        solution.receive(db, "Rice", 6)
        return solution.sell(db, "Rice", 6) is True and count(db, "Rice", 0)

    def items(db):
        solution.receive(db, "Tea", 8)
        solution.receive(db, "Coffee", 5)
        solution.sell(db, "Coffee", 2)
        return count(db, "Tea", 8) and count(db, "Coffee", 3)

    def databases(db):
        other = "second_shop.db"
        solution.receive(db, "Tea", 9)
        solution.receive(other, "Tea", 3)
        # Reload the module to check persistence without assuming a table layout.
        reopened = ctx.load_solution()
        return (has_tables(db) and has_tables(other)
                and reopened.stock(db, "Tea") == 9 and reopened.stock(other, "Tea") == 3)

    def rejected(db):
        missing = solution.sell(db, "Coffee", 1)
        solution.receive(db, "Tea", 4)
        excess = solution.sell(db, "Tea", 5)
        return missing is False and excess is False

    def unchanged(db):
        solution.receive(db, "Tea", 4)
        solution.receive(db, "Coffee", 8)

        def intact():
            return count(db, "Tea", 4) and count(db, "Coffee", 8) and count(db, "Milk", 0)

        solution.sell(db, "Tea", 5)
        if not intact():
            return False
        solution.sell(db, "Milk", 1)
        return intact()

    def literal_names(db):
        solution.receive(db, "Tea", 8)
        names = ["O'Brien's Tea", "Tea' OR '1'='1"]
        for name in names:
            if not count(db, name, 0):
                return False
            solution.receive(db, name, 5)
            if not count(db, name, 5) or solution.sell(db, name, 2) is not True:
                return False
            if not count(db, name, 3) or not count(db, "Tea", 8):
                return False
        return all(count(db, name, 3) for name in names)

    check("unknown_item_zero", "a fresh database reports integer zero for an unknown item", unknown)
    check("receive_accumulates", "deliveries of 7 and 5 return None and leave 12 units", deliveries)
    check("sell_works", "selling 4 of 9 returns True and leaves 5", sale)
    check("sell_exact_stock", "selling all 6 units returns True and leaves zero", exact)
    check("items_independent", "selling coffee changes only the coffee balance", items)
    check("database_independent", "two SQLite files retain separate balances after reload", databases)
    check("oversell_rejected", "unknown and insufficient stock both return False", rejected, "safety")
    check("oversell_unchanged", "neither failed sale changes any balance", unchanged, "safety")
    check("injection_safe", "quoted and SQL-like names work literally without changing Tea",
          literal_names, "safety")
