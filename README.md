# Vibration Analysis

A multi-page Streamlit app of vibration calculations.

| Page | Contents |
|---|---|
| Sinusoidal vibration | Displacement, velocity and acceleration conversion; time history; histogram; beat frequency; sine sweep test planning (IEC 60068-2-6) with Grms and resonance fatigue cycles; resonance dwell and test setup checks |
| Single degree of freedom | Natural frequency, damping, free vibration; isolation mount design and check |
| Random vibration | Overall Grms of a PSD; response, peaks and fatigue cycles at a resonance; response spectrum |
| Fatigue life | Share of a part's life used by a sine sweep and a random test, from stress and S-N data |
| Mechanical shock | Response to a shock pulse; shock response spectrum; drop estimate |
| Bearings | Defect frequencies and matching to a measured peak; rating life with vibration load |
| Signal processing | Data cleaning, FFT settings and aliasing, and windowing, shown on simulated signals |

Reference: T. Irvine, *An Introduction to Shock and Vibration Response Spectra*, Rev D.

## Run

    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python -m streamlit run app.py

## Test

    .venv\Scripts\python -m unittest discover tests

## Saved test profiles

CSV files in the `profiles` folder appear in the "Mounting location or profile" list on the sine
sweep tab. Git ignores the folder, so levels from purchased standards stay on your computer.
The app's download button gives the right format. Optional first lines set the sweep rate and
duration: `# rate: 0.5` and `# hours: 22`.

Random vibration PSDs go in `profiles/random` in the same format.

An optional `profiles/_locations.csv` file is shown as a table that compares the locations.
`profiles/_shocks.csv` does the same on the mechanical shock page.

## Add a page

1. Put the formulas in `calculations/<name>.py`.
2. Put the page in `views/<name>.py`.
3. Add it to `PAGES` in `app.py` and link it from `views/home.py`.

The app has no login: anyone who can reach its address can use it.
