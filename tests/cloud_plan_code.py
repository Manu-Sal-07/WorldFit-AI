import pandas as pd


def category_totals(csv_path):
    frame = pd.read_csv(csv_path)
    frame["amount"] = frame["quantity"] * frame["unit_price"]
    return frame.groupby("category")["amount"].sum().to_dict()
