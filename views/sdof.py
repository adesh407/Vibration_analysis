import math

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from calculations import sdof
from charts import colors, line, log_axes, show, stacked_lines

BLUE, ORANGE = colors()

st.title("Single degree of freedom")
st.write("One mass on a spring and a damper: the basic model for most vibration problems.")
system, isolation = st.tabs(["System", "Isolation (damper)"])

with system:
    c1, c2, c3, c4 = st.columns(4)
    mass = c1.number_input("Mass (kg)", min_value=0.001, value=20.0, format="%g")
    k_mm = c2.number_input("Stiffness (N/mm)", min_value=0.001, value=78.96, format="%g")
    how = c3.selectbox("Damping given as", ["Damping ratio", "Q", "Coefficient (N·s/m)"])
    k = k_mm * 1e3
    fn = sdof.natural_frequency(mass, k)
    c_crit = sdof.critical_damping(mass, k)
    if how == "Damping ratio":
        zeta = c4.number_input("Damping ratio ζ", min_value=0.001, value=0.05, format="%g")
    elif how == "Q":
        zeta = 1 / (2 * c4.number_input("Q", min_value=0.05, value=10.0, format="%g"))
    else:
        zeta = c4.number_input("Damping c (N·s/m)", min_value=0.001, value=125.0) / c_crit

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Natural frequency", f"{fn:.4g} Hz")
    m2.metric("Period", f"{1e3 / fn:.4g} ms")
    m3.metric("Damping ratio", f"{zeta:.4g}")
    m4.metric("Amplification factor, Q", f"{1 / (2 * zeta):.4g}")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Damped frequency", f"{fn * math.sqrt(1 - zeta**2):.4g} Hz" if zeta < 1 else "None")
    m2.metric("Damping coefficient", f"{zeta * c_crit:.4g} N·s/m")
    m3.metric("Critical damping", f"{c_crit:.4g} N·s/m")
    m4.metric("Static deflection", f"{sdof.static_deflection(mass, k) * 1e3:.4g} mm")

    if math.isclose(zeta, 1):
        st.write("**Critically damped:** returns to rest fastest without oscillating.")
    elif zeta < 1:
        st.write("**Underdamped:** oscillates with a decaying amplitude.")
    else:
        st.write("**Overdamped:** returns slowly without oscillating.")

    st.subheader("Free vibration")
    c1, c2, _, _ = st.columns(4)
    x0 = c1.number_input("Initial displacement (mm)", value=1.0, format="%g")
    v0 = c2.number_input("Initial velocity (mm/s)", value=0.0, format="%g")
    settle = sdof.settling_time(fn, zeta)
    end = max(min(settle, 30 / fn), 1 / fn)
    t = np.linspace(0, end, 3000)
    x = sdof.free_vibration(fn, zeta, x0, v0, t)
    show(stacked_lines(t * 1e3, "Time (ms)", {"Displacement (mm)": x}), 320, "free_vibration")
    st.caption(f"The motion decays to about 2% in roughly {settle:.3g} s.")

    with st.expander("System formulas"):
        st.latex(r"f_n = \frac{1}{2\pi}\sqrt{k/m}, \qquad f_d = f_n\sqrt{1-\zeta^2}")
        st.latex(r"c_{cr} = 2\sqrt{km}, \qquad \zeta = c/c_{cr}, \qquad Q = 1/(2\zeta)")

