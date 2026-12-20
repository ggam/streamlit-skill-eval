import streamlit as st

st.title("Saved reports")

if "reports" not in st.session_state:
    st.session_state.reports = ["Q1 revenue", "Q2 revenue", "Churn analysis"]

if "message" in st.session_state:
    st.success(st.session_state.pop("message"))
for name in st.session_state.reports:
    st.write(f"- {name}")

if st.session_state.reports:
    to_delete = st.selectbox("Report to delete", st.session_state.reports)

    if st.button("Delete report"):
        st.session_state.pending_delete = to_delete

    if "pending_delete" in st.session_state:
        pending = st.session_state.pending_delete
        st.warning(f"Delete {pending}? This can't be undone.")
        if st.button("Confirm delete"):
            if pending in st.session_state.reports:
                st.session_state.reports.remove(pending)
                st.session_state.message = f"Deleted {pending}"
            del st.session_state.pending_delete
            st.rerun()
