"""Habitable-zone limits from the literature, loaded from data/limits.json.

To add a paper's limits, add entries to limits.json -- no code changes needed. Kinds:
  polynomial : S_eff = s0 + a*T + b*T^2 + c*T^3 + d*T^4, T = Teff - 5780 K   (Kopparapu-style)
  table      : S_eff given at (teff, s) points, interpolated (PCHIP) between them
  fixed      : one S_eff for every star
  distance_powerlaw : Zsom et al. 2013 form d[AU] = d0 * L^s, with L(Teff) from the package's main-sequence
               table (hzplot/data/main_sequence.csv), so S_eff = L^(1-2s) / d0^2
  distance_quadratic : Selsis et al. 2007 form l[AU] = l0 - a*T - b*T^2 (T = Teff - t_ref) for L = 1 Lsun,
               converted to S_eff = 1 / l^2
A paper's S_eff may be normalised to a different solar constant (`norm_wm2`, e.g. 1360 W/m^2 for
Yang et al. 2014); it is rescaled to S_EARTH on use.
S_eff is in units of Earth's insolation (1366 W/m^2). Each entry has a validity `teff_range`, a
`group` (for drop-downs), a citation/DOI, and optionally a `check` (the distance in AU the paper
quotes for the Sun) that tests/test_limits.py verifies.

Kopparapu et al. (2013, ApJ 765, 131) and (2014, ApJL 787, L29):
    d [AU] = sqrt( (L/Lsun) / S_eff )
"""
from __future__ import annotations
import json
from dataclasses import dataclass, field
from pathlib import Path
import numpy as np

T_SUN = 5780.0
S_EARTH = 1366.0   # W/m^2, Earth's insolation: the S_eff = 1 reference / normalisation
_JSON = Path(__file__).parent / "data" / "limits.json"


@dataclass(frozen=True)
class Limit:
    key: str
    label: str
    group: str
    citation: str
    kind: str
    teff_range: tuple = (2600.0, 7200.0)
    doi: str = ""
    coeffs: dict = field(default_factory=dict, hash=False, compare=False)
    points: tuple = ()                    # for kind == "table": ((teff, s), ...)
    s: float = 1.0                        # for kind == "fixed"
    mass_earth: float | None = None       # planet mass the limit was computed for, if specified
    check: dict | None = None
    note: str = ""
    marker_teff: float = 0.0           # Teff row for --markers; 0 -> the Sun (PlotConfig.marker_teff)
    marker_label: str = ""             # short text when drawn as a single-value marker (--markers)
    norm_wm2: float = 1366.0              # flux unit the paper's S_eff is expressed in (W/m^2)

    def seff(self, teff):
        """S_eff in units of Earth's insolation (S_EARTH), whatever unit the paper used."""
        return self._seff_paper(teff) * (self.norm_wm2 / S_EARTH)

    def _seff_paper(self, teff):
        teff = np.asarray(teff, dtype=float)
        if self.kind == "polynomial":
            t = teff - T_SUN
            c = self.coeffs
            return c["s0"] + c["a"] * t + c["b"] * t**2 + c["c"] * t**3 + c["d"] * t**4
        if self.kind == "distance_powerlaw":
            from .stars import star_from_teff          # lazy import: stars.py has no dependency on limits
            c = self.coeffs
            lum, _ = star_from_teff(teff)
            return np.asarray(lum) ** (1.0 - 2.0 * c["s"]) / c["d0"] ** 2
        if self.kind == "distance_quadratic":
            c = self.coeffs
            t = teff - c.get("t_ref", 5700.0)
            return 1.0 / (c["l0"] - c["a"] * t - c["b"] * t**2) ** 2
        if self.kind == "table":
            from scipy.interpolate import PchipInterpolator
            x, y = zip(*self.points)
            return PchipInterpolator(x, y)(np.clip(teff, x[0], x[-1]))
        if self.kind == "fixed":
            return np.full_like(teff, self.s)
        raise ValueError(f"unknown limit kind {self.kind!r}")


def load_limits(path=_JSON):
    out = {}
    for e in json.load(open(path))["limits"]:
        e = dict(e)
        e["teff_range"] = tuple(e.get("teff_range", (2600.0, 7200.0)))
        e["points"] = tuple(map(tuple, e.get("points", ())))
        if e["key"] in out:
            raise ValueError(f"duplicate limit key {e['key']}")
        out[e["key"]] = Limit(**e)
    return out


LIMITS = load_limits()


def hz_distance(limit: Limit, teff, lum):
    """Orbital distance (AU) of `limit` for a star with given Teff (K) and L (Lsun)."""
    return np.sqrt(np.asarray(lum, dtype=float) / limit.seff(teff))


def hz_flux(limit: Limit, teff):
    """Instellation at `limit` in Earth units (S/S_earth). Independent of stellar L."""
    return limit.seff(teff)


def planet_flux(lum, a_au):
    """Instellation in Earth units received at a_au (AU) from a star of lum (Lsun)."""
    return np.asarray(lum, dtype=float) / np.asarray(a_au, dtype=float) ** 2
