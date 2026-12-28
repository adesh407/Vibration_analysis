import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from calculations import iec60068, profile, sine
from charts import colors, line, show, stacked_lines

BLUE, ORANGE = colors()
MAX_POINTS = 20_000

st.title("Sinusoidal vibration")
converter, beats, sweep, checks = st.tabs(
    [
        "Amplitude converter",
        "Beat frequency",
        "Sine sweep test (IEC 60068-2-6)",
        "Resonance dwell and checks",
    ]
)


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

OWN_TABLE, UPLOAD = "My own table", "Upload a CSV file"


def choose_profile():
    """Let the user pick, upload and edit a stepped profile.

    Returns the frequencies, levels in m/s², settings from the file, and a name for the source.
    """
    saved = profile.saved_profiles()
    locations = profile.location_table()
    if locations:
        st.write("**Test levels by mounting location**")
        st.dataframe(locations[0], hide_index=True, width="stretch", height="content")
        st.caption(
            f"Source: {locations[1]}. Check the values against your own copy. A dash means "
            "the location has no such test. Sine levels are the highest peak in the profile, and "
            "times are per axis. Random levels are for information: this page calculates sine "
            "tests only."
        )
    c1, c2 = st.columns(2)
    source = c1.selectbox("Mounting location or profile", [*saved, OWN_TABLE, UPLOAD])
    freqs, levels, settings = [20, 100, 500], [10, 50, 50], {}
    if source == UPLOAD:
        file = c2.file_uploader(
            "Profile file",
            type="csv",
            help="Two columns with headings: frequency in Hz, and peak acceleration in "
            "m/s² (or G, if the heading says G).",
        )
        if file is None:
            st.info("Choose a CSV file to continue.")
            return None
        source = f"{file.name}_{file.file_id}"
        data = file.getvalue()
    elif source in saved:
        data = saved[source].read_bytes()
    else:
        data = None
        st.caption("These starting values are made up. Replace them with your own.")
    if data is not None:
        try:
            freqs, levels, settings = profile.read_csv(data)
        except ValueError as error:
            st.error(f"This file cannot be used. {error}")
            return None
    if "source" in settings:
        st.caption(f"Source: {settings['source']}. Check the values against your own copy.")
    if not saved:
        st.caption("No saved mounting locations are available here. Upload a file or use a table.")

    column = st.column_config.NumberColumn
    table = st.data_editor(
        pd.DataFrame({profile.FREQUENCY: freqs, profile.LEVEL: levels}, dtype=float),
        num_rows="dynamic",
        hide_index=True,
        key=f"table_{source}",
        column_config={
            profile.FREQUENCY: column(min_value=0.1, format="%g"),
            profile.LEVEL: column(min_value=0.001, format="%g"),
        },
    ).dropna(how="all")
    st.caption(
        "Edit, add or delete rows, or paste from Excel. For a sudden step, use two rows with "
        "the same frequency."
    )
    freqs, levels = table[profile.FREQUENCY].to_numpy(), table[profile.LEVEL].to_numpy()
    try:
        profile.check(freqs, levels)
    except ValueError as error:
        st.error(str(error))
        return None
    return freqs, levels, settings, source


