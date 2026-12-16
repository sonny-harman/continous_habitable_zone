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
