"""Query the NASA Exoplanet Archive (TAP service) for potentially-habitable-zone-ish planets.

Uses the `pscomppars` table (one row per planet, best-available parameters).
`pl_insol` is the archive's instellation in Earth units, so W/m^2 = pl_insol * S_EARTH (1366).
"""
from __future__ import annotations
import csv, io, urllib.parse, urllib.request
from pathlib import Path

from .limits import S_EARTH
from .planets import Planet

TAP_URL = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
COLUMNS = "pl_name,hostname,st_teff,pl_rade,pl_insol,pl_orbsmax,disc_year"


def build_query(max_radius=1.6, min_wm2=200.0, max_wm2=2000.0):
    return (f"select {COLUMNS} from pscomppars "
            f"where pl_rade < {max_radius} "
            f"and pl_insol between {min_wm2 / S_EARTH:.6f} and {max_wm2 / S_EARTH:.6f} "
            f"and st_teff is not null order by pl_insol")


def fetch_csv(query, url=TAP_URL, timeout=60):
    qs = urllib.parse.urlencode({"query": query, "format": "csv"})
    with urllib.request.urlopen(f"{url}?{qs}", timeout=timeout) as r:
        return r.read().decode("utf-8")


def parse(csv_text, group="Archive"):
    out = []
    for r in csv.DictReader(io.StringIO(csv_text)):
        try:
            out.append(Planet(r["pl_name"], group, r["hostname"], float(r["st_teff"]),
                              float("nan"), float(r["pl_orbsmax"] or "nan"),
                              insol=float(r["pl_insol"]), radius=float(r["pl_rade"])))
        except (ValueError, KeyError):
            continue            # skip rows with missing numbers
    return out


def query_planets(max_radius=1.6, min_wm2=200.0, max_wm2=2000.0, cache: str | Path | None = None,
                  refresh=True):
    """Return Planets from the archive. If `cache` is given the raw CSV is saved there, and used
    instead of the network when refresh=False or when the request fails."""
    cache = Path(cache) if cache else None
    text = None
    if refresh or not (cache and cache.exists()):
        try:
            text = fetch_csv(build_query(max_radius, min_wm2, max_wm2))
            if cache:
                cache.write_text(text)
        except OSError as e:
            if not (cache and cache.exists()):
                raise
            print(f"archive unreachable ({e}); using cache {cache}")
    if text is None:
        text = cache.read_text()
    return parse(text)
