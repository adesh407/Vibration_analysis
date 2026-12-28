"""Single-degree-of-freedom formulas, in SI units (kg, N/m, N·s/m, m, s, Hz).

Equation numbers refer to T. Irvine, "An Introduction to Shock and Vibration
Response Spectra", Rev D.
"""
import math

import numpy as np

G = 9.80665  # m/s² per G


def natural_frequency(mass, stiffness):
    return math.sqrt(stiffness / mass) / (2 * math.pi)  # Eqs. 5.4 and 5.5


def stiffness_for(mass, fn):
    return mass * (2 * math.pi * fn) ** 2  # Eq. 5.26


def critical_damping(mass, stiffness):
    return 2 * math.sqrt(stiffness * mass)  # Eq. 12.2


def static_deflection(mass, stiffness):
    return mass * G / stiffness


def free_vibration(fn, zeta, x0, v0, t):
    """Displacement after release from x0 with velocity v0 (Eq. 5.12 when zeta < 1)."""
    wn = 2 * math.pi * fn
    if math.isclose(zeta, 1):
        return np.exp(-wn * t) * (x0 + (v0 + wn * x0) * t)
    if zeta < 1:
        wd = wn * math.sqrt(1 - zeta**2)
        sine_part = (v0 + zeta * wn * x0) / wd * np.sin(wd * t)
        return np.exp(-zeta * wn * t) * (x0 * np.cos(wd * t) + sine_part)
    root = math.sqrt(zeta**2 - 1)
    s1, s2 = -wn * (zeta - root), -wn * (zeta + root)
    c1 = (v0 - s2 * x0) / (s1 - s2)
    return c1 * np.exp(s1 * t) + (x0 - c1) * np.exp(s2 * t)


def settling_time(fn, zeta):
    """Time for the slowest part of the free vibration to decay to about 2% (4 time constants)."""
    wn = 2 * math.pi * fn
    rate = zeta * wn if zeta <= 1 else wn * (zeta - math.sqrt(zeta**2 - 1))
    return 4 / rate


def transmissibility(ratio, zeta):
    """Output/input for base motion, and for machine force to a rigid floor (Eq. 14.54)."""
    r = np.asarray(ratio, dtype=float)
    d = (2 * zeta * r) ** 2
    return np.sqrt((1 + d) / ((1 - r**2) ** 2 + d))


def dynamic_magnification(ratio, zeta):
    """Displacement relative to the static value (Eq. 14.18)."""
    return 1 / math.sqrt((1 - ratio**2) ** 2 + (2 * zeta * ratio) ** 2)


def peak_transmissibility(zeta):
    """Highest transmissibility over all frequencies."""
    r2 = (math.sqrt(1 + 8 * zeta**2) - 1) / (4 * zeta**2)
    return float(transmissibility(math.sqrt(r2), zeta))


def ratio_for_transmissibility(target, zeta):
    """Frequency ratio f/fn above sqrt(2) that gives a target transmissibility below 1.

    Eq. 14.54 rearranged as a quadratic in the square of the ratio.
    """
    if not 0 < target < 1:
        raise ValueError("Target transmissibility must be between 0 and 1")
    t2, d = target**2, 4 * zeta**2
    b = d * t2 - 2 * t2 - d
    return math.sqrt((-b + math.sqrt(b**2 - 4 * t2 * (t2 - 1))) / (2 * t2))


def base_relative_displacement(accel, freq, fn, zeta):
    """Peak mount travel for base acceleration `accel` in m/s² (magnitude of Eq. 14.49)."""
    return accel / (2 * math.pi * fn) ** 2 * dynamic_magnification(freq / fn, zeta)
