import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from calculations import profile
from calculations import random_vibration as rv
from charts import colors, line, log_axes, show
from profile_input import choose_profile

G = profile.G
BLUE, ORANGE = colors()
LEGEND = {"orientation": "h", "yanchor": "bottom", "y": 1, "x": 0}

st.title("Random vibration")
st.write(
    "Random vibration shakes at all frequencies at once. A PSD (power spectral density) shows "
    "how strong it is at each frequency."
)
chosen = choose_profile(profile.RANDOM)
if not chosen:
    st.stop()
freqs, psd, settings, source = chosen
psd_g = psd / G**2

c1, c2, _, _ = st.columns(4)
hours = c1.number_input(
    "Hours per axis",
    min_value=0.01,
    value=settings.get("hours", 8.0),
    format="%g",
    key=f"random_hours_{source}",
)
axes = c2.number_input("Number of axes", min_value=1, max_value=3, value=3)

st.subheader("Test input")
grms = rv.psd_rms(freqs, psd_g)
m1, m2, m3, m4 = st.columns(4)
m1.metric("Overall level", f"{grms:.4g} Grms")
m2.metric("Overall level in m/s²", f"{grms * G:.4g} rms")
m3.metric("Input peaks (3σ)", f"{3 * grms:.4g} G")
m4.metric("Total test time", f"{hours * axes:.4g} h")
m1, m2, _, _ = st.columns(4)
m1.metric("Shaker velocity (3σ)", f"{3 * rv.velocity_rms(freqs, psd):.3g} m/s")
m2.metric("Shaker travel (3σ, pk-pk)", f"{6e3 * rv.displacement_rms(freqs, psd):.3g} mm")
st.caption("Compare the 3σ values with your shaker's limits. Occasional peaks go higher.")

st.subheader("Response of the part")
st.write("Enter the part's main resonance. Measure it with a low-level sine sweep if you can.")
c1, c2, _, _ = st.columns(4)
fn = c1.number_input("Resonance frequency (Hz)", min_value=0.1, value=200.0, format="%g")
q = c2.number_input("Amplification factor, Q", min_value=1.0, value=10.0, format="%g")

out_rms, rate, stress_rate = rv.response(freqs, psd_g, fn, q)
seconds = hours * 3600
cycles = stress_rate * seconds
rounded_cycles = float(f"{cycles:.3g}")
crest = rv.expected_crest_factor(rate * seconds)
m1, m2, m3, m4 = st.columns(4)
m1.metric("Response", f"{out_rms:.4g} Grms")
m2.metric("Response peaks (3σ)", f"{3 * out_rms:.4g} G")
m3.metric("Highest peak expected", f"{crest * out_rms:.4g} G")
m4.metric("Vibration cycles per axis", f"{rounded_cycles:,.0f}")
st.write(
    f"Over {hours:g} h, the highest peak is likely to be about {crest:.2g}σ, so designing for "
    "3σ alone is not enough."
)
if not freqs[0] <= fn <= freqs[-1]:
    st.warning("The resonance is outside the PSD's range, so this test does not excite it fully.")
else:
    miles = rv.miles_rms(fn, q, profile.level_at(freqs, psd_g, fn))
    st.write(
        f"Quick check: Miles' equation gives {miles:.4g} Grms. It assumes a flat PSD, so the "
        "value above is more accurate when the PSD slopes near the resonance."
    )

f, y_in, y_out = rv.response_curve(freqs, psd_g, fn, q)
fig = go.Figure([line(f, y_in, "Test input"), line(f, y_out, "Part response", ORANGE)])
log_axes(fig)
fig.update_xaxes(title_text="Frequency (Hz)", hoverformat=".4g")
# Leave out the far tail of the response, and label only the decades
low, high = np.log10(y_in.min() / 10), np.log10(max(y_in.max(), y_out.max()) * 1.5)
decades = [10.0**n for n in range(-12, 7)]
fig.update_yaxes(
    title_text="PSD (G²/Hz)",
    range=[low, high],
    tickvals=decades,
    ticktext=[f"{v:g}" for v in decades],
)
fig.update_layout(hovermode="x unified", showlegend=True, legend=LEGEND)
show(fig, 420, "psd")

to_save = {"hours": hours, "source": settings.get("source")}
st.download_button(
    "Download this profile (CSV)",
    profile.write_csv(freqs, psd, to_save, profile.RANDOM),
    "random_profile.csv",
    "text/csv",
)

st.subheader("Fatigue cycles by level")
bands = [0, 1, 2, 3, 4]
above = [rv.cycles_above(cycles, s) for s in bands] + [0]
st.dataframe(
    pd.DataFrame(
        [
            {
                "Peak size": f"{s}σ to {s + 1}σ" if s < 4 else "Above 4σ",
                "Response (G peak)": f"{s * out_rms:.3g} to {(s + 1) * out_rms:.3g}"
                if s < 4
                else f"Above {4 * out_rms:.3g}",
                "Share of cycles": f"{(above[i] - above[i + 1]) / cycles:.2%}",
                "Cycles per axis": f"{above[i] - above[i + 1]:,.0f}",
            }
            for i, s in enumerate(bands)
        ]
    ),
    hide_index=True,
    width="stretch",
)
st.caption(
    "Few cycles are above 3σ, but they can cause a large share of the damage. Predicting failure "
    "also needs the stress and the material's S-N curve."
)

st.subheader("If you do not know the resonance")
st.write(f"This graph shows the response for every possible resonance frequency, with Q = {q:g}.")
sweep = np.geomspace(freqs[0], freqs[-1], 150)
one_sigma = np.array([rv.response(freqs, psd_g, x, q)[0] for x in sweep])
fig = go.Figure(
    [line(sweep, one_sigma, "Grms (1σ)"), line(sweep, 3 * one_sigma, "3σ peak", ORANGE)]
)
log_axes(fig)
fig.update_xaxes(title_text="Resonance frequency of the part (Hz)", hoverformat=".4g")
fig.update_yaxes(title_text="Response (G)")
fig.update_layout(hovermode="x unified", showlegend=True, legend=LEGEND)
show(fig, 380, "response_spectrum")

with st.expander("Formulas"):
    st.latex(r"G_{rms} = \sqrt{\int PSD(f)\,df}")
    st.latex(r"PSD_{response} = \frac{1+(2\zeta r)^2}{(1-r^2)^2+(2\zeta r)^2}\,PSD_{input}")
    st.latex(r"r = f/f_n, \qquad \zeta = 1/(2Q)")
    st.latex(r"\text{Miles: } G_{rms} = \sqrt{\tfrac{\pi}{2}\,f_n\,Q\,PSD(f_n)}")
    st.latex(r"\text{Highest peak} \approx \sqrt{2\ln N} + \frac{0.5772}{\sqrt{2\ln N}}")
    st.latex(r"\text{Share of cycles above } k\sigma = e^{-k^2/2}")
    st.write("N is the number of vibration cycles in the test, and the highest peak is in σ.")

st.caption(
    "Reference: T. Irvine, An Introduction to Shock and Vibration Response Spectra, Rev D, "
    "Sections 18, 21 and 22. Assumes steady, Gaussian vibration and one main resonance."
)
