"""Response of a part with one resonance to classical shock pulses and drops.

Equation numbers refer to T. Irvine, "An Introduction to Shock and Vibration
Response Spectra", Rev D. Accelerations are in m/s² and times in seconds.
"""
import math

import numpy as np

from calculations.sine import G

# Pulse shape for time as a fraction (0 to 1) of the duration, and its area
PULSES = {
    "Half-sine": (lambda x: np.sin(np.pi * x), 2 / np.pi),
    "Terminal sawtooth": (lambda x: x, 0.5),
    "Trapezoid (10% rise and fall)": (
        lambda x: np.clip(np.minimum(x, 1 - x) / 0.1, 0, 1),
        0.9,
    ),
}


def velocity_change(shape, peak, duration):
    return PULSES[shape][1] * peak * duration


def _free(z, v, wn, zeta, t):
    """Damped free vibration from displacement z and velocity v."""
    wd = wn * math.sqrt(1 - zeta**2)
    decay, c, s = np.exp(-zeta * wn * t), np.cos(wd * t), np.sin(wd * t)
    return (
        decay * (z * c + (v + zeta * wn * z) / wd * s),
        decay * (v * c - (wn**2 * z + zeta * wn * v) / wd * s),
    )


def response(shape, peak, duration, fn, q, ring_cycles=1.5, steps=1000):
    """Exact response for input that is a straight line within each step (Eq. 23.7).

    fn may be an array. Returns time, input, absolute acceleration and relative
    displacement, with time along the first axis.
    """
    wn = 2 * np.pi * np.atleast_1d(np.asarray(fn, dtype=float))
    zeta = 1 / (2 * q)
    steps = max(steps, math.ceil(40 * wn.max() * duration / (2 * np.pi)))
    steps += -steps % 10  # keep the trapezoid's corners on the time grid
    t = np.linspace(0, duration, steps + 1)
    base = peak * PULSES[shape][0](t / duration)
    dt = duration / steps
    z = np.zeros((steps + 1, wn.size))
    v = np.zeros_like(z)
    for i in range(steps):
        slope = (base[i + 1] - base[i]) / dt
        start = -base[i] / wn**2 + 2 * zeta * slope / wn**3
        rate = -slope / wn**2
        zh, vh = _free(z[i] - start, v[i] - rate, wn, zeta, dt)
        z[i + 1], v[i + 1] = zh + start + rate * dt, vh + rate
    after = np.linspace(0, 1, 1 + math.ceil(200 * ring_cycles))[:, None]
    after = after * ring_cycles * 2 * np.pi / wn
    z_after, v_after = _free(z[-1], v[-1], wn, zeta, after)
    z, v = np.vstack([z, z_after]), np.vstack([v, v_after])
    times = np.vstack([np.repeat(t[:, None], wn.size, axis=1), duration + after])
    base = np.concatenate([base, np.zeros(len(after))])
    return times, base, -(wn**2 * z + 2 * zeta * wn * v), z


def peaks(shape, peak, duration, fn, q):
    """Highest positive and negative acceleration, and highest relative displacement."""
    _, _, acceleration, z = response(shape, peak, duration, fn, q)
    return acceleration.max(axis=0), -acceleration.min(axis=0), np.abs(z).max(axis=0)


def drop(height, fn):
    """Impact velocity, peak acceleration and peak displacement (Eqs. 23.1 to 23.5)."""
    velocity = math.sqrt(2 * G * height)
    wn = 2 * math.pi * fn
    return velocity, wn * velocity, velocity / wn
