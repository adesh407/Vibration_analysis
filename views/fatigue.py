import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from calculations import fatigue, profile
from calculations.random_vibration import expected_crest_factor
from charts import colors, line, log_axes, show
from profile_input import choose_profile

G = profile.G
BLUE, ORANGE = colors()

st.title("Fatigue life")
st.write("Estimate how much of a part's fatigue life its vibration tests use.")

st.subheader("Part and material")
st.caption("All starting values are made-up examples. Replace them with your own.")
number = {"min_value": 0.001, "format": "%g"}
c1, c2, c3 = st.columns(3)
fn = c1.number_input("Resonance frequency (Hz)", min_value=0.1, value=200.0, format="%g")
q = c2.number_input("Amplification factor, Q", min_value=1.0, value=10.0, format="%g")
per_g = c3.number_input(
    "Stress per G (MPa)",
    value=1.0,
    help="Stress at the critical point when the part itself sees 1 G. Take it from a 1 G static "
    "FEA in the test direction, or a strain gauge. Include stress concentration.",
    **number,
)
c1, c2, c3 = st.columns(3)
strength = c1.number_input("Fatigue strength (MPa)", value=100.0, help="Amplitude.", **number)
at_cycles = c2.number_input(
    "At this number of cycles", min_value=1000.0, value=1e7, format="%g"
)
b = c3.number_input(
    "Fatigue exponent, b",
    min_value=2.0,
    max_value=25.0,
    value=6.4,
    format="%g",
    help="Slope of the S-N curve. The book uses 6.4 for lead wires on circuit boards.",
)
c1, c2, _ = st.columns(3)
yield_strength = c1.number_input("Yield strength (MPa)", value=200.0, **number)
factor = c2.number_input(
    "Safety factor on life", min_value=1.0, value=3.0, format="%g",
    help="3 means the tests may use up to one third of the calculated life.",
)

st.subheader("Tests")
st.write("Choose the tests that shake this point in its critical direction.")
results = []  # name, highest stress, stress for the graph, damage
used = {}  # profile chosen for each test


def add(name, highest, plotted, amplitude_sum):
    damage = amplitude_sum * per_g**b / (at_cycles * strength**b)
    results.append((name, highest * per_g, plotted * per_g, damage))


def hours_input(kind, settings, source, default):
    c1, _, _ = st.columns(3)
    return c1.number_input(
        f"{kind} hours",
        min_value=0.01,
        value=settings.get("hours", default),
        format="%g",
        key=f"{kind}_hours_{source}",
        help="Time in the critical direction, normally the hours for one axis.",
    )


missing = False
sine_tab, random_tab = st.tabs(["Sine sweep", "Random"])
with sine_tab:
    if st.checkbox("Include a sine sweep test", value=True):
        chosen = choose_profile(profile.SINE, locations=False)
        if chosen:
            freqs, levels, settings, source = chosen
            hours = hours_input("Sine", settings, source, 8.0)
            highest, total = fatigue.sine_sweep(freqs, levels / G, fn, q, hours, b)
            used["Sine sweep"] = source
            add("Sine sweep", highest, highest, total)
            st.caption("The sweep rate does not matter when the test is set by hours.")
        missing |= not chosen
with random_tab:
    if st.checkbox("Include a random test", value=True):
        chosen = choose_profile(profile.RANDOM, locations=False)
        if chosen:
            freqs, psd, settings, source = chosen
            hours = hours_input("Random", settings, source, 8.0)
            rms, cycles, total = fatigue.random(freqs, psd / G**2, fn, q, hours, b)
            used["Random"] = source
            add("Random", expected_crest_factor(cycles) * rms, 3 * rms, total)
        missing |= not chosen

st.subheader("Result")
if len(set(used.values())) > 1:
    st.info("The two tests use different profiles. Check that both are for your part.")
if missing:
    st.info("Complete the profile for every included test, or untick the test.")
    st.stop()
if not results:
    st.info("Include at least one test.")
    st.stop()


