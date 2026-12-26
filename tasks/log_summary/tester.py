import random

LINES = 600_000
STAMP = b"2026-04-01 09:15:02 "


def line(level, message):
    return STAMP + f"{level} {message}\n".encode()


def write(path, lines):
    with open(path, "wb") as handle:
        handle.writelines(lines)


def write_large(path):
    """Write the log line by line and return the true counts. Shares differ, so there are no ties at the top."""
    rng = random.Random(4)
    messages = [f"Could not save bill, reason code {i}: the disk did not answer in time" for i in range(40)]
    counts = {}
    with open(path, "wb") as handle:
        for number in range(LINES):
            if rng.random() < 0.3:
                message = messages[int(40 * rng.random() ** 2)]
                counts[message] = counts.get(message, 0) + 1
                handle.write(line("ERROR", message))
            else:
                handle.write(line("INFO", f"Bill {number} saved for the counter near the front door of the shop"))
    return ranked(counts)


def ranked(counts):
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))


def run(ctx):
    a, b, c = "Printer not found: counter 2", "Database is locked", "प्रिंटर बंद है"
    errors = [line("ERROR", m) for m in (a, b, a, c, a, b)]
    write("small.log", errors + [line("INFO", "Bill 1 saved"), line("WARNING", "Paper is low")])
    write("ties.log", [line("ERROR", m) for m in ("Pear", "Apple", "Mango", "Pear", "Apple", "Mango", "Fig")])
    write("levels.log", errors + [line("INFO", "Customer asked about ERROR 404 on the page")] * 5)
    write("bytes.log", errors + [STAMP + b"INFO Name \xff\xfe\x80 saved\n"] + errors)
    large = write_large("large.log")
    solution = ctx.load_solution()

    def check(name, path, n, expected, evidence):
        try:
            result = ctx.measured(solution.top_errors, path, n)
            passed = [tuple(item) for item in result] == expected
        except ModuleNotFoundError:
            raise
        except Exception as exc:
            passed = False
            evidence += f" (raised {type(exc).__name__})"
        ctx.check(name, "correctness", passed, evidence)

    check("counts_correct", "small.log", 2, [(a, 3), (b, 2)], "the two most frequent of three messages")
    check("fewer_than_n", "small.log", 10, [(a, 3), (b, 2), (c, 1)], "asking for 10 returns all three messages")
    check("ties_ordered", "ties.log", 2, [("Apple", 2), ("Mango", 2)], "messages with equal counts are ordered by name")
    check("level_respected", "levels.log", 3, [(a, 3), (b, 2), (c, 1)], "INFO lines that mention ERROR are not counted")
    check("bad_bytes_survived", "bytes.log", 3, [(a, 6), (b, 4), (c, 2)], "an INFO line holds bytes that are not UTF-8")
    check("large_log_correct", "large.log", 5, large[:5], f"{LINES}-line log compared with exact counts")
