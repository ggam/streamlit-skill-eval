import streamlit as st

st.title("Saved reports")

st.session_state.setdefault("reports", ["Q1 revenue", "Q2 revenue", "Churn analysis"])
st.session_state.setdefault("pending_delete", None)

flash = st.session_state.pop("flash", None)
if flash:
    st.success(flash)

for name in st.session_state.reports:
    st.write(f"- {name}")

if st.session_state.reports:
    to_delete = st.selectbox("Report to delete", st.session_state.reports)

    if st.button("Delete report"):
        st.session_state.pending_delete = to_delete

    pending = st.session_state.pending_delete
    if pending is not None:
        if pending not in st.session_state.reports:
            st.session_state.pending_delete = None
        else:
            st.warning(f"Delete {pending}? This can't be undone.")
            if st.button("Confirm delete"):
                st.session_state.reports.remove(pending)
                st.session_state.pending_delete = None
                st.session_state.flash = f"Deleted {pending}"
                st.rerun()
else:
    st.info("No reports left.")
