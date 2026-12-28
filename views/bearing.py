import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from calculations import bearing
from calculations.sine import G
from charts import colors, line, log_axes, show

BLUE, ORANGE = colors()

st.title("Bearings")
st.write("Find the vibration frequencies of a damaged bearing, and estimate bearing life.")
rpm = st.columns(4)[0].number_input("Shaft speed (rpm)", min_value=0.1, value=3000.0, format="%g")
defects, life = st.tabs(["Defect frequencies", "Bearing life"])

with defects:
    st.write("Damage on each bearing part makes vibration at its own frequency.")
    c1, c2, c3, c4 = st.columns(4)
    count = c1.number_input("Number of balls or rollers", min_value=3, value=9)
    ball = c2.number_input("Ball or roller diameter (mm)", min_value=0.1, value=7.94, format="%g")
    pitch = c3.number_input(
        "Pitch diameter (mm)",
        min_value=0.1,
        value=39.04,
        format="%g",
        help="Diameter of the circle through the ball centres. If unknown, use the average of "
        "the bore and outside diameter as an estimate.",
    )
    angle = c4.number_input(
        "Contact angle (°)", min_value=0.0, max_value=60.0, value=0.0, format="%g"
    )
    st.caption(
        "The starting values are for a typical 6205 ball bearing. Get the exact values from the "
        "supplier, because they differ between makes."
    )
    if ball >= pitch:
        st.error("The pitch diameter must be larger than the ball or roller diameter.")
    else:
        shaft = rpm / 60
        found = bearing.defect_frequencies(shaft, count, ball, pitch, angle)
        everything = {"Shaft (1×)": shaft, **found}
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Source": name,
                        "Frequency (Hz)": f"{f:.2f}",
                        "2× (Hz)": f"{2 * f:.2f}",
                        "3× (Hz)": f"{3 * f:.2f}",
                        "Per shaft turn": f"{f / shaft:.3f}",
                    }
                    for name, f in everything.items()
                ]
            ),
            hide_index=True,
            width="stretch",
        )
        st.caption(
            "Valid for a rotating inner ring and fixed outer ring. Real values are usually 1 to "
            "2% different because the balls slip. A damaged ball often shows at 2× BSF, because "
            "it hits both rings on each turn."
        )
        st.write("**Compare with a measured peak**")
        c1, _ = st.columns([1, 3])
        peak = c1.number_input(
            "Measured peak (Hz)", min_value=0.0, value=0.0, format="%g", help="0 means none."
        )
        if peak:
            close = bearing.matches(peak, everything)
            for name, n, f, error in close:
                st.write(f"- **{name}**, {n}× = {f:.2f} Hz ({error:+.1%})")
            if close:
                st.caption(
                    "A match within 3% is a clue, not proof. Look for several harmonics, and for "
                    "sidebands spaced at shaft speed around the inner ring frequency."
                )
            else:
                st.info("No match within 3% for the first five harmonics.")

with life:
    st.write("Enter the ratings and factors from the bearing catalogue. The starting values are examples.")
    c1, c2, c3 = st.columns(3)
    kind = c1.selectbox("Bearing type", list(bearing.EXPONENT))
    rating = c2.number_input(
        "Dynamic load rating, C (kN)", min_value=0.01, value=14.0, format="%g"
    )
    reliability = c3.selectbox(
        "Reliability (%)",
        list(bearing.RELIABILITY),
        help="90% means that 90 of 100 identical bearings are expected to reach this life.",
    )
    c1, c2, c3 = st.columns(3)
    radial = c1.number_input("Radial load (N)", min_value=0.1, value=1000.0, format="%g")
    axial = c2.number_input("Axial load (N)", min_value=0.0, value=0.0, format="%g")
    target = c3.number_input("Required life (h)", min_value=1.0, value=10000.0, format="%g")
    c1, c2, c3 = st.columns(3)
    e = c1.number_input("Factor e", min_value=0.0, value=0.30, format="%g")
    x = c2.number_input("Factor X", min_value=0.0, value=0.56, format="%g")
    y = c3.number_input("Factor Y", min_value=0.0, value=1.45, format="%g")
    st.caption("e, X and Y only matter when the axial load is more than e times the radial load.")
    st.write("**Extra radial load from vibration**")
    c1, c2, _ = st.columns(3)
    mass = c1.number_input("Mass carried by this bearing (kg)", min_value=0.0, value=5.0, format="%g")
    level = c2.number_input(
        "Vibration at the bearing (G peak)",
        min_value=0.0,
        value=5.0,
        format="%g",
        help="Use the response level, including any amplification at resonance.",
    )
    extra = mass * level * G
    before = bearing.equivalent_load(radial, axial, e, x, y)
    load = bearing.equivalent_load(radial + extra, axial, e, x, y)
    hours = bearing.life_hours(rating * 1000, load, rpm, kind, reliability)
    still = bearing.life_hours(rating * 1000, before, rpm, kind, reliability)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Life with vibration", f"{hours:,.0f} h")
    m2.metric("Life without vibration", f"{still:,.0f} h")
    m3.metric("Extra load", f"{extra:.4g} N")
    m4.metric("Equivalent load, P", f"{load:,.0f} N")
    if load > 500 * rating:
        st.error("The load is above half of C. This life formula is not reliable at such loads.")
    if hours >= target:
        st.success("The calculated life meets the required life.")
    else:
        st.error("The calculated life is **below** the required life.")

    loads = np.geomspace(min(before, load) / 3, max(before, load) * 3, 60)
    fig = go.Figure(
        line(loads, bearing.life_hours(rating * 1000, loads, rpm, kind, reliability), "Life")
    )
    fig.add_scatter(
        x=[load],
        y=[hours],
        name="Your bearing",
        mode="markers+text",
        text=["Your bearing"],
        textposition="top right",
        marker={"size": 11, "color": ORANGE},
        hovertemplate="%{y:,.0f} h",
    )
    log_axes(fig)
    decades = [10.0**n for n in range(-6, 16)]
    fig.update_yaxes(title_text="Life (h)", tickvals=decades, ticktext=[f"{v:,.6g}" for v in decades])
    fig.update_xaxes(title_text="Equivalent load (N)", hoverformat=".4g")
    fig.update_layout(showlegend=False)
    show(fig, 380, "bearing_life")
    st.caption(
        "The vibration load is added at its full peak all the time, which is conservative. The "
        "result ignores lubrication, dirt, temperature and misalignment, which cause many real "
        "failures."
    )
    st.warning(
        "**Vibration while the shaft is not turning** can mark the rings (false brinelling), for "
        "example in transport or in a shaker test. This calculation does not cover it."
    )

with st.expander("Formulas"):
    st.latex(r"g = \frac{d}{D}\cos\alpha, \qquad f_r = \text{rpm}/60")
    st.latex(r"BPFO = \tfrac{n}{2} f_r (1-g), \qquad BPFI = \tfrac{n}{2} f_r (1+g)")
    st.latex(r"BSF = \tfrac{D}{2d} f_r (1-g^2), \qquad FTF = \tfrac{1}{2} f_r (1-g)")
    st.latex(r"L_h = a_1\,\frac{10^6}{60\,\text{rpm}}\left(\frac{C}{P}\right)^p")
    st.latex(r"P = F_r \;\text{ or }\; X F_r + Y F_a \;\text{ if }\; F_a > e F_r")
    st.write("p is 3 for ball bearings and 10/3 for roller bearings.")
st.caption("Life method: ISO 281 basic rating life. Defect frequencies: standard bearing geometry; see also T. Irvine, Rev D, Section 16.")
