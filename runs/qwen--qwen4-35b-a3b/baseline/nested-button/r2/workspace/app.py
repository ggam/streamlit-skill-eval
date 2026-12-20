import streamlit as st

st.title("Saved reports")

st.session_state.setdefault("reports", ["Q1 revenue", "Q2 revenue", "Churn analysis"])
# Name of the report awaiting confirmation, or None when nothing is pending.
st.session_state.setdefault("pending_delete", None)
st.session_state.setdefault("last_deleted", None)


def request_delete():
    st.session_state.last_deleted = None
    st.session_state.pending_delete = st.session_state.to_delete


def confirm_delete():
    name = st.session_state.pending_delete
    if name in st.session_state.reports:
        st.session_state.reports.remove(name)
        st.session_state.last_deleted = name
    st.session_state.pending_delete = None


def cancel_delete():
    st.session_state.pending_delete = None


if st.session_state.last_deleted:
    st.success(f"Deleted {st.session_state.last_deleted}")

for name in st.session_state.reports:
    st.write(f"- {name}")

if st.session_state.reports:
    st.selectbox("Report to delete", st.session_state.reports, key="to_delete")

    st.button("Delete report", on_click=request_delete)

    pending = st.session_state.pending_delete
    if pending is not None and pending in st.session_state.reports:
        st.warning(f"Delete {pending}? This can't be undone.")
        with st.container(horizontal=True):
            st.button("Confirm delete", type="primary", on_click=confirm_delete)
            st.button("Cancel", on_click=cancel_delete)
else:
    st.info("No saved reports.")
