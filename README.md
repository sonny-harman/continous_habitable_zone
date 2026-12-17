# Habitable-zone diagram

Plots stellar effective temperature vs. orbital distance with habitable-zone bands
computed from literature limits, plus Solar System planets and exoplanets.

    pip install -r requirements.txt
    python hz_diagram.py -o hz.png --lines --dark --no-archive-labels

Python use (this is what a web front-end would drive):

    from hzplot import PlotConfig, Band, make_figure
    cfg = PlotConfig(bands=[Band("moist_greenhouse", "maximum_greenhouse", "Moist HZ")], log_x=False)
    fig, ax = make_figure(cfg)

## Layout
- `hzplot/data/limits.json` + `hzplot/limits.py` – registry of literature limits (Kopparapu et al. 2013 and 2014 so far).
  Add a paper by adding entries to the JSON (kinds: `polynomial`, `table`, `fixed`); no code changes. `python hz_diagram.py --list-limits` shows the keys.
- `hzplot/stars.py` + `data/main_sequence.csv` – Teff → L, M (main sequence).
- `hzplot/planets.py` + `data/planets.csv` – Solar System planets.
- `hzplot/archive.py` – NASA Exoplanet Archive query (exoplanets).
- `hzplot/plot.py` – `PlotConfig` (every UI knob: bands, planets, ranges, labels, theme) and `make_figure`.

## Caveats – verify before publishing
- The Kopparapu 2013 and 2014 coefficients were checked against Table 3 of arXiv:1301.6674 and Table 1 of
  arXiv:1404.5292 (the 2014 table gives 3–4 significant figures; the paper also offers an ASCII file with more).
  The main-sequence CSV (L, mass, radius) was typed from memory: check it against Mamajek's table.
- Kopparapu's fits are valid for 2600–7200 K. Bands are drawn down to 2500 K (`extrapolate_K`, 100 K) so they
  cover TRAPPIST-1 (2566 K); the 2500–2600 K stretch is a small extrapolation of the polynomials.
- I couldn't view the reference image, so the axes (Teff vs. log instellation) are my interpretation.

## Exoplanet Archive query
    python hz_diagram.py                              # default: R < 1.6 Re, 200-2000 W/m^2 (Earth = 1366 W/m^2)
    python hz_diagram.py --rmax 1.8 --smin 300 --smax 1500
    python hz_diagram.py --offline          # reuse the saved CSV (examples/archive_planets.csv)
Queries `pscomppars` via TAP; instellation is the archive's `pl_insol` (Earth units).
Needs network access to exoplanetarchive.ipac.caltech.edu.

Marker diameter is proportional to planet radius (9 pt per Earth radius; `--pt-per-rearth`).
Labels are placed automatically to avoid overlaps, with thin leader lines.

