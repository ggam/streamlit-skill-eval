import pandas as pd
import streamlit as st

from fake_llm import stream_answer

st.title("📊 Sales Overview Dashboard")

sales_df = pd.read_csv("sales.csv", parse_dates=["date"])
df = sales_df

region = st.radio("Region", ["All", "North", "South", "East", "West"], horizontal=True)
if region != "All":
    df = df[df["region"] == region]

col1, col2, col3 = st.columns(3)
col1.metric("Total Revenue", f"${df['revenue'].sum():,.0f}")
col2.metric("Units Sold", f"{df['units'].sum():,}")
col3.metric("Orders", f"{len(df):,}")

st.subheader("📈 Daily Revenue")
daily = df.groupby("date", as_index=False)["revenue"].sum()
st.line_chart(daily, x="date", y="revenue", width="stretch")

if st.button("Show Raw Data", width="stretch"):
    st.dataframe(df, width="stretch")

st.subheader("💬 Ask about the sales data")
st.caption("Ask about regions, product categories, or overall sales.")

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Ask a question about the sales data"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        response = st.write_stream(stream_answer(prompt, sales_df))

    st.session_state.messages.append({"role": "assistant", "content": response})
