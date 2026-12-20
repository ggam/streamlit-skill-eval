import streamlit as st

st.title("Saved reports")

if "reports" not in st.session_state:
    st.session_state.reports = ["Q1 revenue", "Q2 revenue", "Churn analysis"]

for name in st.session_state.reports:
    st.write(f"- {name}")

if "pending_delete" not in st.session_state:
    st.session_state.pending_delete = None

if st.session_state.reports:
    to_delete = st.selectbox("Report to delete", st.session_state.reports)

    if st.button("Delete report"):
        st.session_state.pending_delete = to_delete

    if st.session_state.pending_delete is not None:
        st.warning(f"Delete {st.session_state.pending_delete}? This can't be undone.")
        if st.button("Confirm delete"):
            name = st.session_state.pending_delete
            st.session_state.reports.remove(name)
            st.session_state.pending_delete = None
            st.success(f"Deleted {name}")
else:
    st.info("No saved reports.")
