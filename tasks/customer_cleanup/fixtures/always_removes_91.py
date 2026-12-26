import csv


def ten_digits(phone):
    digits = "".join(c for c in phone if c.isdigit()).lstrip("0")
    return digits[2:] if digits.startswith("91") else digits


def clean_customers(src_csv, dst_csv):
    seen = set()
    with open(src_csv, encoding="utf-8", newline="") as src, open(dst_csv, "w", encoding="utf-8", newline="") as dst:
        reader, writer = csv.reader(src), csv.writer(dst)
        writer.writerow(next(reader))
        for name, phone, city, notes in reader:
            phone = ten_digits(phone)
            if phone not in seen:
                seen.add(phone)
                writer.writerow([name, phone, city, notes])
    return len(seen)
