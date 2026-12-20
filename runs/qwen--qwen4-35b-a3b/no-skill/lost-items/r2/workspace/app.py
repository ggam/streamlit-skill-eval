import streamlit as st

st.title("Shopping list")

if "items" not in st.session_state:
    st.session_state.items = []

new_item = st.text_input("New item")
if st.button("Add"):
    if new_item.strip():
        st.session_state.items.append(new_item.strip())

compact = st.toggle("Compact view")

items = st.session_state.items
st.write(f"{len(items)} items")
if compact:
    st.write(", ".join(items))
else:
    for item in items:
        st.write(f"- {item}")
