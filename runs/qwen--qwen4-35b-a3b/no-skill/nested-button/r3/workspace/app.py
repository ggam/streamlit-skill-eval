import streamlit as st

st.title("Saved reports")

if "reports" not in st.session_state:
    st.session_state.reports = ["Q1 revenue", "Q2 revenue", "Churn analysis"]

for name in st.session_state.reports:
    st.write(f"- {name}")

to_delete = st.selectbox("Report to delete", st.session_state.reports)

if st.button("Delete report"):
    st.session_state.confirming_delete = to_delete

if st.session_state.get("confirming_delete"):
    st.warning(f"Delete {st.session_state.confirming_delete}? This can't be undone.")
    col1, col2 = st.columns(2)
    if col1.button("Confirm delete"):
        st.session_state.reports.remove(st.session_state.confirming_delete)
        st.session_state.pop("confirming_delete", None)
        st.success(f"Deleted {st.session_state.confirming_delete}")
    if col2.button("Cancel"):
        st.session_state.pop("confirming_delete", None)
        st.rerun()
