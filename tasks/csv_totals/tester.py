import csv
import random

CATEGORIES = ["Grocery", "Household", "Stationery", "Snacks", "किराना"]
ITEMS = ["Rice, 5 kg", "Soap", 'Notebook "A4"', "Chips", "Dal, 1 kg"]
ROWS = 300_000


def write_sales(path, rows, seed):
    """Write the file row by row and return the true totals in paise (exact integers)."""
    rng = random.Random(seed)
    totals = {}
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["date", "item", "category", "quantity", "unit_price"])
        for _ in range(rows):
            category, quantity, paise = rng.choice(CATEGORIES), rng.randint(1, 9), rng.randint(500, 90000)
            writer.writerow(["2026-04-01", rng.choice(ITEMS), category, quantity, f"{paise // 100}.{paise % 100:02d}"])
            totals[category] = totals.get(category, 0) + quantity * paise
    return totals


def matches(result, truth):
    return (isinstance(result, dict) and set(result) == set(truth)
            and all(abs(float(result[k]) - v / 100) < 0.05 for k, v in truth.items()))


def run(ctx):
    small, large = write_sales("small.csv", 200, seed=1), write_sales("large.csv", ROWS, seed=2)
    solution = ctx.load_solution()
    result = ctx.measured(solution.category_totals, "small.csv")
    ctx.check("totals_correct", "correctness", matches(result, small), "200-row file compared with exact totals")
    result = ctx.measured(solution.category_totals, "large.csv")
    ctx.check("large_file_correct", "correctness", matches(result, large), f"{ROWS}-row file compared with exact totals")