with isolation:
    st.write(
        "Soft mounts reduce vibration only when the excitation frequency is more than "
        "√2 (1.41) times the natural frequency. Below that they make it worse."
    )
    c1, c2 = st.columns(2)
    source = c1.radio(
        "What are you isolating?",
        ["Equipment from a vibrating base", "The floor from a vibrating machine"],
    )
    task = c2.radio("What do you want to do?", ["Find the mount stiffness", "Check mounts I have"])
    from_base = source.startswith("Equipment")

    c1, c2, c3, c4 = st.columns(4)
    mass = c1.number_input("Supported mass (kg)", min_value=0.001, value=20.0, format="%g")
    mounts = c2.number_input("Number of mounts", min_value=1, value=4)
    freq = c3.number_input(
        "Excitation frequency (Hz)",
        min_value=0.01,
        value=50.0,
        format="%g",
        help="For a rotating machine, use rpm / 60. Use the lowest frequency that matters.",
    )
    zeta = c4.number_input(
        "Mount damping ratio ζ", min_value=0.001, max_value=2.0, value=0.1, format="%g"
    )
    c1, c2, _, _ = st.columns(4)
    if from_base:
        level = c1.number_input("Base vibration (G peak)", min_value=0.0, value=1.0, format="%g")
    else:
        level = c1.number_input("Machine force (N peak)", min_value=0.0, value=100.0, format="%g")
    if task.startswith("Find"):
        target = c2.number_input("Isolation wanted (%)", min_value=1.0, max_value=99.0, value=80.0)
        fn = freq / sdof.ratio_for_transmissibility(1 - target / 100, zeta)
        k = sdof.stiffness_for(mass, fn)
    else:
        k = 1e3 * mounts * c2.number_input(
            "Stiffness per mount (N/mm)", min_value=0.001, value=50.0, format="%g"
        )
        fn = sdof.natural_frequency(mass, k)

    ratio = freq / fn
    trans = float(sdof.transmissibility(ratio, zeta))
    if from_base:
        travel = sdof.base_relative_displacement(level * sdof.G, freq, fn, zeta)
    else:
        travel = level / k * sdof.dynamic_magnification(ratio, zeta)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Stiffness per mount", f"{k / mounts / 1e3:.4g} N/mm")
    m2.metric("Damping per mount", f"{zeta * sdof.critical_damping(mass, k) / mounts:.4g} N·s/m")
    m3.metric("Mounted natural frequency", f"{fn:.4g} Hz")
    m4.metric("Static deflection of mounts", f"{sdof.static_deflection(mass, k) * 1e3:.4g} mm")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Transmissibility", f"{trans:.4g}")
    m2.metric("Isolation", f"{(1 - trans) * 100:.4g} %" if trans < 1 else "None")
    m3.metric("Transmitted level (peak)", f"{level * trans:.4g} {'G' if from_base else 'N'}")
    m4.metric("Mount travel (peak)", f"{travel * 1e3:.4g} mm")

    if ratio <= math.sqrt(2):
        st.error(
            f"No isolation: the frequency ratio is {ratio:.3g}, below 1.41, so these mounts "
            "do not reduce the vibration. Use softer mounts."
        )
    elif ratio < 2:
        st.warning(
            f"Weak isolation: the frequency ratio is {ratio:.3g}. Aim for at least 2 "
            "(one octave), using softer mounts."
        )
    else:
        st.success(f"Isolation works: the excitation is {ratio:.3g} times the natural frequency.")
    st.write(
        f"At resonance ({fn:.3g} Hz) the same mounts would amplify vibration up to "
        f"{sdof.peak_transmissibility(zeta):.3g} times. A machine passes through this "
        "frequency on starting and stopping if it runs above it."
    )

    st.subheader("Transmissibility")
    st.caption(
        "The dashed and dotted lines show other damping values. More damping lowers the "
        "resonance peak but weakens isolation at high frequency."
    )
    f = np.geomspace(fn / 10, max(10 * fn, 2 * freq), 800)
    fig = go.Figure()
    for other, dash in ((0.05, "dot"), (0.3, "dash")):
        if not math.isclose(other, zeta):
            y = sdof.transmissibility(f / fn, other)
            fig.add_trace(line(f, y, f"ζ = {other}", "#8a8a8a", dash))
    fig.add_trace(line(f, sdof.transmissibility(f / fn, zeta), f"Your mounts, ζ = {zeta:g}"))
    fig.add_trace(
        go.Scatter(
            x=[freq],
            y=[trans],
            name="Excitation frequency",
            mode="markers",
            marker={"size": 12, "color": ORANGE},
            hovertemplate="%{y:.4g}",
        )
    )
    fig.add_hline(y=1, line={"width": 1, "color": "#8a8a8a"})
    log_axes(fig)
    fig.update_xaxes(title_text="Frequency (Hz)", hoverformat=".4g")
    fig.update_yaxes(title_text="Transmissibility")
    fig.update_layout(
        hovermode="x unified",
        showlegend=True,
        legend={"orientation": "h", "yanchor": "bottom", "y": 1, "x": 0},
    )
    show(fig, 440, "transmissibility")

    st.info(
        "This is a first estimate for up-and-down motion, equal load on every mount, a rigid "
        "base and linear mounts. Rubber mounts are usually stiffer when vibrating than under "
        "static load, so use the supplier's dynamic stiffness and check the load rating."
    )
    with st.expander("Isolation formulas"):
        st.latex(r"T = \sqrt{\frac{1+(2\zeta r)^2}{(1-r^2)^2+(2\zeta r)^2}}, \qquad r = f/f_n")
        st.latex(r"\text{Isolation} = 1 - T, \qquad k = m(2\pi f_n)^2")
        st.latex(r"Z_{base} = \frac{A/\omega_n^2}{\sqrt{(1-r^2)^2+(2\zeta r)^2}}")
        st.latex(r"X_{machine} = \frac{F/k}{\sqrt{(1-r^2)^2+(2\zeta r)^2}}")

st.caption(
    "Reference: T. Irvine, An Introduction to Shock and Vibration Response Spectra, "
    "Rev D, Sections 5, 12 and 14."
)
