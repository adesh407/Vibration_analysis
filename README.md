# Vibration Analysis

A multi-page Streamlit app of vibration calculations.

| Page | Contents |
|---|---|
| Sinusoidal vibration | Displacement, velocity and acceleration conversion; time history; histogram; beat frequency; sine sweep test planning (IEC 60068-2-6) with Grms and resonance fatigue cycles; resonance dwell and test setup checks |
| Single degree of freedom | Natural frequency, damping, free vibration; isolation mount design and check |

Reference: T. Irvine, *An Introduction to Shock and Vibration Response Spectra*, Rev D.

## Run

    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python -m streamlit run app.py

## Test

    .venv\Scripts\python -m unittest discover tests

## Add a page

1. Put the formulas in `calculations/<name>.py`.
2. Put the page in `views/<name>.py`.
3. Add it to `PAGES` in `app.py` and link it from `views/home.py`.

The app has no login: anyone who can reach its address can use it.
