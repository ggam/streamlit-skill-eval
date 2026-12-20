import streamlit as st

st.title("Saved reports")

if "reports" not in st.session_state:
    st.session_state.reports = ["Q1 revenue", "Q2 revenue", "Churn analysis"]

if "pending_delete" not in st.session_state:
    st.session_state.pending_delete = None

if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))

for name in st.session_state.reports:
    st.write(f"- {name}")

to_delete = st.selectbox("Report to delete", st.session_state.reports)

if st.button("Delete report"):
    st.session_state.pending_delete = to_delete

pending = st.session_state.pending_delete
if pending is not None and pending in st.session_state.reports:
    st.warning(f"Delete {pending}? This can't be undone.")
    if st.button("Confirm delete"):
        st.session_state.reports.remove(pending)
        st.session_state.pending_delete = None
        st.session_state.flash = f"Deleted {pending}"
        st.rerun()
else:
    st.session_state.pending_delete = None
