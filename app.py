import streamlit as st

from auth import require_login

st.set_page_config(page_title="SEDEMAC", page_icon="🔒")

user = require_login()  # nothing below runs for people without access

with st.sidebar:
    st.write(user.get("name") or user["email"])
    st.caption(user["email"])
    st.button("Log out", on_click=st.logout)

st.title(f"Welcome, {user.get('name') or user['email']}")
st.write("Your app content goes here.")
