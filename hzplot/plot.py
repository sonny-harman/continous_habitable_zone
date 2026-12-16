"""Habitable-zone diagram: stellar Teff vs orbital distance, HZ bands, planets."""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np
import matplotlib.pyplot as plt

from .limits import LIMITS, hz_distance
from .stars import star_from_teff
from .planets import Planet, load_planets


@dataclass
class Band:
    inner: str            # key in LIMITS
    outer: str
    label: str
    color: str = "tab:green"
    alpha: float = 0.35


CONSERVATIVE = Band("runaway_greenhouse", "maximum_greenhouse", "Conservative HZ", "#2e8b57", 0.55)
OPTIMISTIC = Band("recent_venus", "early_mars", "Optimistic HZ", "#9bd39b", 0.45)


@dataclass
class PlotConfig:
    bands: list = field(default_factory=lambda: [OPTIMISTIC, CONSERVATIVE])
    planets: list | None = None            # None -> load_planets() defaults
    teff_range: tuple = (2400.0, 7200.0)
    dist_range: tuple = (0.01, 3.0)        # AU
    log_x: bool = True
    show_labels: bool = True
    show_limit_lines: bool = False
    secondary_axis: str = "spt"            # "spt" | "mass" | None
    title: str = "Habitable zone by stellar temperature"
    figsize: tuple = (9, 6.5)
    dark: bool = False


def _planet_style(group):
    return {"Solar System": dict(marker="o", color="#1f77b4"),
            "Exoplanet": dict(marker="D", color="#d62728")}.get(group, dict(marker="s", color="k"))


def make_figure(cfg: PlotConfig | None = None, ax=None):
    cfg = cfg or PlotConfig()
    if cfg.dark:
        plt.style.use("dark_background")
    if ax is None:
        fig, ax = plt.subplots(figsize=cfg.figsize, constrained_layout=True)
    else:
        fig = ax.figure
    # draw HZ bands only where the polynomial fits are valid (2600-7200 K)
    teff = np.linspace(max(cfg.teff_range[0], 2600.0), min(cfg.teff_range[1], 7200.0), 400)
    lum, mass = star_from_teff(teff)

    for band in cfg.bands:
        lo, hi = LIMITS[band.inner], LIMITS[band.outer]
        ax.fill_betweenx(teff, hz_distance(lo, teff, lum), hz_distance(hi, teff, lum),
                         color=band.color, alpha=band.alpha, lw=0,
                         label=f"{band.label} ({lo.label} – {hi.label})")
        if cfg.show_limit_lines:
            for lim in (lo, hi):
                ax.plot(hz_distance(lim, teff, lum), teff, color=band.color, lw=0.8)

    planets = cfg.planets if cfg.planets is not None else load_planets()
    seen = set()
    for p in planets:
        st = _planet_style(p.group)
        ax.scatter(p.a, p.teff, s=45, zorder=5, edgecolor="k", linewidth=0.5,
                   label=None if p.group in seen else p.group, **st)
        seen.add(p.group)
    if cfg.show_labels:
        # one label per host star (e.g. "TRAPPIST-1 e,f,g"); Solar System planets labelled singly
        hosts = {}
        for p in planets:
            hosts.setdefault(p.host if p.group != "Solar System" else p.name, []).append(p)
        for key, ps in hosts.items():
            first = ps[0]
            text = first.name
            if len(ps) > 1:
                text = f"{first.host} " + ",".join(q.name.removeprefix(first.host).strip() for q in ps)
            ax.annotate(text, (ps[-1].a, first.teff), xytext=(6, 5), textcoords="offset points",
                        fontsize=7, zorder=6)

    ax.set_xscale("log" if cfg.log_x else "linear")
    ax.set_xlim(*cfg.dist_range)
    ax.set_ylim(*cfg.teff_range)
    ax.set_xlabel("Orbital distance (AU)")
    ax.set_ylabel("Stellar effective temperature (K)")
    ax.set_title(cfg.title)
    ax.legend(loc="upper left", fontsize=8, framealpha=0.9)

    if cfg.secondary_axis == "spt":
        from .stars import main_sequence
        t = main_sequence()
        sec = ax.secondary_yaxis("right")
        keep = [i for i, s in enumerate(t["spt"]) if s[0] in "FGKM" and
                cfg.teff_range[0] <= t["teff"][i] <= cfg.teff_range[1] and s[1] in "0258"]
        sec.set_yticks(t["teff"][keep]); sec.set_yticklabels([t["spt"][i] for i in keep])
        sec.set_ylabel("Spectral type (main sequence)")
    return fig, ax
