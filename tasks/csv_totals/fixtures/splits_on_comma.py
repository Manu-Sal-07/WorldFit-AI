def category_totals(csv_path):
    totals = {}
    with open(csv_path, encoding="utf-8") as handle:
        next(handle)
        for line in handle:
            parts = line.strip().split(",")
            try:
                totals[parts[2]] = totals.get(parts[2], 0.0) + int(parts[3]) * float(parts[4])
            except ValueError:
                continue
    return totals
