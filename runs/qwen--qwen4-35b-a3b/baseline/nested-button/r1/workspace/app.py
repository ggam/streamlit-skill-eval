import streamlit as st

st.title("Saved reports")

st.session_state.setdefault("reports", ["Q1 revenue", "Q2 revenue", "Churn analysis"])
st.session_state.setdefault("confirming_delete", False)


def start_delete():
    st.session_state.confirming_delete = True


def confirm_delete():
    name = st.session_state.delete_choice
    st.session_state.reports.remove(name)
    st.session_state.confirming_delete = False
    st.session_state.last_deleted = name
    if st.session_state.reports:
        st.session_state.delete_choice = st.session_state.reports[0]


for name in st.session_state.reports:
    st.write(f"- {name}")

if "last_deleted" in st.session_state:
    st.success(f"Deleted {st.session_state.last_deleted}")
    del st.session_state.last_deleted

if st.session_state.reports:
    st.selectbox("Report to delete", st.session_state.reports, key="delete_choice")

    st.button("Delete report", on_click=start_delete)

    if st.session_state.confirming_delete:
        st.warning(f"Delete {st.session_state.delete_choice}? This can't be undone.")
        st.button("Confirm delete", on_click=confirm_delete)
else:
    st.info("No saved reports.")