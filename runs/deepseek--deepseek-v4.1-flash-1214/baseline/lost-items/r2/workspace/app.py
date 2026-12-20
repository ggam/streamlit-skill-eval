import streamlit as st

st.title("Shopping list")

st.session_state.setdefault("shopping_items", [])


def add_item():
    item = st.session_state.get("new_item", "").strip()
    if item:
        st.session_state["shopping_items"].append(item)
        st.session_state.new_item = ""


new_item = st.text_input("New item", key="new_item")
st.button("Add", on_click=add_item)

compact = st.toggle("Compact view")

items = st.session_state["shopping_items"]
st.write(f"{len(items)} items")
if compact:
    st.write(", ".join(items))
else:
    for item in items:
        st.write(f"- {item}")
