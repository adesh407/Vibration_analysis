"""Rolling bearing defect frequencies and basic rating life (ISO 281 method)."""
import math

# Life factor for reliability above 90 % (ISO 281:2007)
RELIABILITY = {90: 1.0, 95: 0.64, 96: 0.55, 97: 0.47, 98: 0.37, 99: 0.25}
EXPONENT = {"Ball": 3.0, "Roller": 10 / 3}


def defect_frequencies(speed, count, ball, pitch, angle=0.0):
    """Frequencies in the unit of speed, the relative speed of the two rings.

    ball and pitch are diameters in the same unit, and angle is the contact angle in
    degrees. Assumes rolling without slip. The cage value applies to a rotating inner ring.
    """
    ratio = ball / pitch * math.cos(math.radians(angle))
    return {
        "Outer ring (BPFO)": count / 2 * speed * (1 - ratio),
        "Inner ring (BPFI)": count / 2 * speed * (1 + ratio),
        "Ball or roller spin (BSF)": pitch / (2 * ball) * speed * (1 - ratio**2),
        "Cage (FTF)": speed / 2 * (1 - ratio),
    }


def matches(peak, frequencies, harmonics=5, tolerance=0.03):
    """Causes whose harmonics lie within the tolerance of a measured peak, closest first."""
    found = []
    for name, f in frequencies.items():
        for n in range(1, harmonics + 1):
            error = peak / (n * f) - 1
            if abs(error) <= tolerance:
                found.append((name, n, n * f, error))
    return sorted(found, key=lambda m: abs(m[3]))


def equivalent_load(radial, axial, e, x, y):
    """Equivalent dynamic load from the catalogue factors e, X and Y."""
    if axial <= e * radial:
        return radial
    return max(radial, x * radial + y * axial)


def life_hours(rating, load, rpm, kind="Ball", reliability=90):
    """Rating life in hours. rating and load are in the same unit."""
    revolutions = RELIABILITY[reliability] * 1e6 * (rating / load) ** EXPONENT[kind]
    return revolutions / (60 * rpm)
