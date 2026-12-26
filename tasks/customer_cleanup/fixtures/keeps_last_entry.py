import csv


def clean_customers(src_csv, dst_csv):
    customers = {}
    with open(src_csv, encoding="utf-8", newline="") as src:
        reader = csv.reader(src)
        header = next(reader)
        for name, phone, city, notes in reader:
            phone = "".join(c for c in phone if c.isdigit())[-10:]
            customers[phone] = [name, phone, city, notes]
    with open(dst_csv, "w", encoding="utf-8", newline="") as dst:
        csv.writer(dst).writerows([header, *customers.values()])
    return len(customers)
