#!/usr/bin/env python3
"""CLI:  python hz_diagram.py -o hz.png [--no-labels] [--lines] [--light] [--bands conservative optimistic]
        [--no-archive] [--no-archive-labels] [--offline] [--xmin 0.19 --xmax 2.1 (S/S_earth)] [--no-invert] [--linear]"""
import argparse
import matplotlib
matplotlib.use("Agg")
from hzplot import PlotConfig, make_figure, load_planets
from hzplot import LIMITS
from hzplot.plot import PRESETS, MARKER_SETS, parse_bands, parse_markers

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("-o", "--out", default="hz_diagram.png")
ap.add_argument("--bands", nargs="+", default=["optimistic", "conservative"], metavar="BAND",
                help="presets (%s) and/or custom inner_key:outer_key[:label]; later bands draw on top"
                     % ", ".join(PRESETS))
ap.add_argument("--list-limits", action="store_true", help="print available limit keys and exit")
ap.add_argument("--groups", nargs="+", default=None)
ap.add_argument("--planets", nargs="+", default=None, help="planet names to include")
ap.add_argument("--markers", nargs="+", default=[], metavar="M",
                help="single-value limits drawn as ticks on the Sun's row: a set (%s) and/or limit keys" % ", ".join(MARKER_SETS))
ap.add_argument("--no-labels", action="store_true")
ap.add_argument("--lines", action="store_true", help="draw each limit as a line")
ap.add_argument("--linear", action="store_true")
ap.add_argument("--light", action="store_true", help="light theme (default is dark)")
ap.add_argument("--xmin", type=float, default=0.19)
ap.add_argument("--xmax", type=float, default=2.1)
ap.add_argument("--no-invert", action="store_true", help="high flux on the right")
ap.add_argument("--no-archive", action="store_true", help="skip the Exoplanet Archive planets")
ap.add_argument("--no-archive-labels", action="store_true", help="do not label archive planets")
ap.add_argument("--pt-per-rearth", type=float, default=9.0, help="marker diameter (pt) per Earth radius")
ap.add_argument("--rmax", type=float, default=1.6, help="max radius, Earth radii")
ap.add_argument("--smin", type=float, default=200.0, help="min instellation, W/m^2")
ap.add_argument("--smax", type=float, default=2000.0, help="max instellation, W/m^2")
ap.add_argument("--archive-csv", default="examples/archive_planets.csv", help="where to save/read the result")
ap.add_argument("--offline", action="store_true", help="use --archive-csv instead of querying")
ap.add_argument("--exclude", nargs="*", default=["GJ 3323 c"], help="planet names to drop")
ap.add_argument("--no-stars", action="store_true", help="hide the example host stars")
ap.add_argument("--legend", action="store_true")
ap.add_argument("--dpi", type=int, default=200)
a = ap.parse_args()
if a.list_limits:
    for k, l in LIMITS.items():
        print(f"{k:34s} {l.group:24s} {l.label}")
    raise SystemExit

planets = load_planets(names=a.planets, groups=a.groups)
if not a.no_archive:
    from hzplot.archive import query_planets
    found = query_planets(a.rmax, a.smin, a.smax, cache=a.archive_csv, refresh=not a.offline)
    print(f"{len(found)} archive planets (R<{a.rmax} Re, {a.smin:g}-{a.smax:g} W/m^2); data in {a.archive_csv}")
    planets += found
planets = [p for p in planets if p.name not in a.exclude]
cfg = PlotConfig(bands=parse_bands(a.bands),
                 planets=planets, show_legend=a.legend, show_stars=not a.no_stars, label_archive=not a.no_archive_labels, pt_per_rearth=a.pt_per_rearth,
                 show_labels=not a.no_labels, show_limit_lines=a.lines, markers=parse_markers(a.markers),
                 log_x=not a.linear, flux_range=(a.xmin, a.xmax), invert_x=not a.no_invert, dark=not a.light)
fig, _ = make_figure(cfg)
fig.savefig(a.out, dpi=a.dpi)
print("wrote", a.out)