with sweep:
    st.write(
        "Plan a logarithmic sine sweep. Use a single level (constant displacement, then "
        "constant acceleration) or a stepped profile for a mounting location."
    )
    stepped = st.radio("Test level type", ["Single level", "Stepped profile"], horizontal=True)
    stepped = stepped == "Stepped profile"
    chosen, settings, source, fc = None, {}, "single", None
    f_start = f_end = 0.0

    if stepped:
        chosen = choose_profile()
        if chosen:
            freqs, levels, settings, source = chosen
            f_start, f_end = float(freqs[0]), float(freqs[-1])
    else:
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
    c1, c2, c3, c4 = st.columns(4)
    rate = c1.number_input(
        "Sweep rate (octaves/min)",
        min_value=0.01,
        value=settings.get("rate", 1.0),
        format="%g",
        key=f"rate_{source}",
    )
    duration_by = c2.selectbox(
        "Duration set by",
        ["Sweep cycles", "Hours"],
        index=1 if "hours" in settings else 0,
        key=f"duration_{source}",
    )
    if duration_by == "Hours":
        hours = c3.number_input(
            "Hours per axis",
            min_value=0.01,
            value=settings.get("hours", 22.0),
            format="%g",
            key=f"hours_{source}",
            help="ISO 16750-3 sets hours, with a sweep rate of 0.5 octaves/min or slower.",
        )
    else:
        sweeps = c3.number_input("Sweep cycles per axis", min_value=1, value=10)
    axes = c4.number_input("Number of axes", min_value=1, max_value=3, value=3)
    st.caption("One sweep cycle runs from the start to the end frequency and back again.")

    if stepped and not chosen:
        st.write("Complete the profile above to see the results.")
    elif f_end <= f_start:
        st.error("The end frequency must be higher than the start frequency.")
    else:
        if stepped:
            f, a_level = profile.curve(freqs, levels)

            def level_at(frequency):
                return profile.level_at(freqs, levels, frequency)

        else:
            x_peak, a_peak = x_mm / 1e3, a_g * sine.G
            fc = sine.crossover_frequency(x_peak, a_peak)
            f = np.geomspace(f_start, f_end, 300)
            if f_start < fc < f_end:
                f = np.sort(np.append(f, fc))
            a_level = sine.sweep_profile(x_peak, a_peak, f)[1]

            def level_at(frequency):
                return float(sine.sweep_profile(x_peak, a_peak, frequency)[1])

        x_level = a_level / sine.angular_frequency(f) ** 2
        octaves, minutes, cycles = sine.log_sweep(f_start, f_end, rate)
        if duration_by == "Hours":
            sweeps = hours * 60 / (2 * minutes)
        per_axis = 2 * sweeps * minutes

        m1, m2, m3, m4 = st.columns(4)
        if stepped:
            m1.metric("Largest travel (pk-pk)", f"{2e3 * x_level.max():.4g} mm")
        else:
            m1.metric("Crossover frequency", f"{fc:.4g} Hz")
        m2.metric("Time per sweep cycle", f"{2 * minutes:.4g} min")
        m3.metric("Time per axis", f"{per_axis / 60:.3g} h")
        m4.metric("Total sweep time", f"{per_axis * axes / 60:.3g} h")
        st.write(
            f"The range covers {octaves:.3g} octaves. Each axis sees about "
            f"{2 * sweeps * cycles:,.0f} vibration cycles in total. "
            "Setup and resonance searches are not included in the times."
        )
        if duration_by == "Hours":
            whole = math.ceil(sweeps - 1e-9)
            st.write(
                f"{hours:g} h per axis is about **{sweeps:.4g} sweep cycles**. Finishing the "
                f"last one makes {whole:,} cycles, or {2 * whole * minutes / 60:.4g} h."
            )
        if fc and fc <= f_start:
            st.write("The crossover is below the range, so acceleration controls the whole sweep.")
        elif fc and fc >= f_end:
            st.write("The crossover is above the range, so displacement controls the whole sweep.")

        st.subheader("Test level")
        panels = {"Acceleration (G)": a_level / sine.G, "Displacement (mm)": x_level * 1e3}
        show(stacked_lines(f, "Frequency (Hz)", panels, scale="log"), 480, "test_level")
        if stepped:
            st.caption(
                "Levels between points follow a straight line on this log-log graph. Check "
                "that your specification does the same."
            )
            to_save = {"rate": rate, "source": settings.get("source")}
            if duration_by == "Hours":
                to_save["hours"] = hours
            st.download_button(
                "Download this profile (CSV)",
                profile.write_csv(freqs, levels, to_save),
                "sweep_profile.csv",
                "text/csv",
            )

        st.subheader("Grms and fatigue cycles at resonance")
        st.write("A part is damaged mostly while the sweep passes through its resonance.")
        c1, c2, _, _ = st.columns(4)
        fn = c1.number_input(
            "Resonance frequency (Hz)", min_value=0.1, value=200.0, format="%g"
        )
        q = c2.number_input("Amplification factor, Q", min_value=1.0, value=10.0, format="%g")

        if stepped:
            rows = [(f"Point {i}", *point) for i, point in enumerate(zip(freqs, levels), 1)]
        else:
            rows = [("Start", f_start, level_at(f_start)), ("End", f_end, level_at(f_end))]
            if f_start < fc < f_end:
                rows.append(("Crossover", fc, a_peak))
        if not f_start <= fn <= f_end:
            st.warning("The resonance is outside the sweep range, so the test does not excite it.")
        else:
            rows.append(("Resonance", fn, level_at(fn)))
            g_in = level_at(fn) / sine.G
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
        for name, frequency, a_at in sorted(rows, key=lambda row: row[1]):
            x_at = a_at / sine.angular_frequency(frequency) ** 2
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