Example host stars (G2V…M7V) are drawn left of the y axis with diameter ∝ stellar radius
(`radius_Rsun` column of `hzplot/data/main_sequence.csv`, typed from memory after Mamajek's table: verify).
Star colours are the blackbody colour seen by the eye (Planck spectrum × CIE 1931 colour-matching functions → sRGB), shown on a dark panel.
`--no-stars` hides them; the plot is dark-themed by default (`--light` for a white background); `star_spts` / `star_pt_per_rsun` in `PlotConfig` choose which stars and the scale.

## Choosing limits / bands
    python hz_diagram.py --bands optimistic conservative            # default (Kopparapu 2013)
    python hz_diagram.py --bands optimistic-2014 conservative-2014  # Kopparapu 2014 (1 Earth mass)
    python hz_diagram.py --bands k14_runaway_greenhouse_0p1Me:k14_maximum_greenhouse:"0.1 M_earth"
Presets: conservative, optimistic, moist, conservative-2014, optimistic-2014, yang-rapid, yang-slow,
k16-lowmet, k16-highmet,
selsis-empirical, selsis-cloudless, selsis-50cloud, r17-h2-{1,5,10,20,30,50}, r18-ch4-{10ppm,1pct,0p1co2},
r18-classical, r18-empirical. When several bands are plotted together each gets its own colour. A custom band is
`inner_key:outer_key[:label]` with any two keys from `--list-limits` (inner = the higher-flux edge).
The 3-D inner edges (Yang 2014, Kopparapu 2016) give no outer edge, so the presets pair them with
Kopparapu 2013's maximum-greenhouse limit, as those papers do. Yang 2014 is a quadratic fit normalised to
1360 W/m² (rescaled to 1366 here), drawn over 3400–6800 K (the stellar types it simulated; the paper states
no range). Kopparapu 2016 is the tabulated inner edge for synchronously rotating planets for
[Fe/H] = −0.5 and +0.3 stars, 3200–4500 K (raw files in `hzplot/data/raw/`). Fits are drawn up to 100 K past
their validity range, tables not at all.
Selsis et al. 2007 gives distance formulas (3700–7200 K) with cloud-cover variants; they are converted to
flux (S = 1/l²). Ramirez & Kaltenegger 2017 (volcanic H₂, 1–50 %) and 2018 (CH₄ outer edges and revised classical/
empirical limits) are Kopparapu-style quartics valid for 2600–10 000 K. Note R&K 2018's revised early-Mars
fit falls progressively below Kopparapu's at the cool end (−30 % at 2600 K): this is in the published table.
Kopparapu 2014 supersedes the 2013 fits (corrected H2O absorption); its runaway-greenhouse limit depends on
planet mass (0.1, 1, 5 M_earth). `pytest tests` checks every limit against the solar-case value in its paper.
Zsom et al. 2013 (dry planets) gives inner-edge power laws d = d0·L^s for hot desert worlds: surface albedo 0.2
(d0 = 0.59 AU, s = 0.495) and 0.8 (d0 = 0.38 AU, s = 0.474), 1 % relative humidity. The paper is in luminosity, so Teff
is mapped to L through `main_sequence.csv` (approximate; the albedo-0.8 curve has a small kink near 3000 K from that
table). The edges sit at ~2.9 and ~6.9 S⊕, beyond the default x-range: use `--xmax 9`. Presets `zsom-dry-0p2`,
`zsom-dry-0p8` (outer edge: Kopparapu 2013 maximum greenhouse).
Leconte et al. 2013 (3-D) reports one number, a runaway threshold of ~375 W/m² of mean (S/4) flux for Earth, i.e.
S = 1.098 S⊕, with no Teff dependence, so `leconte13_runaway_sun` is flat (preset `leconte-3d`); `r18_leconte_inner`
is a Teff-dependent version.
Kasting, Whitmire & Reynolds 1993 gives S_eff for six limits (recent Venus, runaway greenhouse, water loss, first CO₂
condensation, maximum greenhouse, early Mars) for M0 (3700 K), G2 (5700 K) and F0 (7200 K) stars in its Table III, and
says the temperature dependence is the quadratic through those three points; that is what is used (exact through all
three, 3700–7200 K, normalised to 1360 W/m² and rescaled). Presets: `kasting93` (water loss to maximum greenhouse),
`kasting93-runaway`, `kasting93-optimistic` (recent Venus to early Mars). The solar column reproduces the 0.75, 0.84, 0.95,
1.37, 1.67 and 1.77 AU of the paper.
**Single-number limits are drawn as markers**, not bands: a gold tick at the limit's flux on the Sun's row (5780 K), with its
label running down from it, e.g. `python hz_diagram.py --markers wolf-toon abe11`. `--markers` takes a set and/or any
limit key (`--list-limits`), and `PlotConfig.markers` / `marker_teff` do the same in code. Sets:
- `wolf-toon`: 3-D GCM, Sun only: water loss at +19 % of 1361.27 W/m² (0.92 AU), the 310 K human limit at +12.5 % (0.94 AU)
  (Wolf & Toon 2015), and the hottest stable +15.5 % run (Wolf & Toon 2014; a lower bound, not a threshold).
- `abe11`: Abe et al. 2011, 3-D land vs aqua planets, as percentages of present insolation: inner 170 % (land) and 135 % (aqua),
  outer freezing at 77 % / 90 % (low obliquity) and 58 % / 72 % (high obliquity).
- `vladilo` (1 bar inner/outer, 0.82 and 1.08 AU) and `vladilo-pressure` (0.1 and 3 bar: 0.87/1.02 and 0.77/1.18 AU):
  Vladilo et al. 2013 energy-balance model, Sun only, solar constant 1361.6 W/m².
- `yang13`: Yang, Cowan & Abbot 2013, the hottest stable tidally locked 3-D run (2600 W/m²), drawn on the 3400 K and 4500 K
  rows of the stars they used. A lower bound on the inner edge; the 1-D M-star inner edge is ~1200 W/m².
- `kasting88`: Kasting 1988, 1-D: rapid water loss above 1.1 S₀ ("as low as"), cloud-free runaway greenhouse at 1.4 S₀.
- `hart79`: Hart 1979 continuously habitable zone for the Sun, 0.958–1.004 AU, as present-day flux at those distances.
- `way16`: Way et al. 2016, 3-D early Venus (Magellan topography, shallow ocean, modern 116.75-day solar day): temperate at
  1.46 S⊕ (2.9 Gya Sun, 11 °C) and 1.70 S⊕ (0.715 Gya Sun), so lower bounds on the inner edge for a slow rotator; the same world
  rotating once per 16 days is ~45 K warmer, so rotation matters a lot. Plotted on the Sun's row.
- `wordsworth15`: Wordsworth et al. 2015, a **reference point, not a limit**: Mars's received flux 3.8 Ga, 441.1 W/m² (0.323 S⊕),
  at which their 3-D model with 1 bar of CO₂ is cold and icy. The paper's warm-and-wet case used an artificially high flux
  (764.5 W/m², 0.56 S⊕, which the authors call nominally unphysical), which is not shown because it is not a threshold.
- `goldblatt13`: Goldblatt et al. 2013. The paper gives a 282 W/m² emission limit and 286 W/m² absorbed at present insolation
  for a cloud-free steam atmosphere; the marker, 282/286 = 0.986 S⊕, is derived here, assuming absorption scales
  linearly with insolation (documented on the entry).
Not included: Pierrehumbert & Gaidos 2011 (H₂ greenhouse out to ~10 AU around a Sun-like star and ~1.5 AU around an early M
dwarf, i.e. ~0.01 S⊕ and pressure dependent; far outside this diagram's flux range), the Wolf & Toon 2013 Archean paper (no
habitable-zone limits), and Hart's mass-dependent table (its distances depend on stellar age, so converting them to flux
for other stars is a modelling choice I haven't made).


## Web portal

`webapp/` is a small Flask app that serves the controls and renders each plot with the same `make_figure` the script uses,
so the web figure is exactly what `hz_diagram.py` draws.

```
pip install -r requirements-web.txt
python webapp/app.py            # http://127.0.0.1:8000   (PORT and HOST environment variables change this)
gunicorn --workers 2 --timeout 90 webapp.app:app      # production; a Dockerfile is included
```

**What a visitor can change:** the bands (any preset, or a custom band from any two of the ~75 limits, with a legend label);
the single-value markers (sets such as Wolf & Toon, Abe et al., Way et al., or individual limits); which Solar System
planets are drawn; the NASA Exoplanet Archive cuts (maximum radius, minimum and maximum instellation, an exclusion list);
marker size, labels and the planet-size key; the temperature and instellation ranges, log or linear and flipped axes, the
W/m² and spectral-type axes; the theme, the example-star panel, a title and the figure size; and how far fits extend past
their validity range. Reset, **Copy link** and **PNG** (300 dpi) / **SVG** downloads are in the header. The page keeps its
whole state in the URL hash, so a copied link reproduces the plot, and it lists the references for whatever is shown.

**How it works:** the browser builds a query string and loads `/plot.png?...` (or `/plot.svg`); `/api/options` supplies the
limits, presets and ranges the controls are built from, so new limits added to `limits.json` appear in the drop-downs with
no front-end change. The server validates every parameter (unknown limits, flipped bands, bad ranges give a 400 with a
message the page shows), clamps numeric values, renders under a lock (matplotlib is not thread-safe) and caches the last 64
plots. Labels are placed by a greedy search whose cost grows steeply with planet count, so above 60 planets in view the
archive labels switch off and the page says so.

**Archive data:** the portal reads `webapp/data/archive_wide.csv` (422 planets with R < 4 Earth radii and 40–8000 W/m²,
pulled 2026-12-17) instead of querying the archive on every visit. Refresh it with `python webapp/refresh_archive.py`.

**Before exposing it publicly:** there is no rate limiting or authentication. Put it behind a reverse proxy or platform
limits; one uncached render takes about 1–6 s of a worker. The server sends a strict Content-Security-Policy and only
serves what the registry allows, but it has not had a security review.
