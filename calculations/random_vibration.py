"""Random vibration formulas. PSD units are free: a PSD in G²/Hz gives results in G.

Equation numbers refer to T. Irvine, "An Introduction to Shock and Vibration
Response Spectra", Rev D.
"""
import math

import numpy as np

from calculations.sdof import transmissibility


def psd_rms(freqs, psd, power=0):
    """Square root of the area under psd * f**power, exact for log-log lines (Eq. 21.7)."""
    area = 0.0
    for f1, f2, y1, y2 in zip(freqs, freqs[1:], psd, psd[1:]):
        if f1 == f2:
            continue
        octave = math.log(f2 / f1)
        m = math.log(y2 / y1) / octave + power + 1
        width = octave if abs(m * octave) < 1e-9 else math.expm1(m * octave) / m
        area += y1 * f1 ** (power + 1) * width
    return math.sqrt(area)


def velocity_rms(freqs, psd):
    return psd_rms(freqs, psd, -2) / (2 * math.pi)  # Eq. 21.11


def displacement_rms(freqs, psd):
    return psd_rms(freqs, psd, -4) / (2 * math.pi) ** 2  # Eq. 21.12


def _segments(freqs, psd, fn, q):
    """Fine frequency grid and input PSD per segment, with extra points at the resonance."""
    near = fn * (1 + np.sinh(np.linspace(-6, 6, 241)) / (20 * q))
    for f1, f2, y1, y2 in zip(freqs, freqs[1:], psd, psd[1:]):
        if f1 == f2:
            continue
        f = np.geomspace(f1, f2, 200)
        f[0], f[-1] = f1, f2
        f = np.unique(np.concatenate([f, near[(near > f1) & (near < f2)]]))
        slope = math.log(y2 / y1) / math.log(f2 / f1)
        yield f, y1 * (f / f1) ** slope


def response(freqs, psd, fn, q):
    """Response of a part with one resonance to base excitation (Eqs. 21.22 and 21.23).

    Returns the response RMS, its zero-crossing rate, and the zero-crossing rate of the
    relative displacement, which drives stress. Rates are in Hz.
    """
    zeta = 1 / (2 * q)
    area = area_f2 = rel = rel_f2 = 0.0
    for f, y in _segments(freqs, psd, fn, q):
        r = f / fn
        out = y * transmissibility(r, zeta) ** 2
        z = y / ((1 - r**2) ** 2 + (2 * zeta * r) ** 2)
        area += np.trapezoid(out, f)
        area_f2 += np.trapezoid(out * f**2, f)
        rel += np.trapezoid(z, f)
        rel_f2 += np.trapezoid(z * f**2, f)
    return math.sqrt(area), math.sqrt(area_f2 / area), math.sqrt(rel_f2 / rel)


def response_curve(freqs, psd, fn, q):
    """Frequencies, input PSD and response PSD for drawing."""
    parts = list(_segments(freqs, psd, fn, q))
    f, y = (np.concatenate(column) for column in zip(*parts))
    return f, y, y * transmissibility(f / fn, 1 / (2 * q)) ** 2


def miles_rms(fn, q, psd_at_fn):
    """Miles' equation: quick estimate for a flat PSD around the resonance (Eq. 21.18)."""
    return math.sqrt(math.pi / 2 * fn * q * psd_at_fn)


def expected_crest_factor(cycles):
    """Highest peak expected in a number of cycles, in multiples of the RMS (Eq. 18.8)."""
    root = math.sqrt(2 * math.log(max(cycles, 2)))
    return root + 0.5772 / root


def cycles_above(cycles, sigma):
    """Cycles with peaks above sigma times the RMS, for Rayleigh peaks (Eq. 18.10)."""
    return cycles * math.exp(-(sigma**2) / 2)