with checks:
    st.write(
        "Endurance at a critical frequency (a resonance), and checks for the test setup, "
        "based on IEC 60068-2-6:2007."
    )
    c1, c2, c3, _ = st.columns(4)
    crit = c1.number_input("Critical frequency (Hz)", min_value=0.1, value=200.0, format="%g")
    crit_q = c2.number_input("Q at this frequency", min_value=1.0, value=10.0, format="%g")
    level_g = c3.number_input("Test level (G peak)", min_value=0.001, value=5.0, format="%g")

    st.subheader("Dwell at a fixed frequency")
    c1, c2, _, _ = st.columns(4)
    dwell_by = c1.selectbox("Dwell set by", ["Time", "Number of cycles"])
    if dwell_by == "Time":
        dwell_min = c2.number_input(
            "Dwell time (min)",
            min_value=0.01,
            value=30.0,
            format="%g",
            help="Suggested values: 10, 30 or 90 min, or 10 h (5.3.2.1).",
        )
        dwell_cycles = dwell_min * 60 * crit
    else:
        dwell_cycles = c2.number_input(
            "Target cycles", min_value=1.0, value=1e6, step=1e5, format="%g"
        )
        dwell_min = dwell_cycles / crit / 60
    limit_hours = iec60068.MAX_CYCLES / crit / 3600

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Cycles per axis", f"{dwell_cycles:,.0f}")
    dwell_text = f"{dwell_min / 60:.4g} h" if dwell_min >= 60 else f"{dwell_min:.4g} min"
    m2.metric("Dwell per axis", dwell_text)
    m3.metric("Time to reach 10⁷ cycles", f"{limit_hours:.4g} h")
    m4.metric("Response (peak)", f"{crit_q * level_g:.4g} G")
    if dwell_cycles > iec60068.MAX_CYCLES * (1 + 1e-9):
        st.warning(
            f"This is more than 10⁷ cycles, the standard's upper limit for one frequency and "
            f"axis. A dwell of {limit_hours:.3g} h is enough."
        )

    st.subheader("Restricted sweep around the resonance")
    st.write("Use this instead of a dwell when the resonance is unclear or drifts.")
    c1, _, _, _ = st.columns(4)
    crit_rate = c1.number_input(
        "Restricted sweep rate (octaves/min)", min_value=0.01, value=1.0, format="%g"
    )
    low, high = iec60068.restricted_range(crit)
    cycle_min, matching = iec60068.equivalent_restricted_sweep(
        crit, crit_q, dwell_cycles, crit_rate
    )
    matching = math.ceil(matching - 1e-9)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Sweep range", f"{low:.4g}–{high:.4g} Hz")
    m2.metric("Time per restricted cycle", f"{cycle_min:.3g} min")
    m3.metric("Sweep cycles to match dwell", f"{matching:,}")
    m4.metric("Restricted sweep time", f"{matching * cycle_min / 60:.3g} h")
    st.caption(
        "The match gives the same number of cycles near the resonance as the dwell above. "
        "It is this app's estimate, not a rule in the standard."
    )

    st.subheader("Resonance shift after the test")
    c1, c2, _, _ = st.columns(4)
    before = c1.number_input("Frequency before (Hz)", min_value=0.1, value=200.0, format="%g")
    after = c2.number_input("Frequency after (Hz)", min_value=0.1, value=199.5, format="%g")
    shift = after - before
    tolerance = iec60068.critical_frequency_tolerance(before)
    both = tolerance + iec60068.critical_frequency_tolerance(after)
    m1, m2, m3, _ = st.columns(4)
    m1.metric("Shift", f"{shift:+.4g} Hz")
    m2.metric("Shift in percent", f"{shift / before:+.2%}")
    m3.metric("Measurement tolerance", f"±{tolerance:.3g} Hz")
    if abs(shift) <= tolerance + 1e-9:
        st.success("The shift is within the measurement tolerance.")
    elif abs(shift) <= both + 1e-9:
        st.warning("Borderline: errors in the two measurements could explain this. Repeat them.")
    else:
        st.error(
            "The shift is more than measurement error can explain. Check the part for cracks, "
            "loose joints or wear."
        )
    st.caption(
        "Your product specification sets the allowed shift. If mass is unchanged, stiffness "
        f"changed by about {(after / before) ** 2 - 1:+.1%}."
    )

    st.subheader("Tolerance limits")
    check_tol = iec60068.check_point_tolerance(crit)
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Item": item,
                    "Tolerance": f"±{tol:.0%}",
                    "Minimum": f"{nominal * (1 - tol):.4g}",
                    "Nominal": f"{nominal:.4g}",
                    "Maximum": f"{nominal * (1 + tol):.4g}",
                    "Unit": unit_name,
                }
                for item, tol, nominal, unit_name in (
                    ("Level at reference point", iec60068.REFERENCE_TOLERANCE, level_g, "G peak"),
                    ("Level at check points", check_tol, level_g, "G peak"),
                    ("Sweep rate", iec60068.SWEEP_RATE_TOLERANCE, crit_rate, "octaves/min"),
                    ("Dwell frequency", iec60068.FIXED_FREQUENCY_TOLERANCE, crit, "Hz"),
                )
            ]
        ),
        hide_index=True,
        width="stretch",
    )

    st.subheader("Overturning moment on the shaker")
    c1, c2, c3, c4 = st.columns(4)
    part_mass = c1.number_input("Part mass (kg)", min_value=0.001, value=5.0, format="%g")
    table_mass = c2.number_input(
        "Moving mass of table and fixture (kg)", min_value=0.001, value=30.0, format="%g"
    )
    offset = c3.number_input("Sideways offset of CG (mm)", min_value=0.0, value=20.0, format="%g")
    height = c4.number_input("Height of CG (mm)", min_value=0.0, value=100.0, format="%g")
    c1, c2 = st.columns([1, 3], vertical_alignment="bottom")
    allowed = c1.number_input(
        "Shaker's allowed moment (N·m)", min_value=0.0, value=0.0, help="Leave 0 if unknown."
    )
    resonant = c2.checkbox("The part resonates in the test range (multiply by Q)")
    accel = level_g * sine.G * (crit_q if resonant else 1)
    vertical = iec60068.overturning_moment(part_mass, offset / 1e3, accel)
    horizontal = iec60068.overturning_moment(part_mass, height / 1e3, accel)
    mass_ratio = part_mass / table_mass
    m1, m2, m3, _ = st.columns(4)
    m1.metric("Vertical test", f"{vertical:.4g} N·m")
    m2.metric("Horizontal test", f"{horizontal:.4g} N·m")
    m3.metric("Mass ratio, part / table", f"{mass_ratio:.3g}")
    worst = max(vertical, horizontal)
    if allowed and worst > allowed:
        st.error("The moment is more than the shaker allows. Do not run this setup.")
    elif mass_ratio < 0.2:
        st.success("The mass ratio is below 0.2, so the standard needs no rotation check.")
    elif not allowed:
        st.info("The mass ratio is 0.2 or more. Enter the shaker's allowed moment to check it.")
    elif worst > 0.5 * allowed:
        st.warning("The moment is over 50% of the allowed value. Measure the table's rotation.")
    else:
        st.success("The moment is within 50% of the allowed value.")
    st.caption(
        "Measure the offset from the thrust axis, and the height from the horizontal thrust "
        "axis. The 50% rule is for a single shaker. Multiplying by Q assumes the whole part "
        "resonates, which is the worst case."
    )

    st.subheader("Data points at the resonance")
    c1, _, _, _ = st.columns(4)
    points = c1.number_input("Data points per sweep", min_value=2, value=200)
    if not f_start <= crit <= f_end or f_start == f_end:
        st.write("The critical frequency is outside the range set on the sine sweep tab.")
    else:
        found = iec60068.points_in_band(crit, crit_q, f_start, f_end, points)
        band_low, band_high = sine.half_power_band(crit, crit_q)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("−3 dB width", f"{band_high - band_low:.4g} Hz")
        m2.metric("Points in that width", f"{found}")
        for column, count in ((m3, 3), (m4, 5)):
            needed = iec60068.points_needed(crit, crit_q, f_start, f_end, count)
            column.metric(f"Points per sweep for {count}", f"{needed:,}")
        if found >= 5:
            st.success("There are enough points to locate the resonance well.")
        elif found >= 3:
            st.info("This meets the minimum of 3 points. Five is better.")
        else:
            st.warning("Too few points: the resonance and Q may be wrong. Use more points.")
        st.caption(
            f"For one pass from {f_start:g} to {f_end:g} Hz (from the sine sweep tab), with "
            "points evenly spaced on a log scale."
        )

    with st.expander("Dwell and check formulas"):
        st.latex(r"N = 60\,t\,f, \qquad \text{restricted range} = 0.8f \text{ to } 1.2f")
        st.latex(r"M_{vertical} = m\,d\,A, \qquad M_{horizontal} = m\,h\,A")
        st.write("t is in minutes, d is the sideways offset and h the height of the CG.")
        st.write(
            "Clauses: dwell 5.3.2 and A.6.2; restricted sweep 3.11 and 8.3.2; shift 8.2 and "
            "4.1.5.3; tolerances 4.1.4 to 4.1.6; moment A.2.4; data points A.3.1."
        )

st.caption(
    "Reference: T. Irvine, An Introduction to Shock and Vibration Response Spectra, "
    "Rev D, Sections 13 and 17; IEC 60068-2-6:2007."
)
