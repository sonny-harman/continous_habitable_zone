#!/usr/bin/env python3
"""CLI:  python hz_diagram.py -o hz.png [--no-labels] [--lines] [--dark] [--bands conservative optimistic]
        [--groups "Solar System" Exoplanet] [--xmin 150 --xmax 12000 (W/m^2)] [--no-invert] [--linear]"""
import argparse
import matplotlib
matplotlib.use("Agg")
from hzplot import PlotConfig, make_figure, load_planets
from hzplot.plot import CONSERVATIVE, OPTIMISTIC

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("-o", "--out", default="hz_diagram.png")
ap.add_argument("--bands", nargs="+", default=["optimistic", "conservative"],
                choices=["optimistic", "conservative"])
ap.add_argument("--groups", nargs="+", default=None)
ap.add_argument("--planets", nargs="+", default=None, help="planet names to include")
ap.add_argument("--no-labels", action="store_true")
ap.add_argument("--lines", action="store_true", help="draw each limit as a line")
ap.add_argument("--linear", action="store_true")
ap.add_argument("--dark", action="store_true")
ap.add_argument("--xmin", type=float, default=150.0)
ap.add_argument("--xmax", type=float, default=12000.0)
ap.add_argument("--no-invert", action="store_true", help="high flux on the right")
ap.add_argument("--dpi", type=int, default=200)
a = ap.parse_args()

cfg = PlotConfig(bands=[{"optimistic": OPTIMISTIC, "conservative": CONSERVATIVE}[b] for b in a.bands],
                 planets=load_planets(names=a.planets, groups=a.groups),
                 show_labels=not a.no_labels, show_limit_lines=a.lines,
                 log_x=not a.linear, flux_range=(a.xmin, a.xmax), invert_x=not a.no_invert, dark=a.dark)
fig, _ = make_figure(cfg)
fig.savefig(a.out, dpi=a.dpi)
print("wrote", a.out)
