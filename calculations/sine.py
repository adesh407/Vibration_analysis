"""Sinusoidal vibration formulas, in SI units (m, m/s, m/s², Hz).

Equation numbers refer to T. Irvine, "An Introduction to Shock and Vibration
Response Spectra", Rev D, Section 13.
"""
import math

import numpy as np

G = 9.80665  # m/s² per G
INCH = 0.0254  # m per inch

# Multiply a value in the given unit by its factor to get SI.
UNITS = {
    "Acceleration": {"G": G, "m/s²": 1.0},
    "Velocity": {"mm/s": 1e-3, "m/s": 1.0, "in/s": INCH},
    "Displacement": {"mm": 1e-3, "in": INCH},
}

# Multiply an amplitude of the given type by its factor to get zero-to-peak (Eq. 13.1).
TO_PEAK = {"Zero-to-peak": 1.0, "Peak-to-peak": 0.5, "RMS": math.sqrt(2)}


def angular_frequency(freq_hz):
    return 2 * math.pi * freq_hz


def peak_amplitudes(quantity, peak, freq_hz):
    """Peak displacement, velocity and acceleration from any one of them.

    V = ωX and A = ω²X (Tables 13.1 and 13.2, Eqs. 13.6 and 13.7).
    """
    if freq_hz <= 0:
        raise ValueError("Frequency must be greater than zero")
    w = angular_frequency(freq_hz)
    x = peak / {"Displacement": 1.0, "Velocity": w, "Acceleration": w**2}[quantity]
    return {"Displacement": x, "Velocity": w * x, "Acceleration": w**2 * x}


def waveforms(x_peak, freq_hz, t):
    """Time histories for x(t) = X sin(ωt) (Eqs. 13.3 to 13.5)."""
    w = angular_frequency(freq_hz)
    return {
        "Displacement": x_peak * np.sin(w * t),
        "Velocity": w * x_peak * np.cos(w * t),
        "Acceleration": -(w**2) * x_peak * np.sin(w * t),
    }


def sine_histogram(bins=20):
    """Bin edges (fraction of peak) and exact share of time a sine spends in each bin."""
    edges = np.linspace(-1, 1, bins + 1)
    return edges, np.diff(np.arcsin(edges)) / math.pi


def beat_frequency(f1, f2):
    return abs(f1 - f2)


def beat_signal(a1, f1, a2, f2, t):
    """Sum of two sines and its envelope."""
    signal = a1 * np.sin(2 * np.pi * f1 * t) + a2 * np.sin(2 * np.pi * f2 * t)
    squared = a1**2 + a2**2 + 2 * a1 * a2 * np.cos(2 * np.pi * (f1 - f2) * t)
    return signal, np.sqrt(np.maximum(squared, 0))


def crossover_frequency(x_peak, a_peak):
    """Frequency where constant displacement meets constant acceleration (Eq. 17.3)."""
    return math.sqrt(a_peak / x_peak) / (2 * math.pi)


def sweep_profile(x_peak, a_peak, freq_hz):
    """Peak displacement and acceleration when both limits apply at each frequency."""
    w2 = (2 * np.pi * np.asarray(freq_hz, dtype=float)) ** 2
    accel = np.minimum(w2 * x_peak, a_peak)
    return accel / w2, accel


def log_sweep(f1, f2, octaves_per_min):
    """Octaves, minutes and vibration cycles for one pass from f1 to f2.

    Cycles are the integral of f(t) = f1 * 2^(R*t) over the pass (Eq. 17.2).
    """
    if not 0 < f1 < f2 or octaves_per_min <= 0:
        raise ValueError("Need 0 < f1 < f2 and a positive sweep rate")
    octaves = math.log2(f2 / f1)
    cycles = 60 * (f2 - f1) / (octaves_per_min * math.log(2))
    return octaves, octaves / octaves_per_min, cycles


def half_power_band(fn, q):
    """Half-power (-3 dB) frequencies of a lightly damped resonance; width is fn/Q (Eq. 17.5)."""
    half = 1 / (2 * q)
    centre = math.sqrt(1 + half**2)
    return fn * (centre - half), fn * (centre + half)
