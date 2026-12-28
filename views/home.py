import streamlit as st

st.title("Vibration Analysis")
st.write("Choose a calculation.")
st.page_link("views/sinusoidal.py", label="Sinusoidal vibration", icon="〰️")
st.caption("Convert between displacement, velocity and acceleration, and find beat frequencies.")
