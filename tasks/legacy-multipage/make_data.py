"""Generate the fixture's data files. Deterministic: rerun to get the same CSVs."""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).parent / "fixture" / "data"
REGIONS = ["North", "South", "East", "West"]
CATEGORIES = ["Hardware", "Software", "Services", "Training"]
PRODUCTS = {
    "Hardware": ["Laptop", "Monitor", "Dock", "Keyboard", "Headset"],
    "Software": ["Office suite", "Antivirus", "Backup", "Design tool"],
    "Services": ["Setup", "Repair", "Data recovery", "Install"],
    "Training": ["Workshop", "Online course", "Certification"],
}
PRICE = {"Hardware": 240.0, "Software": 90.0, "Services": 150.0, "Training": 300.0}


def main() -> None:
    rng = random.Random(42)
    DATA.mkdir(parents=True, exist_ok=True)
    start = date(2025, 1, 1)
    with (DATA / "orders.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "store", "region", "category", "product", "units", "revenue"])
        for day in range(365):
            d = start + timedelta(days=day)
            for _ in range(rng.randint(4, 9)):
                region = rng.choice(REGIONS)
                category = rng.choice(CATEGORIES)
                units = rng.randint(1, 12)
                price = PRICE[category] * rng.uniform(0.8, 1.2)
                w.writerow([
                    d.isoformat(), f"{region} {rng.randint(1, 3)}", region, category,
                    rng.choice(PRODUCTS[category]), units, round(units * price, 2),
                ])  # fmt: skip
    with (DATA / "inventory.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sku", "product", "category", "region", "stock", "reorder_level"])
        n = 0
        for category, products in PRODUCTS.items():
            for product in products:
                for region in REGIONS:
                    n += 1
                    w.writerow([
                        f"SKU-{n:04d}", product, category, region,
                        rng.randint(0, 120), rng.choice([10, 20, 30]),
                    ])  # fmt: skip


if __name__ == "__main__":
    main()
