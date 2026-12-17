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
        "radius": np.array([float(r["radius_Rsun"]) for r in rows]),
    }


def star_from_teff(teff, table=None):
    """Return (L/Lsun, M/Msun) for main-sequence stars of the given Teff(s)."""
    t = table or main_sequence()
    teff = np.asarray(teff, dtype=float)
    x = np.clip(teff, t["teff"][0], t["teff"][-1])   # clamp outside the table
    lum = 10 ** PchipInterpolator(t["teff"], np.log10(t["lum"]))(x)
    mass = PchipInterpolator(t["teff"], t["mass"])(x)
    return lum, mass


def _g(lam, mu, s1, s2):
    return np.exp(-0.5 * ((lam - mu) / np.where(lam < mu, s1, s2)) ** 2)


def teff_to_rgb(teff):
    """Apparent colour (sRGB, 0-1) of a blackbody of temperature `teff` (K), as seen by the eye.

    Planck spectrum x CIE 1931 colour-matching functions (Wyman et al. 2013 analytic fit)
    -> XYZ -> linear sRGB; out-of-gamut values are desaturated toward white, then the colour is
    scaled to max channel = 1 (brightness is not encoded) and gamma-encoded.
    """
    lam = np.linspace(380.0, 780.0, 401)                      # nm
    l = lam * 1e-9
    planck = 1.0 / (l**5 * (np.exp(1.4387769e-2 / (l * float(teff))) - 1.0))
    xb = 1.056 * _g(lam, 599.8, 37.9, 31.0) + 0.362 * _g(lam, 442.0, 16.0, 26.7) - 0.065 * _g(lam, 501.1, 20.4, 26.2)
    yb = 0.821 * _g(lam, 568.8, 46.9, 40.5) + 0.286 * _g(lam, 530.9, 16.3, 31.1)
    zb = 1.217 * _g(lam, 437.0, 11.8, 36.0) + 0.681 * _g(lam, 459.0, 26.0, 13.8)
    X, Y, Z = (np.trapezoid(planck * f, lam) for f in (xb, yb, zb))
    rgb = np.array([[3.2406, -1.5372, -0.4986],
                    [-0.9689, 1.8758, 0.0415],
                    [0.0557, -0.2040, 1.0570]]) @ np.array([X, Y, Z])
    rgb = rgb - min(rgb.min(), 0.0)                           # desaturate into gamut
    rgb = rgb / rgb.max()
    enc = np.where(rgb <= 0.0031308, 12.92 * rgb, 1.055 * rgb ** (1 / 2.4) - 0.055)
    return tuple(float(c) for c in np.clip(enc, 0, 1))


def teff_to_xy(teff):
    """CIE 1931 chromaticity of a blackbody (for checking against tabulated Planckian locus)."""
    lam = np.linspace(380.0, 780.0, 401); l = lam * 1e-9
    planck = 1.0 / (l**5 * (np.exp(1.4387769e-2 / (l * float(teff))) - 1.0))
    xb = 1.056 * _g(lam, 599.8, 37.9, 31.0) + 0.362 * _g(lam, 442.0, 16.0, 26.7) - 0.065 * _g(lam, 501.1, 20.4, 26.2)
    yb = 0.821 * _g(lam, 568.8, 46.9, 40.5) + 0.286 * _g(lam, 530.9, 16.3, 31.1)
    zb = 1.217 * _g(lam, 437.0, 11.8, 36.0) + 0.681 * _g(lam, 459.0, 26.0, 13.8)
    X, Y, Z = (np.trapezoid(planck * f, lam) for f in (xb, yb, zb))
    return X / (X + Y + Z), Y / (X + Y + Z)
