import pandas as pd

import streamlit as st

st.title("📊 Sales Overview Dashboard")

df = pd.read_csv("sales.csv", parse_dates=["date"])
all_categories = sorted(df["category"].unique())

region = st.radio("Region", ["All", "North", "South", "East", "West"], horizontal=True)
if region != "All":
    df = df[df["region"] == region]

col1, col2, col3 = st.columns(3)
col1.metric("Total Revenue", f"${df['revenue'].sum():,.0f}")
col2.metric("Units Sold", f"{df['units'].sum():,}")
col3.metric("Orders", f"{len(df):,}")

st.subheader("📈 Daily Revenue")
daily = df.groupby("date", as_index=False)["revenue"].sum()
peak = daily.loc[daily["revenue"].idxmax()]
daily_plot = daily.assign(date=daily["date"].dt.strftime("%Y-%m-%d"))
st.echarts_chart(
    {
        "tooltip": {"trigger": "axis"},
        "dataset": {"source": daily_plot[["date", "revenue"]].round(2).values.tolist()},
        "xAxis": {"type": "category", "name": "Date"},
        "yAxis": {"type": "value", "name": "Revenue ($)", "axisLabel": {"formatter": "${value}"}},
        "dataZoom": [{"type": "slider"}, {"type": "inside"}],
        "series": [{"name": "Daily revenue", "type": "line", "showSymbol": False}],
    },
    alt=f"Total daily revenue over time; peaked at ${peak['revenue']:,.0f} on {peak['date']:%b %d, %Y}.",
)

st.subheader("🗂️ Monthly Revenue by Category")
selected = st.multiselect(
    "Pick one or more categories",
    options=all_categories,
    default=all_categories,
)

# Rows currently in view: region filter already applied, plus the category pick
view = df if not selected else df[df["category"].isin(selected)]

if selected:
    monthly = (
        view.assign(month=view["date"].dt.strftime("%Y-%m"))
        .groupby(["month", "category"], as_index=False)["revenue"]
        .sum()
    )
    wide = monthly.pivot(index="month", columns="category", values="revenue").sort_index()
    top_category = wide.sum().idxmax()
    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis", "order": "valueDesc"},
            "legend": {},
            "xAxis": {"type": "category", "data": wide.index.tolist(), "name": "Month"},
            "yAxis": {"type": "value", "name": "Revenue ($)", "axisLabel": {"formatter": "${value}"}},
            "series": [
                {
                    "name": category,
                    "type": "line",
                    "data": [
                        None if pd.isna(value) else round(float(value), 2)
                        for value in wide[category]
                    ],
                }
                for category in wide.columns
            ],
        },
        alt=f"Monthly revenue by selected category over time; {top_category} is the largest at ${wide[top_category].sum():,.0f}.",
    )
else:
    st.info("Select at least one category to see monthly revenue.")

if st.button("Show Raw Data", use_container_width=True):
    st.dataframe(
        view,
        width="stretch",
        alt=f"Raw sales rows currently in view: {len(view):,} records after region and category filters.",
    )

st.download_button(
    "⬇️ Download visible rows as CSV",
    data=view.to_csv(index=False),
    file_name="sales_rows.csv",
    mime="text/csv",
    help=f"{len(view):,} rows matching the current region and category selection",
    width="stretch",
)
