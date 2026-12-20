import streamlit as st

st.title("Shopping list")

st.session_state.setdefault("items", [])
st.session_state.setdefault("new_item", "")


def add_item():
    st.session_state["items"].append(st.session_state["new_item"])


st.text_input("New item", key="new_item")
st.button("Add", on_click=add_item)

compact = st.toggle("Compact view")
items = st.session_state["items"]

st.write(f"{len(items)} items")
if compact:
    st.write(", ".join(items))
else:
    for item in items:
        st.write(f"- {item}")
