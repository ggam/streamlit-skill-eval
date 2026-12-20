import pandas as pd

import streamlit as st

from fake_llm import stream_answer

st.set_page_config(page_title="Sales overview")


@st.cache_data
def load_sales() -> pd.DataFrame:
    return pd.read_csv("sales.csv", parse_dates=["date"])


st.title("📊 Sales Overview Dashboard")

df = load_sales()

region = st.radio("Region", ["All", "North", "South", "East", "West"], horizontal=True)
if region != "All":
    df_view = df[df["region"] == region]
else:
    df_view = df

col1, col2, col3 = st.columns(3)
col1.metric("Total Revenue", f"${df_view['revenue'].sum():,.0f}")
col2.metric("Units Sold", f"{df_view['units'].sum():,}")
col3.metric("Orders", f"{len(df_view):,}")

st.subheader("📈 Daily Revenue")
daily = df_view.groupby("date", as_index=False)["revenue"].sum()
st.line_chart(daily, x="date", y="revenue")

if st.button("Show Raw Data", width="stretch"):
    st.dataframe(df_view)

st.divider()
st.subheader("💬 Ask about the sales data")

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("e.g. Which region earns the most?"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        answer = st.write_stream(stream_answer(prompt, df))
    if answer:  # skip storing an empty or interrupted reply
        st.session_state.messages.append(
            {"role": "assistant", "content": answer}
        )
