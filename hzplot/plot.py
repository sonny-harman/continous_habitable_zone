"""Habitable-zone diagram: stellar Teff vs orbital distance, HZ bands, planets."""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.text import Text as _Text

from .limits import LIMITS, hz_flux, S_EARTH
from .stars import main_sequence, teff_to_rgb
from .planets import Planet, load_planets


@dataclass
class Band:
    inner: str            # key in LIMITS
    outer: str
    label: str
    color: str = "tab:blue"
    alpha: float = 0.35
    dark_color: str | None = None   # used instead of color/alpha when PlotConfig.dark
    dark_alpha: float | None = None


CONSERVATIVE = Band("k13_runaway_greenhouse", "k13_maximum_greenhouse", "Conservative HZ (Kopparapu+13)",
                    "#1f5fa8", 0.65, dark_color="#2f7be0", dark_alpha=0.85)
OPTIMISTIC = Band("k13_recent_venus", "k13_early_mars", "Optimistic HZ (Kopparapu+13)",
                  "#8ec3ee", 0.55, dark_color="#4fa8ff", dark_alpha=0.42)

# Named presets for the CLI / web drop-downs. Any (inner, outer) pair of LIMITS keys also works.
PRESETS = {
    "conservative": CONSERVATIVE,
    "optimistic": OPTIMISTIC,
    "moist": Band("k13_moist_greenhouse", "k13_maximum_greenhouse", "Moist-greenhouse HZ (Kopparapu+13)",
                  "#1f5fa8", 0.65, dark_color="#2f7be0", dark_alpha=0.85),
    "conservative-2014": Band("k14_runaway_greenhouse_1Me", "k14_maximum_greenhouse",
                              "Conservative HZ, 1 M⊕ (Kopparapu+14)", "#1f5fa8", 0.65,
                              dark_color="#2f7be0", dark_alpha=0.85),
    "optimistic-2014": Band("k14_recent_venus", "k14_early_mars", "Optimistic HZ (Kopparapu+14)",
                            "#8ec3ee", 0.55, dark_color="#4fa8ff", dark_alpha=0.42),
    "yang-rapid": Band("yang14_rapid_rotator", "k13_maximum_greenhouse", "Rapid rotator (Yang+14 inner, Kopparapu+13 outer)",
                       "#1f5fa8", 0.65, dark_color="#2f7be0", dark_alpha=0.85),
    "yang-slow": Band("yang14_slow_rotator", "k13_maximum_greenhouse", "Slow rotator (Yang+14 inner, Kopparapu+13 outer)",
                      "#1f5fa8", 0.65, dark_color="#2f7be0", dark_alpha=0.85),
    "k16-lowmet": Band("k16_sync_rotator_lowmet", "k13_maximum_greenhouse",
                       "Synchronous rotator, [Fe/H] = -0.5 (Kopparapu+16 inner, +13 outer)",
                       "#1f5fa8", 0.65, dark_color="#2f7be0", dark_alpha=0.85),
    "k16-highmet": Band("k16_sync_rotator_highmet", "k13_maximum_greenhouse",
                        "Synchronous rotator, [Fe/H] = +0.3 (Kopparapu+16 inner, +13 outer)",
                        "#1f5fa8", 0.65, dark_color="#2f7be0", dark_alpha=0.85),
}
_BLUE = dict(color="#1f5fa8", alpha=0.65, dark_color="#2f7be0", dark_alpha=0.85)
PRESETS["selsis-empirical"] = Band("selsis07_inner_recent_venus", "selsis07_outer_early_mars",
                                   "Empirical HZ (Selsis+07: recent Venus - early Mars)", **_BLUE)
PRESETS["selsis-cloudless"] = Band("selsis07_inner_runaway_0cloud", "selsis07_outer_0cloud",
                                   "Cloudless HZ (Selsis+07)", **_BLUE)
