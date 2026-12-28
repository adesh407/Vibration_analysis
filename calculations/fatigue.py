"""Fatigue damage at a part's main resonance: S-N line plus Palmgren-Miner summation.

Stress follows the spring force, so it is proportional to the pseudo-acceleration
(natural frequency squared times relative displacement). Equation numbers refer to
T. Irvine, "An Introduction to Shock and Vibration Response Spectra", Rev D.
"""
import math

import numpy as np

from calculations.random_vibration import segments


def cycles_to_failure(stress, strength, at_cycles, b):
    """Basquin S-N line through one known point, with fatigue exponent b."""
    return at_cycles * (strength / stress) ** b


def _gain(f, fn, q):
    """Pseudo-acceleration of the part per unit of base acceleration."""
    r = f / fn
    return 1 / np.sqrt((1 - r**2) ** 2 + (r / q) ** 2)


def sine_sweep(freqs, levels, fn, q, hours, b):
    """Highest response and the sum of amplitude**b over all cycles of a log sweep.

    At a constant octave rate, the time spent per octave depends only on the total
    time, so the sweep rate cancels out.
    """
    highest = total = 0.0
    for f, a in segments(freqs, levels, fn, q):
        response = a * _gain(f, fn, q)
        highest = max(highest, response.max())
        total += np.trapezoid(response**b, f)
    return highest, total * hours * 3600 / math.log(freqs[-1] / freqs[0])


def random(freqs, psd, fn, q, hours, b):
    """Response RMS, cycles, and the sum of amplitude**b by Dirlik's method (Eq. 27.13)."""
    m0 = m1 = m2 = m4 = 0.0  # spectral moments (Eq. 27.2)
    for f, y in segments(freqs, psd, fn, q):
        out = y * _gain(f, fn, q) ** 2
        m0 += np.trapezoid(out, f)
        m1 += np.trapezoid(out * f, f)
        m2 += np.trapezoid(out * f**2, f)
        m4 += np.trapezoid(out * f**4, f)
    seconds = hours * 3600
    gamma = m2 / math.sqrt(m0 * m4)
    xm = m1 / m0 * math.sqrt(m2 / m4)
    d1 = 2 * (xm - gamma**2) / (1 + gamma**2)
    r = (gamma - xm - d1**2) / (1 - gamma - d1 + d1**2)
    d2 = (1 - gamma - d1 + d1**2) / (1 - r)
    d3 = 1 - d1 - d2
    qd = 1.25 * (gamma - d3 - d2 * r) / d1
    shape = d1 * qd**b * math.gamma(1 + b) + 2 ** (b / 2) * math.gamma(1 + b / 2) * (
        d2 * abs(r) ** b + d3
    )
    total = math.sqrt(m4 / m2) * seconds * m0 ** (b / 2) * shape
    return math.sqrt(m0), math.sqrt(m2 / m0) * seconds, total
