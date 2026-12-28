"""Test profiles: sine sweep levels or random vibration PSDs at a list of frequencies.

Between points the level is a straight line on log-log axes. A constant displacement
section is therefore exact when both of its end points have the same displacement.
Two points at the same frequency make a sudden step.
"""
import csv
import io
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from calculations.sine import G

FOLDER = Path(__file__).resolve().parents[1] / "profiles"  # local only, ignored by Git
FREQUENCY = "Frequency (Hz)"
SETTINGS = ("rate", "hours", "source")


@dataclass(frozen=True)
class Kind:
    """What the second column of a profile holds."""

    subfolder: str  # inside FOLDER
    level: str  # heading, in SI units
    level_g: str  # heading, in G units
    g_factor: float  # multiply a level in G units by this to get SI


SINE = Kind("", "Acceleration (m/s² peak)", "Acceleration (G peak)", G)
RANDOM = Kind("random", "PSD ((m/s²)²/Hz)", "PSD (G²/Hz)", G**2)


def saved_profiles(kind=SINE):
    """Names and paths of the CSV files in the local profiles folder."""
    return {p.stem: p for p in sorted((FOLDER / kind.subfolder).glob("[!_]*.csv"))}


def local_table(name="_locations.csv"):
    """A comparison table from the local profiles folder, and its source, or None."""
    path = FOLDER / name
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8-sig")
    source = re.search(r"^# source: *(.+?)[,; ]*$", text, re.MULTILINE)
    table = pd.read_csv(io.StringIO(text), comment="#", dtype=str).fillna("–")
    return table, source[1] if source else "local file"


def read_csv(data, kind=SINE):
    """Return (frequencies, levels in SI units, settings) from the bytes of a CSV file."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252")  # Excel's plain "CSV" format
    settings, lines = {}, []
    for text_line in text.splitlines():
        if text_line.lstrip().startswith("#"):
            # Excel pads short rows with separators when it saves the file again.
            key, _, value = text_line.lstrip("# ").rstrip(",; ").partition(":")
            if key.strip() in SETTINGS:
                settings[key.strip()] = value.strip()
        elif text_line.strip(" ,;\t"):
            lines.append(text_line)
    if len(lines) < 3:
        raise ValueError("The file needs a heading row and at least two points.")
    separator = next((s for s in (";", "\t") if s in lines[0]), ",")
    heading, *rows = csv.reader(lines, delimiter=separator)
    if len(heading) < 2 or re.fullmatch(r"[\d.,\s]+", heading[0]):
        raise ValueError("The first row must have two headings: frequency and level.")
    in_g = re.search(r"\bG(rms)?(²|\^?2)?(?!\w)", heading[1]) and "m/s" not in heading[1]
    try:
        freqs, levels = np.array([[float(r[0]), float(r[1])] for r in rows]).T
    except (ValueError, IndexError):
        raise ValueError("Every row needs a frequency and a level as numbers.") from None
    for key in ("rate", "hours"):
        if key in settings:
            try:
                settings[key] = float(settings[key])
            except ValueError:
                raise ValueError(f"The '# {key}:' line must contain a number.") from None
            if not 0.01 <= settings[key] < 1e6:
                raise ValueError(f"The '# {key}:' value must be at least 0.01.")
    return freqs, levels * (kind.g_factor if in_g else 1), settings


def write_csv(freqs, levels, settings, kind=SINE):
    lines = [f"# {k}: {settings[k]}" for k in SETTINGS if settings.get(k)]
    lines += [f"{FREQUENCY},{kind.level}"] + [f"{f:.10g},{a:.10g}" for f, a in zip(freqs, levels)]
    return ("\n".join(lines) + "\n").encode("utf-8-sig")


def check(freqs, levels):
    """Raise ValueError with a message for the user if the profile cannot be used."""
    freqs, levels = np.asarray(freqs, dtype=float), np.asarray(levels, dtype=float)
    if len(freqs) < 2:
        raise ValueError("Enter at least two points.")
    if not (np.all(np.isfinite(freqs)) and np.all(np.isfinite(levels))):
        raise ValueError("Every row needs both a frequency and a level.")
    if np.any(freqs <= 0) or np.any(levels <= 0):
        raise ValueError("Frequencies and levels must be greater than zero.")
    if np.any(np.diff(freqs) < 0):
        raise ValueError("List the frequencies from lowest to highest.")
    if np.any(freqs[2:] == freqs[:-2]):
        raise ValueError("Use at most two rows for the same frequency.")
    if freqs[0] == freqs[1] or freqs[-1] == freqs[-2]:
        raise ValueError("The profile cannot start or end with a sudden step.")


def level_at(freqs, levels, freq):
    """Level at one frequency. At a sudden step, the higher of the two."""
    here = [a for f, a in zip(freqs, levels) if f == freq]
    if here:
        return float(max(here))
    return float(np.exp(np.interp(np.log(freq), np.log(freqs), np.log(levels))))


def curve(freqs, levels, per_segment=60):
    """Points for drawing the profile, with sudden steps kept vertical."""
    f, a = [], []
    for i in range(len(freqs) - 1):
        n = 2 if freqs[i] == freqs[i + 1] else per_segment
        f.append(np.geomspace(freqs[i], freqs[i + 1], n))
        a.append(np.geomspace(levels[i], levels[i + 1], n))
    return np.concatenate(f), np.concatenate(a)
