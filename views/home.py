import streamlit as st

st.title("Vibration Analysis")
st.write("Choose a calculation.")
st.page_link("views/sinusoidal.py", label="Sinusoidal vibration", icon="〰️")
st.caption("Convert between displacement, velocity and acceleration, find beat frequencies and plan sine sweep tests.")
st.page_link("views/sdof.py", label="Single degree of freedom", icon="⚖️")
st.caption("Find natural frequency and damping, and choose isolation mounts.")
