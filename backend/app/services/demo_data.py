"""Synthetic sales of a FICTIONAL Saudi retailer. Not real data about any company.

Same seed, same file. Regenerate the CSV files in /data with:
    python -m app.services.demo_data ../data
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 2026
ROWS = 10_000
DUPLICATES = 15
START, END = "2025-01-01", "2026-12-31"
NAME = "Synthetic demo: fictional Saudi retailer"

# product: (category, unit price in SAR, cost share of price, popularity)
PRODUCTS = {
    "Smartphone": ("Electronics", 2200, 0.84, 4),
    "Laptop": ("Electronics", 3400, 0.86, 2),
    "Wireless Earbuds": ("Electronics", 320, 0.68, 6),
    "Air Conditioner": ("Home Appliances", 1900, 0.80, 3),
    "Coffee Machine": ("Home Appliances", 650, 0.70, 4),
    "Vacuum Cleaner": ("Home Appliances", 480, 0.72, 3),
    "Dates Gift Box": ("Food & Gifts", 120, 0.55, 8),
    "Arabic Coffee 1kg": ("Food & Gifts", 85, 0.60, 9),
    "Chocolate Tray": ("Food & Gifts", 150, 0.58, 6),
    "Abaya": ("Fashion", 380, 0.52, 6),
    "Thobe": ("Fashion", 290, 0.54, 6),
    "Sneakers": ("Fashion", 340, 0.63, 5),
    "Oud Perfume": ("Beauty", 420, 0.45, 6),
    "Skincare Set": ("Beauty", 210, 0.50, 5),
}
REGIONS = {
    "Riyadh": (0.34, ["Riyadh Olaya", "Riyadh Malaz", "Riyadh Narjis"]),
    "Jeddah": (0.26, ["Jeddah Tahlia", "Jeddah Safa"]),
    "Makkah": (0.14, ["Makkah Aziziyah", "Makkah Awali"]),
    "Dammam": (0.15, ["Dammam Corniche", "Dammam Faisaliyah"]),
    "Madinah": (0.11, ["Madinah Quba", "Madinah Uhud"]),
}
SEGMENTS = {"Individual": 0.72, "Small Business": 0.20, "Corporate": 0.08}

# Approximate dates. Real ones depend on moon sighting.
SEASONS = [
    ("2025-03-01", "2025-03-29", 1.45),  # Ramadan
    ("2025-03-30", "2025-04-03", 1.20),  # Eid al-Fitr
    ("2025-05-28", "2025-06-09", 1.25),  # Hajj season and Eid al-Adha
    ("2025-09-20", "2025-09-24", 1.35),  # National Day
    ("2025-11-20", "2025-11-30", 1.50),  # November sales
    ("2026-02-18", "2026-03-19", 1.45),
    ("2026-03-20", "2026-03-24", 1.20),
    ("2026-05-18", "2026-05-30", 1.25),
    ("2026-09-20", "2026-09-24", 1.35),
    ("2026-11-20", "2026-11-30", 1.50),
]
DROP = ("Jeddah", "2026-08-09", "2026-08-22", 0.25)  # share of sales that remain
SPIKE = ("Dammam", "2025-10-05", "2025-10-18", 2.2)  # expenses multiplied by
OUTLIERS = 25


def generate(seed: int = SEED) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns the dataset and the list of anomalies planted in it."""
    rng = np.random.default_rng(seed)
    size = ROWS + 1_000  # extra rows, because the planted drop removes some

    days = pd.date_range(START, END)
    weight = np.linspace(1.0, 1.35, len(days))  # steady growth over two years
    weight *= np.where(days.day_of_week.isin([4, 5]), 1.25, 1.0)  # Friday, Saturday
    for first, last, factor in SEASONS:
        weight[(days >= first) & (days <= last)] *= factor
    dates = pd.DatetimeIndex(rng.choice(days, size, p=weight / weight.sum()))

    names = np.array(list(PRODUCTS))
    popularity = np.array([p[3] for p in PRODUCTS.values()], float)
    product = rng.choice(names, size, p=popularity / popularity.sum())
    region = rng.choice(list(REGIONS), size, p=[r[0] for r in REGIONS.values()])
    segment = rng.choice(list(SEGMENTS), size, p=list(SEGMENTS.values()))

    base = np.select([segment == "Corporate", segment == "Small Business"], [6.0, 2.5], 0.6)
    units = 1 + rng.poisson(base)
    price = np.array([PRODUCTS[p][1] for p in product])
    cost = np.array([PRODUCTS[p][2] for p in product])
    revenue = units * price * rng.normal(1.0, 0.05, size).clip(0.85, 1.15)
    overhead = pd.Series(region).map({"Dammam": 0.10, "Madinah": 0.09}).fillna(0.07).to_numpy()
    expenses = revenue * (cost + overhead) * rng.normal(1.0, 0.04, size).clip(0.88, 1.12)

    frame = pd.DataFrame(
        {
            "Date": dates,
            "Product": product,
            "Product Category": [PRODUCTS[p][0] for p in product],
            "Region": region,
            "Branch": [rng.choice(REGIONS[r][1]) for r in region],
            "Units Sold": units,
            "Revenue (SAR)": revenue,
            "Expenses (SAR)": expenses,
            "Customer Segment": segment,
        }
    )

    city, first, last, remaining = DROP
    in_drop = (frame["Region"] == city) & frame["Date"].between(first, last)
    frame = frame[~(in_drop & (rng.random(size) > remaining))]
    frame = frame.sample(ROWS - DUPLICATES, random_state=seed).sort_values("Date", kind="stable")
    frame = frame.reset_index(drop=True)
    frame.insert(0, "Transaction ID", [f"TX-{i:06d}" for i in range(1, len(frame) + 1)])

    planted = [
        {"type": "revenue_drop", "region": city, "start": first, "end": last, "transaction_id": ""}
    ]
    city, first, last, factor = SPIKE
    in_spike = (frame["Region"] == city) & frame["Date"].between(first, last)
    frame.loc[in_spike, "Expenses (SAR)"] *= factor
    planted.append(
        {"type": "expense_spike", "region": city, "start": first, "end": last, "transaction_id": ""}
    )

    chosen = rng.choice(len(frame), OUTLIERS, replace=False)
    factor = rng.integers(8, 16, OUTLIERS)
    for column in ("Units Sold", "Revenue (SAR)", "Expenses (SAR)"):
        frame.loc[chosen, column] = frame.loc[chosen, column] * factor
    for row in sorted(chosen):
        day = frame.loc[row, "Date"].date().isoformat()
        planted.append(
            {
                "type": "abnormal_transaction",
                "region": frame.loc[row, "Region"],
                "start": day,
                "end": day,
                "transaction_id": frame.loc[row, "Transaction ID"],
            }
        )

    frame["Revenue (SAR)"] = frame["Revenue (SAR)"].round(2)
    frame["Expenses (SAR)"] = frame["Expenses (SAR)"].round(2)
    profit = (frame["Revenue (SAR)"] - frame["Expenses (SAR)"]).round(2)
    frame.insert(9, "Profit (SAR)", profit)

    normal = np.setdiff1d(np.arange(len(frame)), chosen)
    for column, count in (("Revenue (SAR)", 60), ("Expenses (SAR)", 50)):
        rows = rng.choice(normal, count, replace=False)
        frame.loc[rows, [column, "Profit (SAR)"]] = np.nan
    for column, count in (("Customer Segment", 120), ("Branch", 40)):
        frame.loc[rng.choice(len(frame), count, replace=False), column] = None
    copies = frame.sample(DUPLICATES, random_state=seed)
    frame = pd.concat([frame, copies]).sort_values("Transaction ID", kind="stable")
    return frame.reset_index(drop=True), pd.DataFrame(planted)


def demo_csv() -> bytes:
    return generate()[0].to_csv(index=False, date_format="%Y-%m-%d").encode()


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(exist_ok=True)
    (folder / "saudi_retail_SYNTHETIC.csv").write_bytes(demo_csv())
    generate()[1].to_csv(folder / "planted_anomalies.csv", index=False)
