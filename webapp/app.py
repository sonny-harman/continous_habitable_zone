"""Habitable-zone plot portal: a small Flask app that renders hzplot figures on request.

The browser UI (static/) builds a query string from its sliders and drop-downs and loads /plot.png (or .svg);
this module validates that query, builds a PlotConfig and calls hzplot.make_figure, so the web plot is
exactly what hz_diagram.py draws. Run with `python webapp/app.py` or `gunicorn webapp.app:app`.
"""
from __future__ import annotations

import io
import os
import sys
import threading
from collections import OrderedDict
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from flask import Flask, Response, jsonify, request, send_from_directory

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))      # so `python webapp/app.py` finds hzplot

from hzplot import LIMITS, PlotConfig, load_planets, make_figure
from hzplot.archive import parse as parse_archive
from hzplot.plot import MARKER_SETS, PRESETS, parse_bands, parse_markers

HERE = Path(__file__).parent
ARCHIVE_CSV = HERE / "data" / "archive_wide.csv"       # wide archive pull; refresh with webapp/refresh_archive.py
MAX_BANDS, MAX_MARKERS, MAX_LABELLED = 8, 24, 60

app = Flask(__name__, static_folder=str(HERE / "static"), static_url_path="/static")

SET_NAMES = {
    "wolf-toon": "Wolf & Toon 2014/2015 (3-D, Sun)", "abe11": "Abe et al. 2011 (land/aqua, 3-D)",
    "vladilo": "Vladilo et al. 2013, 1 bar (EBM)", "vladilo-pressure": "Vladilo et al. 2013, 0.1 and 3 bar",
    "yang13": "Yang, Cowan & Abbot 2013 (tidally locked)", "kasting88": "Kasting 1988 (1-D)",
    "hart79": "Hart 1979 (continuously habitable)", "goldblatt13": "Goldblatt et al. 2013 (derived)",
    "way16": "Way et al. 2016 (early Venus, 3-D)", "wordsworth15": "Wordsworth et al. 2015 (early Mars flux)",
}

# name -> (default, lo, hi) for numeric parameters; the server clamps to these, the UI reads them from /api/options
RANGES = {
    "rmax": (1.6, 0.3, 4.0), "smin": (200.0, 40.0, 8000.0), "smax": (2000.0, 40.0, 8000.0),
    "tmin": (2500.0, 1500.0, 9000.0), "tmax": (6300.0, 3000.0, 12000.0),
    "xmin": (0.19, 0.01, 10.0), "xmax": (2.1, 0.05, 20.0),
    "ptre": (9.0, 3.0, 20.0), "extrap": (100.0, 0.0, 300.0),
    "w": (11.0, 6.0, 16.0), "h": (8.0, 4.5, 12.0), "dpi": (130.0, 60.0, 400.0),
}
FLAGS = {"archive": True, "invert": True, "log": True, "wm2": True, "spt": True, "stars": True, "sizelegend": True,
         "legend": False, "labels": True, "archive_labels": True, "dark": True}
DEFAULTS = {**{k: v[0] for k, v in RANGES.items()}, **FLAGS, "bands": ["optimistic", "conservative"], "markers": [],
            "solar": ["Venus", "Earth", "Mars"], "exclude": "GJ 3323 c", "title": "", "format": "png"}


class BadRequest(ValueError):
    pass


def _num(args, name):
    default, lo, hi = RANGES[name]
    if name not in args:
        return default
    try:
        v = float(args[name])
    except ValueError:
        raise BadRequest(f"{name} must be a number")
    if v != v:
        raise BadRequest(f"{name} must be a number")
    return min(max(v, lo), hi)


def _flag(args, name):
    if name not in args:
        return FLAGS[name]
    return args[name].lower() in ("1", "true", "on", "yes")


def _list(args, name):
    return [v.strip() for v in args.getlist(name) if v.strip()] if name in args else None


def parse_request(args):
    """Validate a query string into (cache key, PlotConfig kwargs, notes). Raises BadRequest."""
    p = {k: _num(args, k) for k in RANGES}
    p.update({k: _flag(args, k) for k in FLAGS})
    if p["tmax"] - p["tmin"] < 300:
        raise BadRequest("tmax must exceed tmin by at least 300 K")
    if p["xmax"] / p["xmin"] < 1.2:
        raise BadRequest("xmax must exceed xmin by at least 20%")
    if p["smax"] <= p["smin"]:
        raise BadRequest("smax must exceed smin")
    bands = _list(args, "bands")
    p["bands"] = DEFAULTS["bands"] if bands is None else bands
    markers = _list(args, "markers")
    p["markers"] = [] if markers is None else markers
    if len(p["bands"]) > MAX_BANDS:
        raise BadRequest(f"at most {MAX_BANDS} bands")
    if len(p["markers"]) > MAX_MARKERS:
        raise BadRequest(f"at most {MAX_MARKERS} markers")
    for b in p["bands"]:
        if len(b) > 200:
            raise BadRequest("band spec too long")
    solar = _list(args, "solar")
    known = {pl.name for pl in load_planets(groups=["Solar System"])}
    p["solar"] = sorted(known) if solar is None else solar
    bad = [s for s in p["solar"] if s not in known]
    if bad:
        raise BadRequest(f"unknown Solar System planet(s): {', '.join(bad)}")
    p["exclude"] = args.get("exclude", DEFAULTS["exclude"])[:300]
    p["title"] = args.get("title", "")[:120]
    fmt = args.get("format", "png")
    if fmt not in ("png", "svg"):
        raise BadRequest("format must be png or svg")
    p["format"] = fmt
    return p


