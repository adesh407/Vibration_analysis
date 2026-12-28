"""Input shared by pages that need a test profile: pick, upload or edit a table."""
import pandas as pd
import streamlit as st

from calculations import profile

OWN_TABLE, UPLOAD = "My own table", "Upload a CSV file"
# Starting values for the user's own table, in SI units, and what to say about them
START = {
    profile.SINE: (
        [20, 100, 500],
        [10, 50, 50],
        "These starting values are made up. Replace them with your own.",
    ),
    profile.RANDOM: (
        [20, 80, 350, 2000],
        [v * profile.G**2 for v in (0.01, 0.04, 0.04, 0.007)],
        "The starting values are NAVMAT P-9492, a general workmanship test. Replace them "
        "with your own.",
    ),
}


def show_locations():
    locations = profile.local_table()
    if locations:
        st.write("**Test levels by mounting location**")
        st.dataframe(locations[0], hide_index=True, width="stretch", height="content")
        st.caption(
            f"Source: {locations[1]}. Check the values against your own copy. A dash means "
            "the location has no such test. Sine levels are the highest peak in the profile, and "
            "times are per axis."
        )


def choose_profile(kind, locations=True):
    """Let the user pick, upload and edit a profile.

    Returns the frequencies, levels in SI units, settings from the file, and a name for the
    source, or None if there is no valid profile yet.
    """
    if locations:
        show_locations()
    saved = profile.saved_profiles(kind)
    c1, c2 = st.columns(2)
    source = c1.selectbox("Mounting location or profile", [*saved, OWN_TABLE, UPLOAD], key=f"profile_{kind.subfolder}")
    freqs, levels, note = START[kind]
    settings, data = {}, None
    if source == UPLOAD:
        file = c2.file_uploader(
            "Profile file",
            key=f"file_{kind.subfolder}",
            type="csv",
            help=f"Two columns with headings: {profile.FREQUENCY}, and {kind.level} or "
            f"{kind.level_g}.",
        )
        if file is None:
            st.info("Choose a CSV file to continue.")
            return None
        source = f"{file.name}_{file.file_id}"
        data = file.getvalue()
    elif source in saved:
        data = saved[source].read_bytes()
    else:
        st.caption(note)
    if data is not None:
        try:
            freqs, levels, settings = profile.read_csv(data, kind)
        except ValueError as error:
            st.error(f"This file cannot be used. {error}")
            return None
    if "source" in settings:
        st.caption(f"Source: {settings['source']}. Check the values against your own copy.")
    if not saved:
        st.caption("No saved mounting locations are available here. Upload a file or use a table.")

    heading, factor = kind.level, 1.0
    if kind is profile.RANDOM:
        heading = st.radio(
            "Table unit",
            [kind.level, kind.level_g],
            index=1 if data is None else 0,
            horizontal=True,
            key=f"unit_{source}",
            help="Choose this first: changing it resets your edits to the table.",
        )
        factor = kind.g_factor if heading == kind.level_g else 1.0
    column = st.column_config.NumberColumn
    table = st.data_editor(
        pd.DataFrame(
            {profile.FREQUENCY: freqs, heading: [v / factor for v in levels]}, dtype=float
        ),
        num_rows="dynamic",
        hide_index=True,
        key=f"table_{source}_{heading}",
        column_config={
            profile.FREQUENCY: column(min_value=0.1, format="%g"),
            heading: column(min_value=1e-9, format="%g"),
        },
    ).dropna(how="all")
    st.caption(
        "Edit, add or delete rows, or paste from Excel. For a sudden step, use two rows with "
        "the same frequency."
    )
    freqs, levels = table[profile.FREQUENCY].to_numpy(), table[heading].to_numpy() * factor
    try:
        profile.check(freqs, levels)
    except ValueError as error:
        st.error(str(error))
        return None
    return freqs, levels, settings, source
