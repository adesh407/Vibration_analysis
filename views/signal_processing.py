import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from calculations import signal_processing as sp
from charts import colors, line, show

BLUE, ORANGE = colors()
LEGEND = {"orientation": "h", "yanchor": "bottom", "y": 1, "x": 0}


def rms(x):
    return float(np.sqrt(np.mean(x**2)))


def chart(traces, x_title, y_title, key, height=340, **y_axis):
    fig = go.Figure(traces)
    fig.update_xaxes(title_text=x_title, hoverformat=".5g")
    fig.update_yaxes(title_text=y_title, **y_axis)
    fig.update_layout(hovermode="x unified", showlegend=len(traces) > 1, legend=LEGEND)
    show(fig, height, key)


st.title("Signal processing")
st.write(
    "How to turn a raw accelerometer recording into a frequency graph you can trust: clean the "
    "data, apply a window, then run the FFT. All signals on this page are **simulated**."
)
cleaning, fft, windowing = st.tabs(["Data cleaning", "FFT", "Windowing"])

with cleaning:
    st.write(
        "This recording has real vibration at 50 Hz (2 G) and 120 Hz (0.5 G), plus an offset, "
        "drift, spikes and noise. Turn the steps on and off to see what each one does."
    )
    rate, t, clean, raw = sp.example_signal()
    x, spikes = raw, 0
    c1, c2, c3 = st.columns(3)
    if c1.checkbox("1. Remove spikes", value=True):
        x, spikes = sp.remove_spikes(x)
    if c2.checkbox("2. Remove offset and drift", value=True):
        x = sp.remove_trend(t, x)
    if c3.checkbox("3. Filter", value=True):
        c1, c2, _ = st.columns(3)
        low = c1.number_input(
            "Remove below (Hz)", min_value=0.0, max_value=900.0, value=5.0, format="%g"
        )
        high = c2.number_input(
            "Remove above (Hz)", min_value=0.0, max_value=990.0, value=300.0, format="%g"
        )
        if high and low >= high:
            st.error("The upper limit must be above the lower limit. Filter not applied.")
        else:
            x = sp.band_filter(x, rate, low, high)
        st.caption("0 turns a limit off. Keep both limits well away from the frequencies you need.")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Raw level", f"{rms(raw):.3g} Grms")
    m2.metric("Cleaned level", f"{rms(x):.3g} Grms")
    m3.metric("True vibration", f"{rms(clean):.3g} Grms")
    m4.metric("Spikes removed", spikes)
    chart(
        [line(t, raw, "Raw"), line(t, x, "Cleaned", ORANGE)],
        "Time (s)", "Acceleration (G)", "clean_time",
    )
    shown = 200 * 2 + 1  # up to 200 Hz, 0.5 Hz apart
    f, before = sp.spectrum(raw, rate)
    after = sp.spectrum(x, rate)[1]
    chart(
        [line(f[:shown], before[:shown], "Raw"), line(f[:shown], after[:shown], "Cleaned", ORANGE)],
        "Frequency (Hz)", "Amplitude (G peak)", "clean_fft",
    )
    st.write("**What to look for in real data**")
    st.dataframe(
        pd.DataFrame(
            [
                ("Offset", "Signal is not centred on zero", "Subtract the mean"),
                ("Drift", "Baseline slowly moves", "Subtract a straight line, or high-pass filter"),
                ("Spikes", "Single points far from their neighbours", "Replace them; check cables"),
                ("Clipping", "Flat tops at one level", "Cannot be repaired: measure again"),
                ("Mains noise", "Sharp peak at 50 or 60 Hz", "Fix grounding; confirm with machine off"),
                ("Dropouts", "Flat or missing sections", "Do not use that section"),
                ("Aliasing", "Peaks at unexpected frequencies", "Cannot be repaired: see the FFT tab"),
            ],
            columns=["Problem", "How it looks", "What to do"],
        ),
        hide_index=True,
        width="stretch",
        height="content",
    )
    st.warning(
        "**Always keep the raw file and write down what you changed.** In shock data, sharp peaks "
        "are real, so do not use automatic spike removal there."
    )

