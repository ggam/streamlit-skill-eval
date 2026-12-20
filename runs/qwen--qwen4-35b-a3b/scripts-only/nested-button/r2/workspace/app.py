import streamlit as st

st.title("Saved reports")

if "reports" not in st.session_state:
    st.session_state.reports = ["Q1 revenue", "Q2 revenue", "Churn analysis"]

for name in st.session_state.reports:
    st.write(f"- {name}")

to_delete = st.selectbox("Report to delete", st.session_state.reports)

if st.button("Delete report"):
    st.session_state.confirm_delete = True

if st.session_state.get("confirm_delete"):
    st.warning(f"Delete {to_delete}? This can't be undone.")
    if st.button("Confirm delete"):
        st.session_state.reports.remove(to_delete)
        st.session_state.confirm_delete = False
        st.success(f"Deleted {to_delete}")
