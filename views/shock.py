import numpy as np
import plotly.graph_objects as go
import streamlit as st

from calculations import profile, shock
from charts import colors, line, log_axes, show

G = profile.G
BLUE, ORANGE = colors()
LEGEND = {"orientation": "h", "yanchor": "bottom", "y": 1, "x": 0}

st.title("Mechanical shock")
st.write("A shock is a short, strong pulse, such as a door slam, a kerb strike or a drop.")
pulse_tab, drop_tab = st.tabs(["Shock pulse", "Drop"])

with pulse_tab:
    table = profile.local_table("_shocks.csv")
    if table:
        st.write("**Shock tests by mounting location**")
        st.dataframe(table[0], hide_index=True, width="stretch", height="content")
        st.caption(f"Source: {table[1]}. Check the values against your own copy.")

    c1, c2, c3, c4 = st.columns(4)
    shape = c1.selectbox("Pulse shape", list(shock.PULSES))
    unit = c2.selectbox("Unit", ["G", "m/s²"])
    level = c3.number_input(
        f"Peak level ({unit})",
        min_value=0.01,
        value=50.0 if unit == "G" else 500.0,
        format="%g",
    )
    ms = c4.number_input("Pulse duration (ms)", min_value=0.01, value=11.0, format="%g")
    c1, c2, _, _ = st.columns(4)
    fn = c1.number_input(
        "Resonance frequency (Hz)", min_value=0.1, max_value=20000.0, value=200.0, format="%g"
    )
    q = c2.number_input("Amplification factor, Q", min_value=1.0, value=10.0, format="%g")
    peak = level * G if unit == "G" else level
    seconds = ms / 1000

    st.subheader("Response of the part")
    positive, negative, travel = (x[0] for x in shock.peaks(shape, peak, seconds, fn, q))
    highest = max(positive, negative)
    velocity = shock.velocity_change(shape, peak, seconds)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Highest response", f"{highest / G:.4g} G")
    m2.metric("Opposite direction", f"{min(positive, negative) / G:.4g} G")
    m3.metric("Response ÷ input", f"{highest / peak:.3g}")
    m4.metric("Movement on its mounting", f"{travel * 1000:.3g} mm")
    m1, m2, _, _ = st.columns(4)
    m1.metric("Input level", f"{peak / G:.4g} G")
    m2.metric("Velocity change", f"{velocity:.3g} m/s")
    if highest < 0.95 * peak:
        st.write("The mounting is soft enough to **reduce** this shock. Allow room for movement.")
    elif highest > 1.05 * peak:
        st.write("The part **amplifies** this shock, so design it for the response level.")
    else:
        st.write("The part is stiff enough to follow the pulse with little amplification.")

    t, base, out, _ = shock.response(shape, peak, seconds, fn, q, ring_cycles=6)
    # Add a sudden drop to zero at the end of the pulse, and start just before it
    start = -0.1 * seconds
    x = np.concatenate([[start], t[:, 0]]) * 1000
    fig = go.Figure(
        [
            line(x, np.concatenate([[0], base]) / G, "Shock input"),
            line(x, np.concatenate([[0], out[:, 0]]) / G, "Part response", ORANGE),
        ]
    )
    fig.update_xaxes(title_text="Time (ms)", hoverformat=".4g")
    fig.update_yaxes(title_text="Acceleration (G)")
    fig.update_layout(hovermode="x unified", showlegend=True, legend=LEGEND)
    show(fig, 400, "shock_time")

    st.subheader("Shock response spectrum (SRS)")
    st.write(f"The highest response for every possible resonance frequency, with Q = {q:g}.")
    sweep = np.geomspace(0.05 / seconds, 15 / seconds, 150)
    up, down, _ = shock.peaks(shape, peak, seconds, sweep, q)
    fig = go.Figure(
        [
            line(sweep, up / G, "Direction of the pulse"),
            line(sweep, down / G, "Opposite direction", ORANGE),
        ]
    )
    log_axes(fig)
    fig.update_xaxes(title_text="Resonance frequency of the part (Hz)", hoverformat=".4g")
    fig.update_yaxes(title_text="Highest response (G)")
    fig.update_layout(hovermode="x unified", showlegend=True, legend=LEGEND)
    show(fig, 400, "srs")
    st.caption(
        "A shaker adds small pulses before and after the shock so that it ends at rest, which "
        "changes the response of low-frequency parts. Repeated shocks also cause fatigue, which "
        "the fatigue page does not include."
    )

with drop_tab:
    st.write("A first estimate for a part that falls and hits a hard floor.")
    c1, c2, _, _ = st.columns(4)
    height = c1.number_input("Drop height (m)", min_value=0.001, value=1.0, format="%g")
    drop_fn = c2.number_input(
        "Resonance on impact (Hz)",
        min_value=0.1,
        value=200.0,
        format="%g",
        help="The part's main resonance when it is resting on the surface it hits.",
    )
    velocity, acceleration, travel = shock.drop(height, drop_fn)
    m1, m2, m3, _ = st.columns(4)
    m1.metric("Impact velocity", f"{velocity:.3g} m/s")
    m2.metric("Peak acceleration", f"{acceleration / G:,.0f} G")
    m3.metric("Peak deflection", f"{travel * 1000:.3g} mm")
    st.warning(
        "This is a rough estimate. It ignores damping, bending, breaking and rotation, and real "
        "parts land on corners and edges. Use a drop test to confirm."
    )

with st.expander("Formulas"):
    st.latex(r"\ddot z + 2\zeta\omega_n\dot z + \omega_n^2 z = -\ddot y, \qquad \zeta = 1/(2Q)")
    st.latex(r"\Delta V_{half\,sine} = \frac{2AT}{\pi}, \qquad \Delta V_{sawtooth} = \frac{AT}{2}")
    st.latex(r"\text{Drop: } v = \sqrt{2gh}, \quad a = \omega_n v, \quad x = v/\omega_n")
    st.write("z is the part's movement relative to its mounting, and y is the shock input.")
st.caption(
    "Reference: T. Irvine, An Introduction to Shock and Vibration Response Spectra, Rev D, "
    "Section 23. Assumes one main resonance."
)
