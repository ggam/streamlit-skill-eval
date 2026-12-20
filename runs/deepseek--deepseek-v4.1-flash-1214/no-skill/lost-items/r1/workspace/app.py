import streamlit as st

st.title("Shopping list")

if "items" not in st.session_state:
    st.session_state.items = []

new_item = st.text_input("New item")
if st.button("Add") and new_item.strip():
    st.session_state.items.append(new_item.strip())

compact = st.toggle("Compact view")

st.write(f"{len(st.session_state.items)} items")
if compact:
    st.write(", ".join(st.session_state.items))
else:
    for item in st.session_state.items:
        st.write(f"- {item}")