PRESETS["selsis-50cloud"] = Band("selsis07_inner_runaway_50cloud", "selsis07_outer_50cloud",
                                 "50% clouds HZ (Selsis+07)", **_BLUE)
for _f in (1, 5, 10, 20, 30, 50):
    PRESETS[f"r17-h2-{_f}"] = Band(f"r17_inner_h2_{_f}pct", f"r17_outer_h2_{_f}pct",
                                   f"Volcanic H2 HZ, {_f}% H2 (Ramirez & Kaltenegger 2017)", **_BLUE)
for _k, _n in (("10ppm", "10 ppm CH4"), ("1pct", "1% CH4"), ("0p1co2", "CH4/CO2 = 0.1")):
    PRESETS[f"r18-ch4-{_k}"] = Band("r18_leconte_inner", f"r18_outer_ch4_{_k}",
                                    f"Methane HZ, {_n} (Ramirez & Kaltenegger 2018)", **_BLUE)
PRESETS["r18-classical"] = Band("r18_leconte_inner", "r18_max_greenhouse",
                                "Classical HZ (Ramirez & Kaltenegger 2018, revised)", **_BLUE)
PRESETS["r18-empirical"] = Band("r18_recent_venus", "r18_early_mars",
                                "Empirical HZ (Ramirez & Kaltenegger 2018, revised)", **_BLUE)
for _a in ("0p2", "0p8"):
    PRESETS[f"zsom-dry-{_a}"] = Band(f"zsom13_dry_albedo{_a}", "k13_maximum_greenhouse",
                                     f"Dry-planet inner edge, albedo {_a.replace('p', '.')} (Zsom+13 inner, Kopparapu+13 outer)", **_BLUE)
PRESETS["leconte-3d"] = Band("leconte13_runaway_sun", "k13_maximum_greenhouse",
                             "3-D runaway greenhouse inner edge (Leconte+13, Sun only; Kopparapu+13 outer)", **_BLUE)
for _k, _lab, _in, _out in (
        ("kasting93", "Conservative HZ (Kasting+93: water loss - maximum greenhouse)", "water_loss", "maximum_greenhouse"),
        ("kasting93-runaway", "Runaway-greenhouse HZ (Kasting+93: runaway - maximum greenhouse)", "runaway_greenhouse", "maximum_greenhouse"),
        ("kasting93-optimistic", "Optimistic HZ (Kasting+93: recent Venus - early Mars)", "recent_venus", "early_mars")):
    PRESETS[_k] = Band("kasting93_" + _in, "kasting93_" + _out, _lab, **_BLUE)
_CYCLE = ["#2ec4b6", "#c77dff", "#ffb703", "#ff7096", "#9bde5a", "#ff8c42"]     # colours for custom/compared bands


def make_band(inner: str, outer: str, label: str | None = None, color: str | None = None, alpha=0.4):
    """Band between any two registered limits (keys in LIMITS)."""
    for k in (inner, outer):
        if k not in LIMITS:
            raise KeyError(f"unknown limit {k!r}; available: {', '.join(LIMITS)}")
    if LIMITS[inner].seff(5780.0) <= LIMITS[outer].seff(5780.0):
        raise ValueError(f"{inner!r} must be the inner (higher-flux) edge and {outer!r} the outer one")
    label = label or f"{LIMITS[inner].label} – {LIMITS[outer].label}"
    c = color or _CYCLE[0]
    return Band(inner, outer, label, c, alpha, dark_color=c, dark_alpha=alpha)


def parse_bands(specs):
    """Parse a list of band specs. Several bands -> each gets its own colour so they can be compared,
    except the nested conservative/optimistic pairs, which keep their blue shading."""
    from dataclasses import replace
    nested = [{"optimistic", "conservative"}, {"optimistic-2014", "conservative-2014"}]
    bands = [parse_band(sp, i) for i, sp in enumerate(specs)]
    if len(bands) > 1 and set(specs) not in nested:
        bands = [replace(b, color=_CYCLE[i % len(_CYCLE)], alpha=0.4, dark_color=_CYCLE[i % len(_CYCLE)],
                         dark_alpha=0.4) for i, b in enumerate(bands)]
    return bands


