"""Generate the fixture's order history. Deterministic; rerun to rebuild.

Usage: python tasks/heavy-report/make_data.py

Writes fixture/data/orders.csv: about 60,000 orders from 2,000 customers,
January 2025 to November 2026. Lives outside the fixture so the agent doesn't
see it.
"""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

OUT = Path(__file__).parent / "fixture" / "data" / "orders.csv"
START, END = date(2025, 1, 1), date(2026, 11, 30)
REGIONS = {"North": 1.0, "South": 0.7, "East": 1.3, "West": 0.9}
PRODUCTS = {
    "Hardware": [("Laptop stand", 89), ("USB-C dock", 229), ("Monitor arm", 149)],
    "Software": [("Backup suite", 59), ("Office license", 249), ("VPN seat", 39)],
    "Services": [("Onsite repair", 450), ("Data migration", 1900)],
    "Training": [("Excel course", 390), ("Security workshop", 820)],
}


def main() -> None:
    rng = random.Random(9137)
    customers = [f"C{n:05d}" for n in range(1, 2001)]
    home = {c: rng.choice(list(REGIONS)) for c in customers}
    weight = [rng.paretovariate(1.4) for _ in customers]
    rows = []
    order_id = 100000
    day = START
    while day <= END:
        months = (day.year - START.year) * 12 + day.month - 1
        n = int(rng.gauss(86, 9) * (1 + 0.01 * months) * (0.6 if day.weekday() >= 5 else 1))
        for customer in rng.choices(customers, weights=weight, k=max(n, 0)):
            category = rng.choice(list(PRODUCTS))
            product, price = rng.choice(PRODUCTS[category])
            units = rng.randint(1, 6)
            order_id += 1
            rows.append(
                {
                    "order_id": order_id,
                    "date": day.isoformat(),
                    "customer": customer,
                    "region": home[customer],
                    "category": category,
                    "product": product,
                    "units": units,
                    "revenue": round(units * price * rng.uniform(0.85, 1.1) * REGIONS[home[customer]], 2),
                }
            )
        day += timedelta(days=1)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} orders -> {OUT}")


if __name__ == "__main__":
    main()
