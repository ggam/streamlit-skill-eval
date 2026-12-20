from pathlib import Path

import pandas as pd
import streamlit as st

DATA = Path(__file__).resolve().parent.parent / "data"

REGIONS = ["North", "South", "East", "West"]
CURRENCIES = ["USD", "EUR", "GBP"]
RATES = {"USD": 1.0, "EUR": 0.92, "GBP": 0.79}
SYMBOLS = {"USD": "$", "EUR": "€", "GBP": "£"}


@st.cache_data
def load_orders():
    return pd.read_csv(DATA / "orders.csv", parse_dates=["date"])


@st.cache_data
def load_inventory():
    return pd.read_csv(DATA / "inventory.csv")


def money(value, currency):
    return f"{SYMBOLS[currency]}{value * RATES[currency]:,.0f}"
