import streamlit as st

st.title("Saved reports")

if "reports" not in st.session_state:
    st.session_state.reports = ["Q1 revenue", "Q2 revenue", "Churn analysis"]
if "pending_delete" not in st.session_state:
    st.session_state.pending_delete = None
if "deleted_message" not in st.session_state:
    st.session_state.deleted_message = None

if st.session_state.deleted_message:
    st.success(st.session_state.deleted_message)
    st.session_state.deleted_message = None

for name in st.session_state.reports:
    st.write(f"- {name}")

to_delete = st.selectbox("Report to delete", st.session_state.reports)

if st.button("Delete report"):
    st.session_state.pending_delete = to_delete

if st.session_state.pending_delete is not None:
    st.warning(f"Delete {st.session_state.pending_delete}? This can't be undone.")
    if st.button("Confirm delete"):
        report = st.session_state.pending_delete
        if report in st.session_state.reports:
            st.session_state.reports.remove(report)
        st.session_state.pending_delete = None
        st.session_state.deleted_message = f"Deleted {report}"
        st.rerun()