def parse_band(spec: str, index: int = 0) -> Band:
    """'optimistic' (preset) or 'inner_key:outer_key[:label]' (custom)."""
    if spec in PRESETS:
        return PRESETS[spec]
    parts = spec.split(":", 2)
    if len(parts) < 2:
        raise KeyError(f"unknown band {spec!r}; presets: {', '.join(PRESETS)}; or inner:outer")
    return make_band(parts[0], parts[1], parts[2] if len(parts) == 3 else None, _CYCLE[index % len(_CYCLE)])


@dataclass
class PlotConfig:
    bands: list = field(default_factory=lambda: [OPTIMISTIC, CONSERVATIVE])
    planets: list | None = None            # None -> load_planets() defaults
    teff_range: tuple = (2500.0, 6300.0)
    extrapolate_K: float = 100.0           # bands may extend this far beyond each limit's validity range
                                           # (lets Kopparapu's 2600 K edge reach TRAPPIST-1 at 2566 K)
    flux_range: tuple = (0.19, 2.1)         # S/S_earth (Earth = 1366 W/m^2)
    invert_x: bool = True                  # high flux on the left (distance grows to the right)
    log_x: bool = True
    show_labels: bool = True
    show_legend: bool = False              # band legend
    show_stars: bool = True                # example host stars drawn left of the y axis, to scale
    star_spts: tuple = ("G2V", "K5V", "M0V", "M3V", "M5V", "M7V")
    star_pt_per_rsun: float = 46.0         # circle diameter (pt) per solar radius
    show_size_legend: bool = True          # planet-radius key, upper right
    size_legend_radii: tuple = (0.5, 1.0, 1.5)   # Earth radii
    label_archive: bool = True             # label archive planets by name
    pt_per_rearth: float = 9.0             # marker diameter (pt) per Earth radius
    show_wm2_axis: bool = True             # secondary top axis in W/m^2
    show_limit_lines: bool = False
    markers: list = field(default_factory=list)   # limit keys drawn as single-value markers on the Sun's row
    marker_teff: float = 5780.0            # Teff of the row the markers sit on (the Sun)
    secondary_axis: str = "spt"            # "spt" | "mass" | None
    title: str = ""
    figsize: tuple = (11, 8)
    dark: bool = True                      # dark background, white text


MARKER_SETS = {
    "wolf-toon": ["wt15_human_310K_3d", "wt14_hottest_stable_3d", "wt15_water_loss_3d"],
    "vladilo": ["vladilo13_inner_1bar", "vladilo13_outer_1bar"],
    "vladilo-pressure": ["vladilo13_inner_0p1bar", "vladilo13_inner_3bar", "vladilo13_outer_0p1bar", "vladilo13_outer_3bar"],
    "yang13": ["yang13_hottest_stable_3400K", "yang13_hottest_stable_4500K"],
    "abe11": ["abe11_land_inner", "abe11_aqua_inner", "abe11_land_outer", "abe11_aqua_outer",
              "abe11_land_outer_hiobl", "abe11_aqua_outer_hiobl"],
    "kasting88": ["kasting88_water_loss", "kasting88_runaway"],
    "hart79": ["hart79_chz_inner", "hart79_chz_outer"],
    "goldblatt13": ["goldblatt13_cloudfree_runaway"],
    "way16": ["way16_slow_rotator_2p9Gya", "way16_slow_rotator_0p715Gya"],
    "wordsworth15": ["wordsworth15_early_mars_flux"],
}


