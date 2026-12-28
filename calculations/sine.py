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
