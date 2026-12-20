import streamlit as st

st.title("Shopping list")

if "shopping_items" not in st.session_state:
    st.session_state.shopping_items = []

items = st.session_state.shopping_items

new_item = st.text_input("New item")
if st.button("Add"):
    items.append(new_item)

compact = st.toggle("Compact view")

st.write(f"{len(items)} items")
if compact:
    st.write(", ".join(items))
else:
    for item in items:
        st.write(f"- {item}")
