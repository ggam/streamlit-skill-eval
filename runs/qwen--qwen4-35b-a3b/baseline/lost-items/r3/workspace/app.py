import streamlit as st

st.title("Shopping list")

st.session_state.setdefault("items", [])

with st.form("add_item_form"):
    new_item = st.text_input("New item")
    submitted = st.form_submit_button("Add")

if submitted and new_item:
    st.session_state["items"].append(new_item)

compact = st.toggle("Compact view")

items = st.session_state["items"]

st.write(f"{len(items)} items")
if compact:
    st.write(", ".join(items))
else:
    for item in items:
        st.write(f"- {item}")