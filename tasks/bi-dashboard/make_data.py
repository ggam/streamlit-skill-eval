"""Generate the fixture's warehouse data. Deterministic; rerun to rebuild.

Usage: python tasks/bi-dashboard/make_data.py

Writes fixture/data/daily_sales.csv (one row per day, region and product
category, January 2025 to November 2026) and fixture/data/monthly_targets.csv
(a revenue target per month and region). Lives outside the fixture so the agent
doesn't see it.
"""

from __future__ import annotations

import csv
import math
import random
from datetime import date, timedelta
from pathlib import Path

OUT = Path(__file__).parent / "fixture" / "data"
START, END = date(2025, 1, 1), date(2026, 11, 30)
REGIONS = {"North": 1.0, "South": 0.7, "East": 1.3, "West": 0.9}
CATEGORIES = {  # (orders per day per region, average order value)
    "Hardware": (6, 820.0),
    "Software": (9, 410.0),
    "Services": (3, 2150.0),
    "Training": (2, 640.0),
}
# How each region does against its target: East beats it, South misses it.
TARGET_FACTOR = {"North": 1.02, "South": 1.12, "East": 0.95, "West": 1.04}


def main() -> None:
    rng = random.Random(18447)
    OUT.mkdir(parents=True, exist_ok=True)
    monthly: dict[tuple[str, str], float] = {}
    rows = []
    day = START
    while day <= END:
        months = (day.year - START.year) * 12 + day.month - 1
        growth = 1 + 0.012 * months
        season = 1 + 0.15 * math.sin(2 * math.pi * (day.month - 3) / 12)
        weekday = 0.55 if day.weekday() >= 5 else 1.0
        for region, scale in REGIONS.items():
            for category, (per_day, value) in CATEGORIES.items():
                mean = per_day * scale * growth * season * weekday
                orders = max(0, round(rng.gauss(mean, math.sqrt(mean))))
                units = orders * rng.randint(1, 4)
                revenue = round(orders * value * rng.uniform(0.85, 1.15), 2)
                rows.append([day.isoformat(), region, category, orders, units, revenue])
                key = (f"{day.year}-{day.month:02d}-01", region)
                monthly[key] = monthly.get(key, 0.0) + revenue
        day += timedelta(days=1)

    with (OUT / "daily_sales.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["date", "region", "category", "orders", "units", "revenue"])
        writer.writerows(rows)

    with (OUT / "monthly_targets.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["month", "region", "revenue_target"])
        for (month, region), actual in sorted(monthly.items()):
            target = actual * TARGET_FACTOR[region] * rng.uniform(0.97, 1.03)
            writer.writerow([month, region, round(target, -3)])


if __name__ == "__main__":
    main()
