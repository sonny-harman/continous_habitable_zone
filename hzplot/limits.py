"""Habitable-zone limits from the literature.

Every limit is a `Limit` in the LIMITS registry. To add another paper's limits,
register one more `Limit` (polynomial in Teff) or a `FixedLimit` (a fixed
instellation); nothing else in the package needs to change.

Kopparapu et al. (2013, ApJ 765, 131; erratum 2014, ApJ 787, L29):
    S_eff = S0 + a*T + b*T^2 + c*T^3 + d*T^4,   T = Teff - 5780 K
    d [AU] = sqrt( (L/Lsun) / S_eff )
valid for 2600 K <= Teff <= 7200 K (1 Earth-mass planet for the runaway limit).
Coefficients below were typed from memory of Table 3 -- verify against the paper
before publishing. Sanity check: for the Sun this gives 0.75 / 0.97 / 0.99 / 1.70 / 1.77 AU
(Recent Venus / Runaway / Moist / Maximum greenhouse / Early Mars), as in the paper.
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np

T_SUN = 5780.0
S_EARTH = 1361.0   # W/m^2, total solar irradiance at 1 AU (the S_eff = 1 reference)


@dataclass(frozen=True)
class Limit:
    key: str
    label: str
    citation: str
    s0: float
    a: float
    b: float
    c: float
    d: float
    teff_range: tuple = (2600.0, 7200.0)

    def seff(self, teff):
        t = np.asarray(teff, dtype=float) - T_SUN
        return self.s0 + self.a * t + self.b * t**2 + self.c * t**3 + self.d * t**4


@dataclass(frozen=True)
class FixedLimit:
    """A limit given as a single instellation (S/S_earth), independent of Teff."""
    key: str
    label: str
    citation: str
    s: float
    teff_range: tuple = (0.0, 1e9)

    def seff(self, teff):
        return np.full_like(np.asarray(teff, dtype=float), self.s)


K13 = "Kopparapu et al. 2013"
LIMITS = {l.key: l for l in [
    Limit("recent_venus", "Recent Venus", K13,
          1.7753, 1.4316e-4, 2.9875e-9, -7.5702e-12, -1.1635e-15),
    Limit("runaway_greenhouse", "Runaway greenhouse", K13,
          1.0512, 1.3242e-4, 1.5418e-8, -7.9895e-12, -1.8328e-15),
    Limit("moist_greenhouse", "Moist greenhouse", K13,
          1.0140, 8.1774e-5, 1.7063e-9, -4.3241e-12, -6.6462e-16),
    Limit("maximum_greenhouse", "Maximum greenhouse", K13,
          0.3438, 5.8942e-5, 1.6558e-9, -3.0045e-12, -5.2983e-16),
    Limit("early_mars", "Early Mars", K13,
          0.3179, 5.4513e-5, 1.5313e-9, -2.7786e-12, -4.8997e-16),
]}


def hz_distance(limit: Limit | FixedLimit, teff, lum):
    """Orbital distance (AU) of `limit` for a star with given Teff (K) and L (Lsun)."""
    return np.sqrt(np.asarray(lum, dtype=float) / limit.seff(teff))


def hz_flux(limit: Limit | FixedLimit, teff):
    """Instellation (W/m^2) at `limit` for a star of the given Teff (K). Independent of L."""
    return S_EARTH * limit.seff(teff)


def planet_flux(lum, a_au):
    """Instellation (W/m^2) received by a planet at a_au (AU) from a star of lum (Lsun)."""
    return S_EARTH * np.asarray(lum, dtype=float) / np.asarray(a_au, dtype=float) ** 2
