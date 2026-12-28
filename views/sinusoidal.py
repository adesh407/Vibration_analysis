import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from calculations import sine

DARK = st.context.theme.type == "dark"
BLUE, ORANGE = ("#338ced", "#e76624") if DARK else ("#257de0", "#f47230")
MAX_POINTS = 20_000

st.title("Sinusoidal vibration")
converter, beats, sweep = st.tabs(
    ["Amplitude converter", "Beat frequency", "Sine sweep test (IEC 60068-2-6)"]
)


def line_chart(df, y_title, x="Time (ms)", scale="linear"):
    """One line with a hover readout at the nearest x value."""
    hover = alt.selection_point(
        nearest=True, on="pointerover", fields=[x], empty=False
    )
    base = alt.Chart(df).encode(
        x=alt.X(f"{x}:Q", scale=alt.Scale(type=scale, nice=scale == "linear")),
        y=alt.Y("value:Q", title=y_title, scale=alt.Scale(type=scale)),
    )
    points = base.mark_point(size=80, filled=True, color=BLUE).encode(
        opacity=alt.condition(hover, alt.value(1), alt.value(0)),
        tooltip=[
            alt.Tooltip(f"{x}:Q", format=".4g"),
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

with sweep:
    st.write(
        "Plan a logarithmic sine sweep: constant displacement at low frequency, then "
        "constant acceleration above the crossover."
    )
    st.info(
        "The starting values are only an example. Take the real ones from your test "
        "specification or a licensed copy of IEC 60068-2-6."
    )
    c1, c2, c3, c4 = st.columns(4)
    f_start = c1.number_input("Start frequency (Hz)", min_value=0.1, value=10.0, format="%g")
    f_end = c2.number_input("End frequency (Hz)", min_value=0.1, value=500.0, format="%g")
    x_mm = c3.number_input(
        "Displacement, zero-to-peak (mm)", min_value=0.001, value=0.35, step=0.05, format="%g"
    )
    a_g = c4.number_input(
        "Acceleration, zero-to-peak (G)", min_value=0.001, value=5.0, format="%g"
    )
    c1, c2, c3, _ = st.columns(4)
    rate = c1.number_input("Sweep rate (octaves/min)", min_value=0.01, value=1.0, format="%g")
    sweeps = c2.number_input("Sweep cycles per axis", min_value=1, value=10)
    axes = c3.number_input("Number of axes", min_value=1, max_value=3, value=3)
    st.caption("One sweep cycle runs from the start to the end frequency and back again.")

    if f_end <= f_start:
        st.error("The end frequency must be higher than the start frequency.")
    else:
        x_peak, a_peak = x_mm / 1e3, a_g * sine.G
        fc = sine.crossover_frequency(x_peak, a_peak)
        octaves, minutes, cycles = sine.log_sweep(f_start, f_end, rate)
        per_axis = 2 * sweeps * minutes

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Crossover frequency", f"{fc:.4g} Hz")
        m2.metric("Time per sweep cycle", f"{2 * minutes:.4g} min")
        m3.metric("Time per axis", f"{per_axis / 60:.3g} h")
        m4.metric("Total sweep time", f"{per_axis * axes / 60:.3g} h")
        st.write(
            f"The range covers {octaves:.3g} octaves. Each axis sees about "
            f"{2 * sweeps * cycles:,.0f} vibration cycles in total. "
            "Setup and resonance searches are not included in the times."
        )
        if fc <= f_start:
            st.write("The crossover is below the range, so acceleration controls the whole sweep.")
        elif fc >= f_end:
            st.write("The crossover is above the range, so displacement controls the whole sweep.")

        st.subheader("Test level")
        f = np.geomspace(f_start, f_end, 300)
        if f_start < fc < f_end:
            f = np.sort(np.append(f, fc))
        x_level, a_level = sine.sweep_profile(x_peak, a_peak, f)
        for title, level in (
            ("Acceleration (G)", a_level / sine.G),
            ("Displacement (mm)", x_level * 1e3),
        ):
            df = pd.DataFrame({"Frequency (Hz)": f, "value": level})
            st.altair_chart(
                line_chart(df, title, x="Frequency (Hz)", scale="log"), width="stretch"
            )

        st.subheader("Grms and fatigue cycles at resonance")
        st.write("A part is damaged mostly while the sweep passes through its resonance.")
        c1, c2, _, _ = st.columns(4)
        fn = c1.number_input(
            "Resonance frequency (Hz)", min_value=0.1, value=200.0, format="%g"
        )
        q = c2.number_input("Amplification factor, Q", min_value=1.0, value=10.0, format="%g")

        rows = {"Start": f_start, "End": f_end}
        if f_start < fc < f_end:
            rows["Crossover"] = fc
        if not f_start <= fn <= f_end:
            st.warning("The resonance is outside the sweep range, so the test does not excite it.")
        else:
            rows["Resonance"] = fn
            g_in = float(sine.sweep_profile(x_peak, a_peak, fn)[1]) / sine.G
            low, high = sine.half_power_band(fn, q)
            low, high = max(low, f_start), min(high, f_end)
            _, band_minutes, band_cycles = sine.log_sweep(low, high, rate)
            to_rms = 1 / sine.TO_PEAK["RMS"]

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Input at resonance", f"{g_in * to_rms:.4g} Grms")
            m2.metric("Response at resonance", f"{q * g_in * to_rms:.4g} Grms")
            m3.metric("Damaging cycles per axis", f"{2 * sweeps * band_cycles:,.0f}")
            m4.metric("Time near resonance", f"{2 * sweeps * band_minutes:.3g} min")
            st.write(
                f"The response peaks at {q * g_in:.4g} G. Damaging cycles are those between "
                f"{low:.4g} and {high:.4g} Hz, where the response is at least about 71% of "
                "its peak."
            )

        st.write("**Input level at key frequencies**")
        level_rows = []
        for name, frequency in sorted(rows.items(), key=lambda item: item[1]):
            x_at, a_at = sine.sweep_profile(x_peak, a_peak, frequency)
            level_rows.append(
                {
                    "Point": name,
                    "Frequency (Hz)": f"{frequency:.4g}",
                    "G peak": f"{a_at / sine.G:.4g}",
                    "Grms": f"{a_at / sine.G / sine.TO_PEAK['RMS']:.4g}",
                    "Displacement, zero-to-peak (mm)": f"{x_at * 1e3:.4g}",
                }
            )
        st.dataframe(pd.DataFrame(level_rows), hide_index=True, width="stretch")
        st.caption(
            "These are estimates for a single resonance that builds up fully during the sweep. "
            "Sine Grms is not interchangeable with random vibration Grms, and predicting "
            "failure also needs the stress and the material's S-N curve."
        )

    with st.expander("Sweep formulas"):
        st.latex(r"f_{cross} = \frac{1}{2\pi}\sqrt{A/X}")
        st.latex(r"\text{octaves} = \log_2(f_2/f_1), \qquad T_{cycle} = 2\,\text{octaves}/R")
        st.latex(r"N_{cycle} = \frac{2 \times 60\,(f_2 - f_1)}{R\ln 2}")
        st.latex(r"G_{rms} = G_{peak}/\sqrt{2}, \qquad G_{response} = Q\,G_{input}")
        st.latex(r"\Delta f = f_n/Q, \qquad N_{damaging} = N_{passes}\,\frac{60\,\Delta f}{R\ln 2}")
        st.write(
            "X and A are zero-to-peak, R is the sweep rate in octaves per minute, and one "
            "sweep cycle is two passes."
        )

st.caption(
    "Reference: T. Irvine, An Introduction to Shock and Vibration Response Spectra, "
    "Rev D, Sections 13 and 17."
)
