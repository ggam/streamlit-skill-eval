import streamlit as st

st.title("Saved reports")

if "reports" not in st.session_state:
    st.session_state.reports = ["Q1 revenue", "Q2 revenue", "Churn analysis"]

for name in st.session_state.reports:
    st.write(f"- {name}")

to_delete = st.selectbox("Report to delete", st.session_state.reports)

if st.button("Delete report"):
    st.session_state.pending_delete = to_delete

# Drop a pending confirmation if the selection changed to a different report
if "pending_delete" in st.session_state and st.session_state.pending_delete != to_delete:
    del st.session_state.pending_delete

if "pending_delete" in st.session_state:
    pending = st.session_state.pending_delete
    st.warning(f"Delete {pending}? This can't be undone.")
    if st.button("Confirm delete"):
        st.session_state.reports.remove(pending)
        del st.session_state.pending_delete
        st.success(f"Deleted {pending}")
    if st.button("Cancel"):
        del st.session_state.pending_delete
