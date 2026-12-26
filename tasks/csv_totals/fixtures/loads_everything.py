import csv


def category_totals(csv_path):
    with open(csv_path, encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    totals = {}
    for row in rows:
        amount = int(row["quantity"]) * float(row["unit_price"])
        totals[row["category"]] = totals.get(row["category"], 0.0) + amount
    return totals
