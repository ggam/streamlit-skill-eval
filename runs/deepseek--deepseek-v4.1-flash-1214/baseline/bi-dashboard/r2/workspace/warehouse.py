"""Queries against the sales warehouse.

Every call runs a query on the warehouse, which takes a couple of seconds.
"""

from __future__ import annotations

import os
import time
from datetime import date
from pathlib import Path

import pandas as pd

_DATA = Path(__file__).parent / "data"
_LATENCY_S = float(os.environ.get("WAREHOUSE_LATENCY_S", "2"))

REGIONS = ["North", "South", "East", "West"]
CATEGORIES = ["Hardware", "Software", "Services", "Training"]


def daily_sales(start: date, end: date) -> pd.DataFrame:
    """Orders, units, and revenue per day, region, and product category.

    Covers start to end, both included. Data starts on 2025-01-01 and is loaded
    up to the end of the last full month.
    """
    time.sleep(_LATENCY_S)
    sales = pd.read_csv(_DATA / "daily_sales.csv", parse_dates=["date"])
    in_range = (sales["date"] >= pd.Timestamp(start)) & (sales["date"] <= pd.Timestamp(end))
    return sales.loc[in_range].reset_index(drop=True)


def monthly_targets() -> pd.DataFrame:
    """Revenue target per month (first day of the month) and region."""
    time.sleep(_LATENCY_S)
    return pd.read_csv(_DATA / "monthly_targets.csv", parse_dates=["month"])
