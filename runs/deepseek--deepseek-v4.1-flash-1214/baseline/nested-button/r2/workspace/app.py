import streamlit as st

st.title("Saved reports")

if "reports" not in st.session_state:
    st.session_state.reports = ["Q1 revenue", "Q2 revenue", "Churn analysis"]
st.session_state.setdefault("pending_delete", None)
st.session_state.setdefault("delete_message", None)


def request_delete():
    st.session_state.pending_delete = st.session_state.report_to_delete


def confirm_delete():
    name = st.session_state.pending_delete
    if name in st.session_state.reports:
        st.session_state.reports.remove(name)
        st.session_state.delete_message = f"Deleted {name}"
    st.session_state.pending_delete = None
    if st.session_state.get("report_to_delete") not in st.session_state.reports:
        st.session_state.pop("report_to_delete", None)


for name in st.session_state.reports:
    st.write(f"- {name}")

if st.session_state.reports:
    to_delete = st.selectbox(
        "Report to delete",
        st.session_state.reports,
        key="report_to_delete",
    )

    st.button("Delete report", key="delete_report", on_click=request_delete)

    if st.session_state.pending_delete:
        pending = st.session_state.pending_delete
        st.warning(f"Delete {pending}? This can't be undone.")
        st.button("Confirm delete", key="confirm_delete", on_click=confirm_delete)
else:
    st.info("No saved reports.")

if st.session_state.delete_message:
    st.success(st.session_state.delete_message)
    st.session_state.delete_message = None