def parse_markers(items):
    """Marker names -> limit keys: accepts a MARKER_SETS name or any key in LIMITS."""
    keys = []
    for it in items or []:
        for k in MARKER_SETS.get(it, [it]):
            if k not in LIMITS:
                raise SystemExit(f"unknown marker/limit {k!r}; sets: {', '.join(MARKER_SETS)}; limits: --list-limits")
            keys.append(k)
    return keys


BG = "#0a0a12"      # dark-theme background (also the example-star panel)


def _ext(lim, cfg):
    """How far past its validity range a limit may be drawn: polynomials only (tables would just clamp)."""
    return cfg.extrapolate_K if lim.kind == "polynomial" else 0.0


def _planet_style(group, dark=True):
    solar, exo = ("#7be07f", "#ff5a4f") if dark else ("#1f77b4", "#d62728")
    return {"Solar System": dict(color=solar), "Exoplanet": dict(color=exo),
            "Archive": dict(color=exo)}.get(group, dict(color="w" if dark else "k"))


def _rc(cfg):
    if not cfg.dark:
        return {}
    w = "white"
    return {"figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
            "text.color": w, "axes.labelcolor": w, "axes.edgecolor": w,
            "xtick.color": w, "ytick.color": w, "legend.facecolor": BG, "legend.edgecolor": "0.5"}


def make_figure(cfg: PlotConfig | None = None, ax=None):
    cfg = cfg or PlotConfig()
    with plt.rc_context(_rc(cfg)):      # theme applies to this figure only, no global side effects
        return _make_figure(cfg, ax)