with fft:
    st.write(
        "The FFT shows which frequencies are in a signal. Two choices control it: the **sample "
        "rate** sets the highest frequency, and the **recording time** sets the detail."
    )
    c1, c2, c3 = st.columns(3)
    tone = c1.number_input(
        "Real vibration frequency (Hz)", min_value=1.0, max_value=5000.0, value=50.0, format="%g"
    )
    fs = c2.number_input(
        "Sample rate (samples/s)", min_value=10.0, max_value=20000.0, value=1000.0, format="%g"
    )
    seconds = c3.number_input(
        "Recording time (s)", min_value=0.1, max_value=10.0, value=1.0, format="%g"
    )
    count = max(8, round(fs * seconds))
    seen = sp.alias(tone, fs)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Highest frequency shown", f"{fs / 2:g} Hz", help="The Nyquist frequency.")
    m2.metric("Distance between lines", f"{fs / count:.3g} Hz", help="1 ÷ recording time.")
    m3.metric("Peak appears at", f"{seen:.4g} Hz")
    m4.metric("Number of samples", f"{count:,}")
    if tone > fs / 2:
        st.error(
            f"**Aliasing:** the vibration is really at {tone:g} Hz, but it appears at {seen:.4g} Hz. "
            "Nothing in the recorded data shows that this is wrong."
        )
    elif tone > fs / 2.5:
        st.warning("The sample rate is only just high enough. Use at least 2.5 times the frequency.")
    else:
        st.success("The sample rate is high enough for this frequency.")
    f, amplitude = sp.spectrum(np.sin(2 * np.pi * tone * np.arange(count) / fs), fs)
    chart([line(f, amplitude, "FFT")], "Frequency (Hz)", "Amplitude (G peak)", "fft", rangemode="tozero")
    st.caption(
        "The real signal is 1 G peak. Try 180 Hz with 200 samples/s to see aliasing, or 50.5 Hz to "
        "see the peak spread out and read low, which the Windowing tab explains."
    )
    st.write("**Before you measure**")
    st.markdown(
        "- **Sample rate:** at least 2.5 times the highest frequency you need for an FFT, and 10 "
        "times for peak values or shock.\n"
        "- **Anti-aliasing filter:** use one in the measuring system, before sampling. Software "
        "cannot remove aliasing afterwards.\n"
        "- **Recording time:** to separate two frequencies, record for longer than 1 ÷ their "
        "difference. With a Hanning window, record at least twice as long.\n"
        "- **Peak or RMS:** check which one your analyser shows. For a sine, peak = 1.414 × RMS.\n"
        "- **Random vibration:** use a PSD, not a plain FFT, because FFT height changes with "
        "recording time."
    )

with windowing:
    st.write(
        "The FFT assumes the recording repeats forever. If it does not hold a whole number of "
        "cycles, the ends do not join up, and the peak **leaks** into other frequencies. A window "
        "fades the ends to zero to reduce this."
    )
    c1, c2, _ = st.columns(3)
    main = c1.number_input(
        "Main frequency (Hz)", min_value=20.0, max_value=60.0, value=50.5, format="%g"
    )
    name = c2.selectbox("Window", list(sp.WINDOWS), index=1)
    st.caption(
        "The signal is 1 G at the main frequency plus a weak 0.01 G at 80 Hz, recorded for 1 s. "
        "Try 50 Hz: it has whole cycles, so there is no leakage."
    )
    time = np.arange(1000) / 1000
    x = np.sin(2 * np.pi * main * time) + 0.01 * np.sin(2 * np.pi * 80 * time)
    plain = "None (rectangular)"
    f, without = sp.spectrum(x, 1000)
    chosen = sp.spectrum(x, 1000, name)[1]
    m1, m2, _, _ = st.columns(4)
    m1.metric("Peak without window", f"{without.max():.3g} G")
    m2.metric("Peak with this window", f"{chosen.max():.3g} G")
    traces = [line(f[:121], np.maximum(without[:121], 1e-6), "No window")]
    if name != plain:
        traces.append(line(f[:121], np.maximum(chosen[:121], 1e-6), name, ORANGE))
    decades = [10.0**n for n in range(-6, 2)]
    chart(
        traces, "Frequency (Hz)", "Amplitude (G peak)", "window_fft", 380,
        type="log", range=[-5, 0.3], tickvals=decades, ticktext=[f"{v:g}" for v in decades],
    )
    st.write("**The signal after the window**")
    chart(
        [line(time, x * sp.window(name, 1000), "Signal")],
        "Time (s)", "Acceleration (G)", "window_time", 260,
    )
    st.write("**Which window to use**")
    uses = {
        plain: "Shock and other signals that start and end at zero",
        "Hanning": "Most steady vibration, and random (PSD). The usual choice",
        "Hamming": "Similar to Hanning; separates close peaks slightly better",
        "Flat top": "Reading the exact height of a steady peak, such as calibration",
    }
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Window": w,
                    "Use it for": use,
                    "Peak may read low by up to": f"{1 - sp.worst_reading(w):.1%}",
                    "Peak width (lines)": f"{sp.noise_bandwidth(w):.2f}",
                }
                for w, use in uses.items()
            ]
        ),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        "A window lowers the signal, so the result must be corrected. This page corrects for peak "
        "height (× 2 for Hanning). For RMS or PSD, the Hanning correction is √(8/3) = 1.63 instead. "
        "Most analysers do this for you, but check the setting."
    )

with st.expander("Formulas"):
    st.latex(r"\Delta f = \frac{1}{T}, \qquad f_{Nyquist} = \frac{f_s}{2}")
    st.latex(r"X_k = \frac{2}{N}\left|\sum_{n=0}^{N-1} x_n\,e^{-j2\pi nk/N}\right|")
    st.latex(r"f_{alias} = \left|f - f_s\,\mathrm{round}(f/f_s)\right|")
    st.latex(r"w_{Hanning}(t) = 1 - \cos^2(\pi t/T)")
st.caption(
    "Reference: T. Irvine, An Introduction to Shock and Vibration Response Spectra, Rev D, "
    "Sections 19, 20 and 26."
)
