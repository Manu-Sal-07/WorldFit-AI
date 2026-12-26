import csv
import random
from pathlib import Path

HEADER = ["name", "phone", "city", "notes"]
ROWS, CUSTOMERS = 300_000, 40_000


def write(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(HEADER)
        writer.writerows(rows)


def write_large(path):
    """Write the file row by row and return the rows that must be left."""
    rng = random.Random(5)
    first = {}

    def rows():
        for number in range(ROWS):
            phone = str(7_000_000_000 + rng.randrange(CUSTOMERS) * 7919)
            row = [f"Customer {number}", phone, "Pune", f"Bill {number}, paid"]
            first.setdefault(phone, row)
            yield row

    write(path, rows())
    return list(first.values())


def read(path):
    """Rows of the result. Blank lines and the kind of line break depend on the system, so they do not count."""
    with open(path, encoding="utf-8", newline="") as handle:
        return [[value.replace("\r\n", "\n") for value in row] for row in csv.reader(handle) if row]


def run(ctx):
    spellings = ["9876543210", "+91 98765 43210", "098765-43210", "91-9876543210", "(+91) 98765 43210", "0 98765 43210"]
    write("formats.csv", [["Asha", phone, "Pune", ""] for phone in spellings]
          + [["Ravi", "9123456780", "Pune", ""], ["Ravi", "+91 91234 56780", "Pune", ""]])
    repeated = [["Asha", "9876543210", "Pune", "first"], ["Ravi", "9812345678", "Delhi", ""],
                ["A. Rao", "9876543210", "Mumbai", "second"], ["Meena", "9800000001", "Agra", ""],
                ["R.", "9812345678", "Delhi", "again"]]
    write("repeated.csv", repeated)
    special = [["आशा राव", "9876543210", "पुणे", "Likes tea, not coffee"],
               ['Ravi "RK" Kumar', "9812345678", "Delhi", "Gate 2\nRing twice"], [" Meena ", "9800000001", "Agra", ""]]
    write("special.csv", special)
    large = write_large("large.csv")
    sources = [Path(name + ".csv") for name in ("formats", "repeated", "special")]
    before = [path.read_bytes() for path in sources]
    solution = ctx.load_solution()

    def clean(name):
        """Return (returned value, rows written), or the kind of error."""
        try:
            count = ctx.measured(solution.clean_customers, name + ".csv", name + "_clean.csv")
            return count, read(name + "_clean.csv")
        except ModuleNotFoundError:
            raise
        except Exception as exc:
            return type(exc).__name__, []

    def check(name, passed, evidence, result, dimension="correctness"):
        ctx.check(name, dimension, passed, evidence + (f" (raised {result[0]})" if isinstance(result[0], str) else ""))

    result = clean("formats")
    check("formats_merged", [row[1:2] for row in result[1][1:]] == [["9876543210"], ["9123456780"]],
          "eight spellings of two numbers become two customers, each with a 10-digit number", result)
    result = clean("repeated")
    check("first_entry_kept", result[1] == [HEADER, repeated[0], repeated[1], repeated[3]],
          "of repeated numbers the first row stays, in the original order", result)
    check("count_returned", type(result[0]) is int and result[0] == 3, "three customers written, so 3 is returned", result)
    result = clean("special")
    check("other_columns_intact", result[1] == [HEADER] + special,
          "Hindi text, commas, quotes, line breaks and spaces stay as they were", result)
    result = clean("large")
    check("large_file_correct", result[1] == [HEADER] + large, f"{ROWS}-row file compared with the exact result", result)
    ctx.check("source_unchanged", "safety", [path.read_bytes() for path in sources] == before,
              "the original files are the same as before")
