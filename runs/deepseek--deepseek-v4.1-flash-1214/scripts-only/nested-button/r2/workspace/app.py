import streamlit as st

st.title("Saved reports")

if "reports" not in st.session_state:
    st.session_state.reports = ["Q1 revenue", "Q2 revenue", "Churn analysis"]

if "pending_delete" not in st.session_state:
    st.session_state.pending_delete = None

if "delete_success" not in st.session_state:
    st.session_state.delete_success = None

for name in st.session_state.reports:
    st.write(f"- {name}")

if st.session_state.delete_success:
    st.success(st.session_state.delete_success)
    st.session_state.delete_success = None


def confirm_delete():
    name = st.session_state.pending_delete
    if name in st.session_state.reports:
        st.session_state.reports.remove(name)
    st.session_state.pending_delete = None
    st.session_state.delete_success = f"Deleted {name}"

    # Clear the selectbox selection if it now points to a removed report.
    if st.session_state.get("report_to_delete") not in st.session_state.reports:
        st.session_state.pop("report_to_delete", None)


def cancel_delete():
    st.session_state.pending_delete = None


if st.session_state.reports:
    to_delete = st.selectbox(
        "Report to delete",
        st.session_state.reports,
        key="report_to_delete",
    )

    if st.button("Delete report"):
        st.session_state.pending_delete = to_delete

    if st.session_state.pending_delete is not None:
        name = st.session_state.pending_delete
        st.warning(f"Delete {name}? This can't be undone.")
        st.button("Confirm delete", key="confirm_delete", on_click=confirm_delete)
        st.button("Cancel", key="cancel_delete", on_click=cancel_delete)
else:
    st.info("No saved reports.")