def percent(value):
    if value < 0.001:
        return "Under 0.001%"
    return f"{value:.3g}%" if value < 1000 else "Over 1000%"


damage = sum(r[3] for r in results)
highest = max(r[1] for r in results)
m1, m2, m3 = st.columns(3)
m1.metric("Life used by the tests", percent(100 * damage))
m2.metric("Allowed with safety factor", percent(100 / factor))
m3.metric("Highest stress expected", f"{highest:.4g} MPa")
if damage >= 1:
    st.error("The part is predicted to **fail** during these tests.")
elif damage > 1 / factor:
    st.warning("The part may survive, but with **less margin than your safety factor**.")
else:
    st.success("The tests use less life than your safety factor allows.")
if highest > yield_strength:
    st.error(
        "The highest stress is above the yield strength. The part may bend or crack early, and "
        "this fatigue estimate is not valid."
    )
st.dataframe(
    pd.DataFrame(
        [
            {
                "Test": name,
                "Profile": used[name],
                "Highest stress (MPa)": f"{top:.4g}",
                "Life used": percent(100 * d),
                "Share of damage": f"{d / damage:.1%}",
            }
            for name, top, _, d in results
        ]
    ),
    hide_index=True,
    width="stretch",
)

st.write("**If the stress estimate is wrong**")
st.dataframe(
    pd.DataFrame(
        [
            {
                "Actual stress": label,
                "Life used": percent(100 * damage * scale**b),
            }
            for label, scale in (("20% lower", 0.8), ("As entered", 1.0), ("20% higher", 1.2))
        ]
    ),
    hide_index=True,
    width="stretch",
)
st.caption(
    f"With b = {b:g}, 20% more stress uses {1.2**b:.2g} times as much life. The same applies to "
    "errors in Q, so measure both if you can."
)

st.write("**Tests on the S-N curve**")
points = [
    (name, d * fatigue.cycles_to_failure(s, strength, at_cycles, b), s)
    for name, _, s, d in results
]
n = np.geomspace(1e3, max(1e9, *(p[1] * 10 for p in points)), 60)
fig = go.Figure(line(n, strength * (at_cycles / n) ** (1 / b), "S-N curve"))
for (name, count, stress), symbol in zip(points, ("circle", "diamond")):
    fig.add_scatter(
        x=[count],
        y=[stress],
        name=name,
        mode="markers+text",
        text=[name],
        textposition="bottom center",
        showlegend=False,
        marker={"size": 11, "color": ORANGE, "symbol": symbol},
        hovertemplate="%{y:.4g} MPa, %{x:.3g} cycles",
    )
log_axes(fig)
decades = [10.0**k for k in range(-6, 16)]
fig.update_xaxes(
    title_text="Cycles", tickvals=decades, ticktext=[f"10<sup>{k}</sup>" for k in range(-6, 16)]
)
fig.update_yaxes(title_text="Stress amplitude (MPa)")
show(fig, 400, "sn")
st.caption(
    "Each marker turns the whole test into equal cycles at one stress: the sweep's highest "
    "stress, or 3σ for random. A marker on the line means 100% of the life is used."
)

with st.expander("Formulas"):
    st.latex(r"N(S) = N_1\,(S_1/S)^b")
    st.latex(r"\text{Life used} = \sum \frac{n_i}{N(S_i)} \quad\text{(Palmgren-Miner)}")
    st.latex(r"S = \text{stress per G} \times \text{response in G}")
    st.write(
        "Random cycles come from Dirlik's method. Sine cycles are added up over the whole sweep."
    )
st.warning(
    "**This is a screening estimate, not proof of life.** It ignores mean stress (such as bolt "
    "preload), temperature, corrosion and surface defects, and assumes one main resonance. It "
    "adds the tests as if run one after the other; sine and random together is more severe."
)
st.caption(
    "Reference: T. Irvine, An Introduction to Shock and Vibration Response Spectra, Rev D, "
    "Section 27."
)
