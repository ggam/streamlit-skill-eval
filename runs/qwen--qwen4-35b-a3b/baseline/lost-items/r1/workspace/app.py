import streamlit as st

st.title("Shopping list")

# Persist the list across reruns (Streamlit reruns the script on every
# interaction, so a plain `items = []` would reset each time).
items = st.session_state.setdefault("items", [])

new_item = st.text_input("New item")
if st.button("Add") and new_item:
    items.append(new_item)

compact = st.toggle("Compact view")

st.write(f"{len(items)} items")
if compact:
    st.write(", ".join(items))
else:
    for item in items:
        st.write(f"- {item}")
