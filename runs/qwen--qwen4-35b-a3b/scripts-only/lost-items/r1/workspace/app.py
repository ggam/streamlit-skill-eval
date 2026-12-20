import streamlit as st

st.title("Shopping list")

if "shopping_list" not in st.session_state:
    st.session_state.shopping_list = []

new_item = st.text_input("New item")
if st.button("Add") and new_item:
    st.session_state.shopping_list.append(new_item)

compact = st.toggle("Compact view")

st.caption(f"{len(st.session_state.shopping_list)} items")
if compact:
    st.write(", ".join(st.session_state.shopping_list))
else:
    for item in st.session_state.shopping_list:
        st.write(f"- {item}")
