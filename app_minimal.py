"""Minimal Streamlit app protected by the email OTP login.

Run with: streamlit run app_minimal.py
"""

import streamlit as st

from auth.gate import require_login
from settings import APP_NAME

st.set_page_config(
    page_title=APP_NAME,
    page_icon="🧮",
    layout="centered",
)

# Must run before any other content. Shows the login form and stops the script if not logged in.
user_email = require_login()

st.title(f"🧮 {APP_NAME}")
st.write(f"Logged in as **{user_email}**.")
st.info("This is a placeholder page. Add your app content below.")

if st.button("Test button"):
    st.success("Button works, and you are still logged in.")