def _make_figure(cfg, ax=None):
    if ax is None:
        fig = plt.figure(figsize=cfg.figsize, constrained_layout=True)
        if cfg.show_stars:
            gs = fig.add_gridspec(1, 2, width_ratios=[0.14, 1])
            ax_star = fig.add_subplot(gs[0])
            ax = fig.add_subplot(gs[1], sharey=ax_star)
        else:
            ax = fig.add_subplot(111)
    else:
        fig = ax.figure

    for band in cfg.bands:
        lo, hi = LIMITS[band.inner], LIMITS[band.outer]
        # draw only where both limits are valid (plus a small allowed extrapolation)
        t0 = max(cfg.teff_range[0], *(l.teff_range[0] - _ext(l, cfg) for l in (lo, hi)))
        t1 = min(cfg.teff_range[1], *(l.teff_range[1] + _ext(l, cfg) for l in (lo, hi)))
        if t1 <= t0:
            continue
        teff = np.linspace(t0, t1, 400)
        ax.fill_betweenx(teff, hz_flux(lo, teff), hz_flux(hi, teff),
                         color=(band.dark_color or band.color) if cfg.dark else band.color,
                         alpha=(band.dark_alpha or band.alpha) if cfg.dark else band.alpha, lw=0,
                         label=band.label)
        if cfg.show_limit_lines:
            for lim in (lo, hi):
                tl = np.linspace(max(t0, lim.teff_range[0] - _ext(lim, cfg)), min(t1, lim.teff_range[1] + _ext(lim, cfg)), 400)
                ax.plot(hz_flux(lim, tl), tl, color=band.dark_color or band.color if cfg.dark else band.color, lw=0.8)

    planets = cfg.planets if cfg.planets is not None else load_planets()
    for p in planets:
        st = _planet_style(p.group, cfg.dark)
        # marker diameter (points) is proportional to planet radius: cfg.pt_per_rearth per Earth radius
        d = cfg.pt_per_rearth * (p.radius if p.radius else 1.0)
        ax.scatter(p.flux, p.teff, s=d**2, marker="o", color=st["color"], zorder=5,
                   edgecolor=BG if cfg.dark else "k", linewidth=0.6)
    # single-value markers (Sun-only numbers etc.): a tick at the limit's flux on its Teff row (the Sun's by default).
    # Sun-row ticks get horizontal labels stacked below them, each on a vertical leader and running toward lower flux;
    # the leftmost tick takes the farthest row, so no leader crosses another label. Ticks on other rows (e.g. the
    # 3400 K star of Yang+13) get a short centred label above.
    mk_col = "#ffd166" if cfg.dark else "#8a5a00"
    mk = [(float(hz_flux(LIMITS[k], LIMITS[k].marker_teff or cfg.marker_teff)), LIMITS[k]) for k in cfg.markers]
    halo = [pe.withStroke(linewidth=2, foreground=BG)] if cfg.dark else None
    sun = sorted((m for m in mk if not m[1].marker_teff), key=lambda m: -m[0] if cfg.invert_x else m[0])   # leftmost first
    for n, (x, lim) in enumerate(sun):
        y = cfg.marker_teff
        ax.plot([x, x], [y - 110, y + 110], color=mk_col, lw=2.0, solid_capstyle="butt", zorder=6)
        if cfg.show_labels:
            row = y - 150 - 150 * (len(sun) - n)                        # leftmost (n = 0) is the farthest row
            t = ax.annotate("  " + (lim.marker_label or lim.label), xy=(x, y - 110), xytext=(x, row), textcoords="data",
                            ha="left" if cfg.invert_x else "right", va="center", fontsize=7, color=mk_col, zorder=7,
                            arrowprops=dict(arrowstyle="-", color=mk_col, lw=0.7, shrinkA=0, shrinkB=0, relpos=(0, 0.5)))
            if halo:
                t.set_path_effects(halo)
    for x, lim in (m for m in mk if m[1].marker_teff):
        y = lim.marker_teff
        ax.plot([x, x], [y - 110, y + 110], color=mk_col, lw=2.0, solid_capstyle="butt", zorder=6)
        if cfg.show_labels:
            t = ax.text(x, y + 150, lim.marker_label or lim.label, ha="center", va="bottom", fontsize=7, color=mk_col,
                        zorder=7, linespacing=1.1)
            if halo:
                t.set_path_effects(halo)
    pending = [p for p in planets if cfg.show_labels and (p.group != "Archive" or cfg.label_archive)]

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
    if cfg.show_stars and "ax_star" in locals():
        _draw_stars(ax_star, cfg)
    else:
        ax.set_ylabel("Stellar effective temperature (K)")
    ax.set_title(cfg.title)
    if cfg.show_legend:
        band_leg = ax.legend(loc="upper left" if cfg.invert_x else "upper right", fontsize=8, framealpha=0.9)
        ax.add_artist(band_leg)      # keep it when the planet-size legend is created next

    if cfg.show_size_legend:
        from matplotlib.lines import Line2D
        handles = [Line2D([], [], ls="", marker="o", color="0.7", markeredgecolor=BG if cfg.dark else "k", markeredgewidth=0.5,
                          markersize=cfg.pt_per_rearth * r, label=f"{r:g} R$_\\oplus$")
                   for r in cfg.size_legend_radii]
        leg = ax.legend(handles=handles, title="Planet radius", loc="upper right", fontsize=8,
                        title_fontsize=8, labelspacing=1.2, borderpad=1.0, framealpha=0.95)
        ax.add_artist(leg)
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
    _place_labels(fig, ax, planets, pending, cfg)
    return fig, ax


