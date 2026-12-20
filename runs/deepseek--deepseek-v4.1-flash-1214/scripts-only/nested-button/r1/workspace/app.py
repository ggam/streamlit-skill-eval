import streamlit as st

st.title("Saved reports")

if "reports" not in st.session_state:
    st.session_state.reports = ["Q1 revenue", "Q2 revenue", "Churn analysis"]

for name in st.session_state.reports:
    st.write(f"- {name}")

to_delete = st.selectbox("Report to delete", st.session_state.reports)

if st.session_state.get("flash"):
    st.success(st.session_state.flash)
    st.session_state.flash = None

if st.button("Delete report"):
    st.session_state.pending_delete = to_delete

if st.session_state.get("pending_delete"):
    st.warning(f"Delete {st.session_state.pending_delete}? This can't be undone.")
    with st.container(horizontal=True):
        if st.button("Confirm delete"):
            report = st.session_state.pending_delete
            if report in st.session_state.reports:
                st.session_state.reports.remove(report)
                st.session_state.flash = f"Deleted {report}"
            st.session_state.pending_delete = None
            st.rerun()
        if st.button("Cancel"):
            st.session_state.pending_delete = None
            st.rerun()
