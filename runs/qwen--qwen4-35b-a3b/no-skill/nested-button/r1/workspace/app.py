import streamlit as st

st.title("Saved reports")

if "reports" not in st.session_state:
    st.session_state.reports = ["Q1 revenue", "Q2 revenue", "Churn analysis"]

for name in st.session_state.reports:
    st.write(f"- {name}")

to_delete = st.selectbox("Report to delete", st.session_state.reports)

if st.button("Delete report"):
    st.session_state.pending_delete = to_delete

if "pending_delete" in st.session_state:
    st.warning(f"Delete {st.session_state.pending_delete}? This can't be undone.")
    col1, col2 = st.columns(2)
    if col1.button("Confirm delete"):
        name = st.session_state.pop("pending_delete")
        st.session_state.reports.remove(name)
        st.success(f"Deleted {name}")
    if col2.button("Cancel"):
        st.session_state.pop("pending_delete", None)
