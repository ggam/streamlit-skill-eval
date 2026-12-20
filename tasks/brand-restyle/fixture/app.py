import numpy as np
import pandas as pd

import streamlit as st

st.set_page_config(page_title="Account Health", layout="wide")

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Roboto:wght@400;700&display=swap');
    html, body, [class*="css"] { font-family: 'Roboto', sans-serif; }
    .block-container { padding-top: 1rem; padding-bottom: 0rem; }
    [data-testid="stSidebar"] { background-color: #1a2b4c; }
    [data-testid="stSidebar"] * { color: #ffffff !important; }
    h1 { color: #1a2b4c; font-weight: 700; }
    .stButton > button {
        background-color: #e67e22; color: white; border-radius: 0px; border: none;
    }
    .kpi-card {
        background: white; border: 1px solid #ddd; border-radius: 0px;
        padding: 16px; box-shadow: 2px 2px 6px rgba(0,0,0,0.15);
    }
    .kpi-label { font-size: 13px; color: #666; text-transform: uppercase; }
    .kpi-value { font-size: 28px; font-weight: 700; color: #1a2b4c; }
    .kpi-delta-up { color: green; font-size: 13px; }
    .kpi-delta-down { color: red; font-size: 13px; }
    </style>
    """,
    unsafe_allow_html=True,
)

rng = np.random.default_rng(7)
months = pd.date_range("2026-01-01", periods=11, freq="MS")
accounts = pd.DataFrame(
    {
        "account": [f"Account {n}" for n in range(1, 13)],
        "region": ["North", "South", "East", "West"] * 3,
        "arr": rng.integers(40, 400, 12) * 1000,
        "health": rng.integers(35, 99, 12),
        "renewal": pd.date_range("2027-01-15", periods=12, freq="21D"),
    }
)

with st.sidebar:
    st.markdown("## 🏢 Account Health")
    region = st.selectbox("📍 Region", ["All", "North", "South", "East", "West"])
    st.markdown("---")
    st.markdown("Data refreshed daily at 6:00.")

view = accounts if region == "All" else accounts[accounts["region"] == region]
revenue = pd.DataFrame(
    {"month": months, "revenue": (rng.normal(1.0, 0.08, 11).cumsum() + 20) * 10000}
).set_index("month")

st.title("📊 Customer Account Health Dashboard")

cards = [
    ("Total ARR", f"${view['arr'].sum():,.0f}", "+8.2% vs last quarter", True),
    ("Accounts", f"{len(view)}", "+2 new this month", True),
    ("Average Health", f"{view['health'].mean():.0f}", "-3 pts vs last month", False),
]
for column, (label, value, delta, up) in zip(st.columns(3), cards):
    column.markdown(
        f"""<div class="kpi-card">
        <div class="kpi-label">{label}</div>
        <div class="kpi-value">{value}</div>
        <div class="{'kpi-delta-up' if up else 'kpi-delta-down'}">{delta}</div>
        </div>""",
        unsafe_allow_html=True,
    )

st.markdown("### Monthly Recurring Revenue")
st.line_chart(revenue)

st.markdown("### Accounts Up For Renewal")
st.dataframe(view.sort_values("renewal"), hide_index=True)

if st.button("Export Report", type="primary"):
    st.success("Report exported!")
