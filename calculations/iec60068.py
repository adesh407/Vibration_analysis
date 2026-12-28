"""Resonance dwell and test checks based on IEC 60068-2-6:2007 (Test Fc).

Clause numbers refer to that edition. SI units unless a name says otherwise.
"""
import math

from calculations.sine import half_power_band, log_sweep

MAX_CYCLES = 1e7  # upper limit for endurance at one frequency and axis (5.3.2.2, A.6.2)
REFERENCE_TOLERANCE = 0.15  # 4.1.4.1
SWEEP_RATE_TOLERANCE = 0.10  # 4.1.6
FIXED_FREQUENCY_TOLERANCE = 0.02  # 4.1.5.2 a)


def check_point_tolerance(freq):
    return 0.25 if freq <= 500 else 0.50  # 4.1.4.2


def critical_frequency_tolerance(freq):
    """Tolerance in Hz when comparing critical frequencies before and after (4.1.5.3)."""
    if freq <= 0.5:
        return 0.05
    if freq <= 5:
        return 0.10 * freq
    if freq <= 100:
        return 0.5
    return 0.005 * freq


def restricted_range(freq):
    return 0.8 * freq, 1.2 * freq  # 3.11


def equivalent_restricted_sweep(freq, q, dwell_cycles, rate):
    """Minutes per sweep cycle, and sweep cycles that match a dwell near the resonance.

    The match counts vibration cycles inside the half-power band. It is an engineering
    estimate: the standard only says to lengthen the dwell time in proportion (A.1).
    """
    low, high = restricted_range(freq)
    band_low, band_high = half_power_band(freq, q)
    per_pass = log_sweep(max(low, band_low), min(high, band_high), rate)[2]
    return 2 * log_sweep(low, high, rate)[1], dwell_cycles / (2 * per_pass)


def points_in_band(freq, q, f1, f2, points):
    """Points sure to fall in the half-power band, for `points` log-spaced over f1 to f2."""
    low, high = half_power_band(freq, q)
    spacing = math.log2(f2 / f1) / (points - 1)
    return math.floor(math.log2(high / low) / spacing + 1e-9)


def points_needed(freq, q, f1, f2, in_band):
    """Points over f1 to f2 so that at least `in_band` fall in the half-power band (A.3.1)."""
    low, high = half_power_band(freq, q)
    return math.ceil(in_band * math.log2(f2 / f1) / math.log2(high / low) - 1e-9) + 1


def overturning_moment(mass, arm, accel):
    return mass * arm * accel  # A.2.4
