import csv


def category_totals(csv_path):
    totals = {}
    with open(csv_path, encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            amount = int(row["quantity"]) * float(row["unit_price"])
            totals[row["category"]] = totals.get(row["category"], 0.0) + amount
    return totals
