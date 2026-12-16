"""Habitable-zone diagram: stellar Teff vs orbital distance, HZ bands, planets."""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np
import matplotlib.pyplot as plt

from .limits import LIMITS, hz_flux, S_EARTH
from .planets import Planet, load_planets


@dataclass
class Band:
    inner: str            # key in LIMITS
    outer: str
    label: str
    color: str = "tab:blue"
    alpha: float = 0.35


CONSERVATIVE = Band("runaway_greenhouse", "maximum_greenhouse", "Conservative HZ", "#1f5fa8", 0.65)
OPTIMISTIC = Band("recent_venus", "early_mars", "Optimistic HZ", "#8ec3ee", 0.55)


@dataclass
class PlotConfig:
    bands: list = field(default_factory=lambda: [OPTIMISTIC, CONSERVATIVE])
    planets: list | None = None            # None -> load_planets() defaults
    teff_range: tuple = (2400.0, 7200.0)
    flux_range: tuple = (0.1, 2.5)         # S/S_earth (Earth = 1366 W/m^2)
    invert_x: bool = True                  # high flux on the left (distance grows to the right)
    log_x: bool = True
    show_labels: bool = True
    show_legend: bool = False
    label_archive: bool = False            # label archive planets by name
    show_wm2_axis: bool = True             # secondary top axis in W/m^2
    show_limit_lines: bool = False
    secondary_axis: str = "spt"            # "spt" | "mass" | None
    title: str = ""
    figsize: tuple = (9, 6.5)
    dark: bool = False


def _planet_style(group):
    return {"Solar System": dict(marker="o", color="#1f77b4"),
            "Exoplanet": dict(marker="D", color="#d62728"),
            "Archive": dict(marker="D", color="#d62728", s=28)}.get(group, dict(marker="s", color="k"))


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

    for band in cfg.bands:
        lo, hi = LIMITS[band.inner], LIMITS[band.outer]
        ax.fill_betweenx(teff, hz_flux(lo, teff), hz_flux(hi, teff),
                         color=band.color, alpha=band.alpha, lw=0,
                         label=f"{band.label} ({lo.label} – {hi.label})")
        if cfg.show_limit_lines:
            for lim in (lo, hi):
                ax.plot(hz_flux(lim, teff), teff, color=band.color, lw=0.8)

    planets = cfg.planets if cfg.planets is not None else load_planets()
    seen = set()
    for p in planets:
        st = _planet_style(p.group)
        ax.scatter(p.flux, p.teff, zorder=5, edgecolor="k", linewidth=0.5,
                   label=None if p.group in seen else p.group, **{"s": 45, **st})
        seen.add(p.group)
    if cfg.show_labels:
        if not cfg.label_archive:
            planets = [p for p in planets if p.group != "Archive"]
        # one label per host star (e.g. "TRAPPIST-1 e,f,g"); Solar System planets labelled singly
        hosts = {}
        for p in planets:
            hosts.setdefault(p.host if p.group != "Solar System" else p.name, []).append(p)
        for key, ps in hosts.items():
            first = ps[0]
            text = first.name
            if len(ps) > 1:
                text = f"{first.host} " + ",".join(q.name.removeprefix(first.host).strip() for q in ps)
            ax.annotate(text, (max(q.flux for q in ps), first.teff), xytext=(6, 5), textcoords="offset points",
                        fontsize=7, zorder=6)

    ax.set_xscale("log" if cfg.log_x else "linear")
    ax.set_xlim(*cfg.flux_range[::-1] if cfg.invert_x else cfg.flux_range)
    ax.set_ylim(*cfg.teff_range)
    if cfg.log_x:
        from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator
        lo, hi = cfg.flux_range
        ticks = [t for t in (0.1, 0.2, 0.3, 0.5, 0.7, 1, 1.5, 2, 3, 5, 10) if lo <= t <= hi]
        ax.xaxis.set_major_locator(FixedLocator(ticks))
        ax.xaxis.set_major_formatter(FixedFormatter([f"{t:,}" for t in ticks]))
        ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xlabel("Instellation (S/S$_\\oplus$, Earth = 1366 W/m$^2$)")
    ax.set_ylabel("Stellar effective temperature (K)")
    ax.set_title(cfg.title)
    if cfg.show_legend:
        ax.legend(loc="upper left" if cfg.invert_x else "upper right", fontsize=8, framealpha=0.9)

    if cfg.show_wm2_axis:
        top = ax.secondary_xaxis("top", functions=(lambda x: x * S_EARTH, lambda x: x / S_EARTH))
        top.set_xlabel("Instellation (W/m$^2$)")
        if cfg.log_x:
            wt = [w for w in (200, 300, 500, 1000, 2000, 3000)
                  if cfg.flux_range[0] <= w / S_EARTH <= cfg.flux_range[1]]
            top.xaxis.set_major_locator(FixedLocator(wt))
            top.xaxis.set_major_formatter(FixedFormatter([f"{w:,}" for w in wt]))
            top.xaxis.set_minor_locator(NullLocator())
    if cfg.secondary_axis == "spt":
        from .stars import main_sequence
        t = main_sequence()
        sec = ax.secondary_yaxis("right")
        keep = [i for i, s in enumerate(t["spt"]) if s[0] in "FGKM" and
                cfg.teff_range[0] <= t["teff"][i] <= cfg.teff_range[1] and s[1] in "0258"]
        sec.set_yticks(t["teff"][keep]); sec.set_yticklabels([t["spt"][i] for i in keep])
        sec.set_ylabel("Spectral type (main sequence)")
    return fig, ax
