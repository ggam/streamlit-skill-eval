"""Generate the fixture's product catalog. Deterministic; rerun to rebuild.

Usage: python tasks/catalog-editor/make_data.py

Writes fixture/products.csv: 45 products with a unique SKU. Lives outside the
fixture so the agent doesn't see it.
"""

from __future__ import annotations

import csv
import random
from pathlib import Path

OUT = Path(__file__).parent / "fixture" / "products.csv"
CATEGORIES = {
    "Hardware": ["Laptop stand", "USB-C dock", "Monitor arm", "Keyboard", "Mouse", "Webcam"],
    "Software": ["Backup suite", "Antivirus", "Office license", "Design tool", "VPN seat"],
    "Services": ["Onsite repair", "Setup visit", "Data migration", "Health check"],
    "Training": ["Excel course", "Security workshop", "Onboarding day"],
}


def main() -> None:
    rng = random.Random(4471)
    rows = []
    number = 1000
    for category, names in CATEGORIES.items():
        prefix = category[:2].upper()
        for name in names:
            for tier in ("Basic", "Pro", "Max")[: rng.randint(2, 3)]:
                number += rng.randint(1, 9)
                price = round(rng.uniform(15, 900) * (1.0 if tier == "Basic" else 1.6), 2)
                rows.append(
                    {
                        "sku": f"{prefix}-{number}",
                        "name": f"{name} {tier}",
                        "category": category,
                        "price": price,
                        "stock": rng.randint(0, 250) if category == "Hardware" else 0,
                        "active": rng.random() > 0.15,
                    }
                )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} products -> {OUT}")


if __name__ == "__main__":
    main()
