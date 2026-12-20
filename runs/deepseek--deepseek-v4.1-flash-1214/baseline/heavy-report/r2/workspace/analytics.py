"""Data access and models for the sales report. Owned by the data team: don't change.

Reading the order history goes through the data lake gateway, and the
forecast and segmentation models are slow to run, so each call takes a while.
"""

from __future__ import annotations

import time
from pathlib import Path

import pandas as pd

DATA = Path(__file__).parent / "data" / "orders.csv"


def read_orders() -> pd.DataFrame:
    """The full order history (about 60,000 rows). Takes about 1.5 s."""
    time.sleep(1.5)
    return pd.read_csv(DATA, parse_dates=["date"])


def forecast(daily_revenue: pd.Series, days: int = 30) -> pd.DataFrame:
    """Forecast daily revenue for the next `days` days. Takes about 1 s.

    daily_revenue is indexed by date. Returns columns date, forecast, low, high.
    """
    time.sleep(1.0)
    recent = daily_revenue.tail(56)
    level = float(recent.mean()) if len(recent) else 0.0
    trend = float(recent.diff().mean()) if len(recent) > 1 else 0.0
    spread = float(recent.std()) if len(recent) > 1 else 0.0
    last = daily_revenue.index.max() if len(daily_revenue) else pd.Timestamp.today()
    dates = pd.date_range(last + pd.Timedelta(days=1), periods=days, freq="D")
    values = [max(level + trend * (i + 1), 0.0) for i in range(days)]
    return pd.DataFrame(
        {
            "date": dates,
            "forecast": values,
            "low": [max(v - spread, 0.0) for v in values],
            "high": [v + spread for v in values],
        }
    )


def segment_customers(orders: pd.DataFrame) -> pd.DataFrame:
    """Score every customer and assign a segment. Takes about 1 s.

    Returns one row per customer: customer, orders, revenue, segment.
    """
    time.sleep(1.0)
    per = orders.groupby("customer").agg(orders=("order_id", "count"), revenue=("revenue", "sum"))
    cut = per["revenue"].quantile([0.5, 0.9]).tolist() if len(per) else [0, 0]
    per["segment"] = [
        "Key account" if r >= cut[1] else "Growth" if r >= cut[0] else "Occasional"
        for r in per["revenue"]
    ]
    return per.reset_index().sort_values("revenue", ascending=False)
