import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from calculations import sine

DARK = st.context.theme.type == "dark"
BLUE, ORANGE = ("#338ced", "#e76624") if DARK else ("#257de0", "#f47230")
MAX_POINTS = 20_000

st.title("Sinusoidal vibration")
converter, beats = st.tabs(["Amplitude converter", "Beat frequency"])


def line_chart(df, y_title):
    """One line with a hover readout at the nearest time."""
    hover = alt.selection_point(
        nearest=True, on="pointerover", fields=["Time (ms)"], empty=False
    )
    base = alt.Chart(df).encode(
        x=alt.X("Time (ms):Q"), y=alt.Y("value:Q", title=y_title)
    )
    points = base.mark_point(size=80, filled=True, color=BLUE).encode(
        opacity=alt.condition(hover, alt.value(1), alt.value(0)),
        tooltip=[
            alt.Tooltip("Time (ms):Q", format=".4g"),
            alt.Tooltip("value:Q", title=y_title, format=".4g"),
        ],
    ).add_params(hover)
    return (base.mark_line(strokeWidth=2, color=BLUE) + points).properties(height=190)


with converter:
    st.write("Enter one amplitude and the frequency to get all the others.")
    c1, c2, c3, c4, c5 = st.columns(5)
    quantity = c1.selectbox("Known quantity", list(sine.UNITS))
    value = c2.number_input("Amplitude", min_value=0.0, value=5.0, format="%g")
    unit = c3.selectbox("Unit", list(sine.UNITS[quantity]), key=f"unit_{quantity}")
    kind = c4.selectbox("Amplitude type", list(sine.TO_PEAK))
    freq = c5.number_input("Frequency (Hz)", min_value=0.001, value=11.0, format="%g")

    si_peak = value * sine.UNITS[quantity][unit] * sine.TO_PEAK[kind]
    peaks = sine.peak_amplitudes(quantity, si_peak, freq)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Peak displacement", f"{peaks['Displacement'] * 1e3:.4g} mm")
    m2.metric("Peak velocity", f"{peaks['Velocity'] * 1e3:.4g} mm/s")
    m3.metric("Peak acceleration", f"{peaks['Acceleration'] / sine.G:.4g} G")
    m4.metric("Angular frequency", f"{sine.angular_frequency(freq):.4g} rad/s")

    st.subheader("All amplitudes")
    st.dataframe(
        pd.DataFrame(
            [
                {"Quantity": q, "Unit": u}
                | {k: f"{peaks[q] / u_si / k_peak:.4g}" for k, k_peak in sine.TO_PEAK.items()}
                for q in ("Displacement", "Velocity", "Acceleration")
                for u, u_si in sine.UNITS[q].items()
            ]
        ),
        hide_index=True,
        width="stretch",
    )

    st.subheader("Time history")
    cycles = st.slider("Cycles to show", 1, 10, 2)
    t = np.linspace(0, cycles / freq, 100 * cycles + 1)
    waves = sine.waveforms(peaks["Displacement"], freq, t)
    for q, u in (("Displacement", "mm"), ("Velocity", "mm/s"), ("Acceleration", "G")):
        df = pd.DataFrame({"Time (ms)": t * 1e3, "value": waves[q] / sine.UNITS[q][u]})
        st.altair_chart(line_chart(df, f"{q} ({u})"), width="stretch")

    st.subheader("Histogram")
    st.write("A sine spends most of its time near its peaks, which matters for fatigue.")
    edges, share = sine.sine_histogram()
    hist = pd.DataFrame({"from": edges[:-1], "to": edges[1:], "share": share})
    st.altair_chart(
        alt.Chart(hist)
        .mark_bar(color=BLUE, binSpacing=2)
        .encode(
            x=alt.X("from:Q", bin="binned", title="Amplitude as a fraction of peak"),
            x2="to:Q",
            y=alt.Y("share:Q", title="Share of time", axis=alt.Axis(format="%")),
            tooltip=[
                alt.Tooltip("from:Q", title="From", format=".1f"),
                alt.Tooltip("to:Q", title="To", format=".1f"),
                alt.Tooltip("share:Q", title="Share of time", format=".1%"),
            ],
        )
        .properties(height=240),
        width="stretch",
    )

    with st.expander("Formulas"):
        st.latex(r"x(t) = X\sin(\omega t), \qquad \omega = 2\pi f")
        st.latex(r"v(t) = \omega X\cos(\omega t), \qquad a(t) = -\omega^2 X\sin(\omega t)")
        st.latex(r"V = \omega X, \qquad A = \omega^2 X, \qquad X = A/\omega^2")
        st.latex(r"A_{peak} = \sqrt{2}\,A_{RMS}, \qquad A_{pk\text{-}pk} = 2A_{peak}")

with beats:
    st.write("Two sines with close frequencies add up to a signal whose envelope pulses.")
    c1, c2, c3, c4 = st.columns(4)
    f1 = c1.number_input("Frequency 1 (Hz)", min_value=0.001, value=583.0, format="%g")
    f2 = c2.number_input("Frequency 2 (Hz)", min_value=0.001, value=691.0, format="%g")
    a1 = c3.number_input("Amplitude 1", min_value=0.0, value=1.0, format="%g")
    a2 = c4.number_input("Amplitude 2", min_value=0.0, value=1.0, format="%g")

    fb = sine.beat_frequency(f1, f2)
    if fb == 0:
        st.info("The frequencies are equal, so there is no beat.")
    else:
        m1, m2 = st.columns(2)
        m1.metric("Beat frequency", f"{fb:.4g} Hz")
        m2.metric("Beat period", f"{1e3 / fb:.4g} ms")

        duration = 3 / fb
        needed = int(duration * max(f1, f2) * 30) + 1
        t = np.linspace(0, duration, min(max(needed, 600), MAX_POINTS))
        signal, envelope = sine.beat_signal(a1, f1, a2, f2, t)
        series = {"Envelope": envelope}
        if needed <= MAX_POINTS:
            series = {"Combined signal": signal, "Envelope": envelope}
        else:
            st.info("The beat is too slow to draw every cycle, so only the envelope is shown.")
        df = pd.concat(
            pd.DataFrame({"Time (ms)": t * 1e3, "Amplitude": y, "Series": name})
            for name, y in series.items()
        )
        st.altair_chart(
            alt.Chart(df)
            .mark_line(strokeWidth=2)
            .encode(
                x="Time (ms):Q",
                y="Amplitude:Q",
                color=alt.Color(
                    "Series:N",
                    title=None,
                    scale=alt.Scale(
                        domain=["Combined signal", "Envelope"], range=[BLUE, ORANGE]
                    ),
                    legend=alt.Legend(orient="top"),
                ),
                tooltip=[
                    "Series:N",
                    alt.Tooltip("Time (ms):Q", format=".4g"),
                    alt.Tooltip("Amplitude:Q", format=".4g"),
                ],
            )
            .properties(height=340),
            width="stretch",
        )
    st.caption(
        "The beat is a pulsing of the envelope. A Fourier transform shows peaks at the two "
        "original frequencies, not at the beat frequency."
    )
    with st.expander("Formula"):
        st.latex(r"f_{beat} = |f_1 - f_2|")

st.caption(
    "Reference: T. Irvine, An Introduction to Shock and Vibration Response Spectra, "
    "Rev D, Section 13."
)
