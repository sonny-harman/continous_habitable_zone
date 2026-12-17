"""Refresh webapp/data/archive_wide.csv from the NASA Exoplanet Archive (pscomppars).

The portal filters this file by radius and instellation per request, so it is pulled with wide cuts
(R < 4 Earth radii, 40-8000 W/m^2). Run from the repository root:  python webapp/refresh_archive.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hzplot.archive import build_query, fetch_csv, parse

OUT = Path(__file__).parent / "data" / "archive_wide.csv"
text = fetch_csv(build_query(4.0, 40.0, 8000.0))
planets = parse(text)
if len(planets) < 50:                      # an error page or an empty result must not overwrite good data
    raise SystemExit(f"only {len(planets)} planets returned; keeping the existing {OUT}")
OUT.write_text(text)
print(f"wrote {OUT} ({len(planets)} planets)")
