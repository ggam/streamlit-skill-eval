import streamlit as st

st.title("Shopping list")

# Streamlit reruns the whole script on every interaction, so keep the list
# in session_state (which persists across reruns) instead of a local variable.
# Note: use bracket access, since `st.session_state.items` would collide with
# the built-in dict-like items() method of the session state object.
if "items" not in st.session_state:
    st.session_state["items"] = []


def add_item():
    value = st.session_state["new_item"].strip()
    if value:
        st.session_state["items"].append(value)
        st.session_state["new_item"] = ""  # clear the input after adding


new_item = st.text_input("New item", key="new_item")
st.button("Add", on_click=add_item)

compact = st.toggle("Compact view")

items = st.session_state["items"]
st.write(f"{len(items)} items")
if compact:
    st.write(", ".join(items))
else:
    for item in items:
        st.write(f"- {item}")