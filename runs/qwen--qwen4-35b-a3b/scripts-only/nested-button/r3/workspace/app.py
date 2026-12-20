import streamlit as st

st.title("Saved reports")

if "reports" not in st.session_state:
    st.session_state.reports = ["Q1 revenue", "Q2 revenue", "Churn analysis"]

# Reserve the list's position but render it after the delete handling below,
# so it always reflects deletions made in the same rerun.
list_area = st.empty()

to_delete = st.selectbox(
    "Report to delete", st.session_state.reports, disabled=not st.session_state.reports
)

if st.button("Delete report", disabled=not st.session_state.reports):
    st.session_state.pending_delete = to_delete

# The confirmation must live outside the "Delete report" button branch:
# clicking "Confirm delete" reruns the script, and on that rerun the
# "Delete report" button is not pressed, so anything nested inside it
# would disappear before the click could register.
if "pending_delete" in st.session_state:
    pending = st.session_state.pending_delete
    st.warning(f"Delete {pending}? This can't be undone.")

    with st.container(horizontal=True):
        if st.button("Confirm delete", type="primary"):
            st.session_state.reports.remove(pending)
            del st.session_state.pending_delete
            st.success(f"Deleted {pending}")
        if st.button("Cancel"):
            del st.session_state.pending_delete

if not st.session_state.reports:
    st.info("No saved reports.")
else:
    list_area.markdown("\n".join(f"- {name}" for name in st.session_state.reports))