_archive_cache = {}


def archive_planets():
    """All archive planets in the wide CSV (parsed once, re-read if the file changes)."""
    mtime = ARCHIVE_CSV.stat().st_mtime if ARCHIVE_CSV.exists() else None
    if _archive_cache.get("mtime") != mtime:
        _archive_cache["planets"] = parse_archive(ARCHIVE_CSV.read_text()) if mtime else []
        _archive_cache["mtime"] = mtime
    return _archive_cache["planets"]


def build_config(p):
    """PlotConfig for validated params; returns (cfg, notes, n_planets)."""
    from hzplot.limits import S_EARTH
    notes = []
    try:
        bands = parse_bands(p["bands"]) if p["bands"] else []
        markers = parse_markers(p["markers"])
    except (KeyError, ValueError, SystemExit) as e:
        raise BadRequest(str(e.args[0]) if e.args else str(e))
    planets = load_planets(names=p["solar"], groups=["Solar System"])
    if p["archive"]:
        excl = {s.strip() for s in p["exclude"].split(",") if s.strip()}
        planets += [a for a in archive_planets()
                    if a.radius < p["rmax"] and p["smin"] <= a.flux * S_EARTH <= p["smax"] and a.name not in excl]
    # planets outside the plotted window cost label-placement time and are invisible anyway
    pad_x, pad_t = 1.15, 150.0
    planets = [a for a in planets if p["xmin"] / pad_x <= a.flux <= p["xmax"] * pad_x
               and p["tmin"] - pad_t <= a.teff <= p["tmax"] + pad_t]
    label_archive = p["archive_labels"]
    n_archive = sum(a.group == "Archive" for a in planets)
    if p["labels"] and label_archive and len(planets) > MAX_LABELLED:
        label_archive = False
        notes.append(f"{n_archive} archive planets in view: labels are off above {MAX_LABELLED} planets "
                     "(narrow the radius or flux cuts to label them)")
    cfg = PlotConfig(
        bands=bands, planets=planets, markers=markers, teff_range=(p["tmin"], p["tmax"]),
        flux_range=(p["xmin"], p["xmax"]), invert_x=p["invert"], log_x=p["log"], show_labels=p["labels"],
        label_archive=label_archive, show_legend=p["legend"] and bool(bands), show_stars=p["stars"],
        show_size_legend=p["sizelegend"], show_wm2_axis=p["wm2"], secondary_axis="spt" if p["spt"] else None,
        pt_per_rearth=p["ptre"], extrapolate_K=p["extrap"], title=p["title"], figsize=(p["w"], p["h"]),
        dark=p["dark"])
    return cfg, notes, len(planets)


_lock = threading.Lock()            # pyplot is not thread-safe: one render at a time per worker
_cache: "OrderedDict[tuple, tuple]" = OrderedDict()
CACHE_SIZE = 64


def render(p):
    key = tuple(sorted((k, tuple(v) if isinstance(v, list) else v) for k, v in p.items()))
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
        cfg, notes, n = build_config(p)
        try:
            fig, _ = make_figure(cfg)
        except (KeyError, ValueError) as e:
            raise BadRequest(str(e.args[0]) if e.args else str(e))
        try:
            buf = io.BytesIO()
            fig.savefig(buf, format=p["format"], dpi=p["dpi"])
        finally:
            plt.close(fig)
        out = (buf.getvalue(), notes, n)
        _cache[key] = out
        while len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
        return out


@app.after_request
def _headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' blob: data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    resp.headers["Access-Control-Expose-Headers"] = "X-HZ-Notes, X-HZ-Planets"
    return resp


@app.errorhandler(BadRequest)
def _bad(e):
    return jsonify(error=str(e)), 400


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/healthz")
def healthz():
    return "ok"


@app.get("/plot.<fmt>")
def plot(fmt):
    if fmt not in ("png", "svg"):
        return jsonify(error="not found"), 404
    args = request.args.copy()
    args["format"] = fmt
    p = parse_request(args)
    data, notes, n = render(p)
    resp = Response(data, mimetype="image/png" if fmt == "png" else "image/svg+xml")
    resp.headers["X-HZ-Notes"] = "; ".join(notes).encode("ascii", "replace").decode()
    resp.headers["X-HZ-Planets"] = str(n)
    if request.args.get("download"):
        resp.headers["Content-Disposition"] = f'attachment; filename="habitable_zone.{fmt}"'
    resp.headers["Cache-Control"] = "public, max-age=300"
    return resp


@app.get("/api/options")
def options():
    limits = [{"key": k, "label": l.label, "group": l.group, "kind": l.kind, "single": l.kind == "fixed",
               "teff_range": list(l.teff_range), "citation": l.citation, "doi": l.doi, "note": l.note}
              for k, l in LIMITS.items()]
    presets = [{"key": k, "label": b.label, "group": LIMITS[b.inner].group} for k, b in PRESETS.items()]
    sets = [{"key": k, "label": SET_NAMES.get(k, k), "limits": v} for k, v in MARKER_SETS.items()]
    arc = archive_planets()
    return jsonify(
        defaults=DEFAULTS, ranges={k: list(v[1:]) for k, v in RANGES.items()}, limits=limits, presets=presets,
        marker_sets=sets, solar=[pl.name for pl in load_planets(groups=["Solar System"])],
        archive={"count": len(arc), "retrieved": date.fromtimestamp(ARCHIVE_CSV.stat().st_mtime).isoformat()
                 if ARCHIVE_CSV.exists() else None, "max_labelled": MAX_LABELLED})


if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8000")), debug=False, threaded=True)
