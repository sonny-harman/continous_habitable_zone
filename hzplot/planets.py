from __future__ import annotations
import csv
from dataclasses import dataclass
from pathlib import Path

_CSV = Path(__file__).parent / "data" / "planets.csv"


@dataclass
class Planet:
    name: str
    group: str
    host: str
    teff: float
    lum: float
    a: float
    insol: float | None = None      # S/S_earth, if known directly (e.g. from the archive)
    radius: float | None = None     # Earth radii

    @property
    def flux(self):
        return self.insol if self.insol is not None else self.lum / self.a ** 2


def load_planets(path=_CSV, names=None, groups=None):
    """Load planets from CSV; optionally filter by name list / group list."""
    with open(path) as f:
        rows = csv.DictReader(r for r in f if not r.startswith("#"))
        out = [Planet(r["name"], r["group"], r["host"], float(r["teff_K"]),
                      float(r["lum_Lsun"]), float(r["a_AU"]), radius=float(r["rade_Re"])) for r in rows]
    if names is not None:
        out = [p for p in out if p.name in names]
    if groups is not None:
        out = [p for p in out if p.group in groups]
    return out
