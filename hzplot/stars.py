"""Main-sequence Teff -> luminosity/mass, by monotone (PCHIP) interpolation in log L of a CSV table."""
from __future__ import annotations
import csv
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator

_CSV = Path(__file__).parent / "data" / "main_sequence.csv"


def main_sequence(path=_CSV):
    with open(path) as f:
        rows = list(csv.DictReader(r for r in f if not r.startswith("#")))
    rows.sort(key=lambda r: float(r["teff_K"]))
    return {
        "spt": [r["spt"] for r in rows],
        "teff": np.array([float(r["teff_K"]) for r in rows]),
        "lum": np.array([float(r["lum_Lsun"]) for r in rows]),
        "mass": np.array([float(r["mass_Msun"]) for r in rows]),
    }


def star_from_teff(teff, table=None):
    """Return (L/Lsun, M/Msun) for main-sequence stars of the given Teff(s)."""
    t = table or main_sequence()
    teff = np.asarray(teff, dtype=float)
    x = np.clip(teff, t["teff"][0], t["teff"][-1])   # clamp outside the table
    lum = 10 ** PchipInterpolator(t["teff"], np.log10(t["lum"]))(x)
    mass = PchipInterpolator(t["teff"], t["mass"])(x)
    return lum, mass


def radius_from_lum_teff(lum, teff):
    """Stellar radius (Rsun) from L = 4 pi R^2 sigma T^4:  R = sqrt(L) / (T/5772 K)^2."""
    return np.sqrt(lum) / (np.asarray(teff, dtype=float) / 5772.0) ** 2


def teff_to_rgb(teff, saturation=2.2):
    """Approximate blackbody colour (sRGB, 0-1) for 1000-40000 K (Tanner Helland's fit)."""
    t = float(np.clip(teff, 1000, 40000)) / 100.0
    r = 255 if t <= 66 else 329.698727446 * (t - 60) ** -0.1332047592
    g = 99.4708025861 * np.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * (t - 60) ** -0.0755148492
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * np.log(t - 10) - 305.0447927307)
    rgb = tuple(float(np.clip(c, 0, 255)) / 255 for c in (r, g, b))
    import colorsys                      # boost saturation: raw blackbody colours look washed out on white
    h, sat, v = colorsys.rgb_to_hsv(*rgb)
    return colorsys.hsv_to_rgb(h, min(1.0, sat * saturation), v)
