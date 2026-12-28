import streamlit as st

st.title("Vibration Analysis")
st.write("Choose a calculation.")
st.page_link("views/sinusoidal.py", label="Sinusoidal vibration", icon="〰️")
st.caption("Convert between displacement, velocity and acceleration, find beat frequencies and plan sine sweep tests.")
st.page_link("views/sdof.py", label="Single degree of freedom", icon="⚖️")
st.caption("Find natural frequency and damping, and choose isolation mounts.")
st.page_link("views/random_vibration.py", label="Random vibration", icon="🎲")
st.caption("Find the overall Grms of a PSD, and a part's response, peaks and fatigue cycles.")
st.page_link("views/fatigue.py", label="Fatigue life", icon="⏳")
st.caption("Estimate how much of a part's life its sine and random tests use.")
st.page_link("views/shock.py", label="Mechanical shock", icon="💥")
st.caption("Find a part's response to a shock pulse or a drop.")
