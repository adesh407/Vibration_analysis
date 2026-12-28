import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from calculations import sine

DARK = st.context.theme.type == "dark"
BLUE, ORANGE = ("#338ced", "#e76624") if DARK else ("#257de0", "#f47230")
MAX_POINTS = 20_000
# Full numbers on log axes; Plotly's default shortens 20 and 0.2 to "2".
LOG_TICKS = [float(f"{m}e{n}") for n in range(-9, 7) for m in (1, 2, 3, 5)]

st.title("Sinusoidal vibration")
converter, beats, sweep = st.tabs(
    ["Amplitude converter", "Beat frequency", "Sine sweep test (IEC 60068-2-6)"]
)


def show(fig, height, key):
    fig.update_layout(height=height, margin={"l": 10, "r": 10, "t": 30, "b": 10})
    st.plotly_chart(fig, width="stretch", key=key, config={"displaylogo": False})


def line(x, y, name, color=BLUE):
    return go.Scatter(
        x=x,
        y=y,
        name=name,
        mode="lines",
        line={"width": 2, "color": color, "simplify": False},
        hovertemplate="%{y:.4g}",
    )


def stacked_lines(x, x_title, panels, scale="linear"):
    """One panel per quantity, because units differ. Zooming in time or frequency is linked."""
    fig = make_subplots(rows=len(panels), shared_xaxes=True, vertical_spacing=0.06)
    for row, (title, y) in enumerate(panels.items(), start=1):
        fig.add_trace(line(x, y, title), row=row, col=1)
        fig.update_yaxes(title_text=title, row=row, col=1)
    fig.update_xaxes(type=scale, hoverformat=".4g")
    fig.update_yaxes(type=scale)
    if scale == "log":
        ticks = {"tickvals": LOG_TICKS, "ticktext": [f"{v:g}" for v in LOG_TICKS]}
        fig.update_xaxes(**ticks)
        fig.update_yaxes(**ticks)
    fig.update_xaxes(title_text=x_title, row=len(panels), col=1)
    fig.update_layout(showlegend=False, hovermode="x unified")
    return fig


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
    units = {"Displacement": "mm", "Velocity": "mm/s", "Acceleration": "G"}
    panels = {f"{q} ({u})": waves[q] / sine.UNITS[q][u] for q, u in units.items()}
    st.caption("Drag across a graph to zoom in. Double-click to reset.")
    show(stacked_lines(t * 1e3, "Time (ms)", panels), 560, "time_history")

    st.subheader("Histogram")
    st.write("A sine spends most of its time near its peaks, which matters for fatigue.")
    edges, share = sine.sine_histogram()
    fig = go.Figure(
        go.Bar(
            x=(edges[:-1] + edges[1:]) / 2,
            y=share,
            width=np.diff(edges) * 0.95,
            marker_color=BLUE,
            customdata=np.column_stack([edges[:-1], edges[1:]]),
            hovertemplate=(
                "%{customdata[0]:.1f} to %{customdata[1]:.1f} of peak<br>"
                "%{y:.1%} of the time<extra></extra>"
            ),
        )
    )
    fig.update_xaxes(title_text="Amplitude as a fraction of peak")
    fig.update_yaxes(title_text="Share of time", tickformat=".0%")
    show(fig, 300, "histogram")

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
        fig = go.Figure()
        if needed <= MAX_POINTS:
            fig.add_trace(line(t * 1e3, signal, "Combined signal"))
        else:
            st.info("The beat is too slow to draw every cycle, so only the envelope is shown.")
        fig.add_trace(line(t * 1e3, envelope, "Envelope", ORANGE))
        fig.update_xaxes(title_text="Time (ms)", hoverformat=".4g")
        fig.update_yaxes(title_text="Amplitude")
        fig.update_layout(
            hovermode="x unified",
            showlegend=True,
            legend={"orientation": "h", "yanchor": "bottom", "y": 1, "x": 0},
        )
        show(fig, 400, "beat")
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
        panels = {"Acceleration (G)": a_level / sine.G, "Displacement (mm)": x_level * 1e3}
        show(stacked_lines(f, "Frequency (Hz)", panels, scale="log"), 480, "test_level")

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