def _place_labels(fig, ax, planets, to_label, cfg):
    """Greedy label placement: for each planet try offsets at growing distance in 8 directions and
    take the first that overlaps no earlier label, no marker, and stays inside the axes."""
    import math
    from matplotlib.transforms import Bbox
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    dpi_scale = fig.dpi / 72.0
    pts = np.array([ax.transData.transform((p.flux, p.teff)) for p in planets])
    rad = [cfg.pt_per_rearth * (p.radius or 1.0) / 2 * dpi_scale for p in planets]
    marker_boxes = [Bbox.from_extents(x - r, y - r, x + r, y + r) for (x, y), r in zip(pts, rad)]
    axbox = ax.get_window_extent(rend)
    placed = []
    angles = [0, 180, 90, 270, 45, 135, 315, 225] + [a for a in range(15, 360, 15) if a % 45]
    # most crowded planets first, so they get the best spots
    crowd = {id(p): sum(np.hypot(*(np.array(ax.transData.transform((p.flux, p.teff))) - q)) < 60 * dpi_scale
                        for q in pts) for p in to_label}
    for p in sorted(to_label, key=lambda q: -crowd[id(q)]):
        x, y = ax.transData.transform((p.flux, p.teff))
        r0 = cfg.pt_per_rearth * (p.radius or 1.0) / 2
        t = ax.annotate(p.name, (p.flux, p.teff), fontsize=7, zorder=6, ha="center", va="center",
                        textcoords="offset points", xytext=(0, 0),
                        arrowprops=dict(arrowstyle="-", lw=0.5, color="0.7" if cfg.dark else "0.35", shrinkA=0, shrinkB=r0))
        if cfg.dark:                       # dark halo keeps white labels legible over the bands
            t.set_path_effects([pe.withStroke(linewidth=2, foreground=BG)])
        ext = _Text.get_window_extent(t, rend)       # size only (position-independent)
        w, h = ext.width * 1.04, ext.height * 1.12
        best = None
        for dist in [r0 + d for d in (6, 16, 28, 42, 60, 80, 105, 135, 170)]:
            for ang in angles:
                dx, dy = dist * math.cos(math.radians(ang)), dist * math.sin(math.radians(ang))
                # shift so the text edge (not its centre) sits at the chosen distance
                cx = (w / 2) * math.cos(math.radians(ang))
                cy = (h / 2) * math.sin(math.radians(ang))
                off = (dx + cx / dpi_scale, dy + cy / dpi_scale)
                ctr = (x + off[0] * dpi_scale, y + off[1] * dpi_scale)
                bb = Bbox.from_extents(ctr[0] - w / 2, ctr[1] - h / 2, ctr[0] + w / 2, ctr[1] + h / 2)
                t.xyann = off
                cost = sum(bb.overlaps(o) for o in placed + marker_boxes)
                if not (axbox.x0 <= bb.x0 and bb.x1 <= axbox.x1 and axbox.y0 <= bb.y0 and bb.y1 <= axbox.y1):
                    cost += 5
                if best is None or cost < best[0]:
                    best = (cost, t.xyann, bb)
                if cost == 0:
                    break
            if best[0] == 0:
                break
        t.xyann = best[1]
        placed.append(best[2])


def _draw_stars(ax_star, cfg):
    """Example main-sequence stars as circles left of the y axis, diameter proportional to radius."""
    t = main_sequence()
    for spt in cfg.star_spts:
        i = t["spt"].index(spt)
        teff, r = t["teff"][i], float(t["radius"][i])
        ax_star.scatter(0, teff, s=(cfg.star_pt_per_rsun * r) ** 2, color=teff_to_rgb(teff),
                        edgecolor="none", clip_on=False, zorder=3)
        below = teff > cfg.teff_range[0] + 150          # near the bottom edge, put the label above instead
        half = cfg.star_pt_per_rsun * r / 2
        ax_star.annotate(f"{spt}\n{r:.2g} R$_\\odot$", (0, teff),
                         xytext=(0, -half - 3 if below else half + 3), textcoords="offset points",
                         ha="center", va="top" if below else "bottom", fontsize=6.5, color="0.9")
    ax_star.set_facecolor(BG)      # dark "sky" so near-white stars show their true colour
    ax_star.set_xlim(-1, 1)
    ax_star.set_xticks([])
    ax_star.tick_params(axis="y", left=False, labelleft=False)
    for sp in ax_star.spines.values():
        sp.set_visible(False)
    ax_star.set_ylabel("Stellar effective temperature (K)")
    ax_star.set_title("Example stars\n(to scale)", fontsize=8)
