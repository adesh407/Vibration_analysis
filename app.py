"""Entry point. To add a section, create views/<name>.py and list it in PAGES."""
import streamlit as st

st.set_page_config(page_title="Vibration Analysis", page_icon="📈", layout="wide")

PAGES = {
    "": [st.Page("views/home.py", title="Home", icon="🏠", default=True)],
    "Calculations": [
        st.Page("views/sinusoidal.py", title="Sinusoidal vibration", icon="〰️"),
        st.Page("views/sdof.py", title="Single degree of freedom", icon="⚖️"),
        st.Page("views/random_vibration.py", title="Random vibration", icon="🎲"),
    ],
}

st.navigation(PAGES).run()
