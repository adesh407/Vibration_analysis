"""Cleaning, windowing and Fourier transform of a measured signal.

Equation numbers refer to T. Irvine, "An Introduction to Shock and Vibration
Response Spectra", Rev D.
"""
import numpy as np

# Cosine-sum coefficients
WINDOWS = {
    "None (rectangular)": (1.0,),
    "Hanning": (0.5, 0.5),  # Eq. 20.8
    "Hamming": (0.54, 0.46),
    "Flat top": (0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368),
}


def window(name, count):
    phase = 2 * np.pi * np.arange(count) / count
    return sum((-1) ** k * a * np.cos(k * phase) for k, a in enumerate(WINDOWS[name]))


def spectrum(x, rate, name="None (rectangular)"):
    """Frequencies and peak amplitudes up to the Nyquist frequency (Eq. 20.7).

    Divides by the window's mean, so that a steady sine keeps its amplitude.
    """
    w = window(name, len(x)) * np.ones(len(x))
    amplitude = np.abs(np.fft.rfft(x * w)) / w.sum()
    amplitude[1 : (len(x) + 1) // 2] *= 2  # all but zero and the Nyquist frequency
    return np.fft.rfftfreq(len(x), 1 / rate), amplitude


def worst_reading(name):
    """Share of a sine's amplitude that is shown when it falls midway between two lines."""
    count = 1000
    x = np.exp(2j * np.pi * 100.5 * np.arange(count) / count)
    w = window(name, count) * np.ones(count)
    return np.abs(np.fft.fft(x * w)).max() / w.sum()


def noise_bandwidth(name):
    """Width of the window's peak for noise, in frequency lines."""
    w = window(name, 1000) * np.ones(1000)
    return 1000 * (w**2).sum() / w.sum() ** 2


def alias(frequency, rate):
    """Frequency at which a sine appears after sampling (Section 19.5)."""
    return abs(frequency - rate * round(frequency / rate))


def remove_trend(t, x):
    """Subtract the best straight line, which removes the offset and slow drift."""
    centred = t - t.mean()
    slope = (centred * x).sum() / (centred**2).sum()
    return x - x.mean() - slope * centred


def remove_spikes(x, limit=6.0, width=5):
    """Replace points far from the median of their neighbours. Returns signal and count.

    The normal scatter comes from each point's distance to the average of its two
    neighbours, because on a smooth signal most points equal their local median.
    A spike at the very first or last point is not found.
    """
    padded = np.pad(x, width // 2, mode="reflect", reflect_type="odd")
    median = np.median(np.lib.stride_tricks.sliding_window_view(padded, width), axis=1)
    error = np.abs(x - median)
    spread = 1.4826 * np.median(np.abs(x[1:-1] - (x[:-2] + x[2:]) / 2))
    bad = error > limit * spread
    return np.where(bad, median, x), int(bad.sum())


def band_filter(x, rate, low=0.0, high=0.0, order=4):
    """Butterworth-shaped high-pass and low-pass filter without phase shift. 0 means off."""
    f = np.fft.rfftfreq(len(x), 1 / rate)
    gain = np.ones(len(f))
    if low:
        gain[0] = 0
        gain[1:] /= np.sqrt(1 + (low / f[1:]) ** (2 * order))
    if high:
        gain /= np.sqrt(1 + (f / high) ** (2 * order))
    return np.fft.irfft(np.fft.rfft(x) * gain, len(x))


def example_signal():
    """Simulated measurement: time, clean vibration, and the same with typical faults."""
    rate, count = 2000, 4000
    rng = np.random.default_rng(1)
    t = np.arange(count) / rate
    clean = 2 * np.sin(2 * np.pi * 50 * t) + 0.5 * np.sin(2 * np.pi * 120 * t)
    faulty = clean + 0.15 * rng.normal(size=count) + 1.5 + 1.0 * t
    spikes = rng.choice(np.arange(20, count - 20), 8, replace=False)
    faulty[spikes] += rng.choice([-1, 1], 8) * rng.uniform(12, 20, 8)
    return rate, t, clean, faulty
