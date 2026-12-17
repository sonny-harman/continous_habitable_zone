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
- `hzplot/limits.py` – registry of limits (Kopparapu et al. 2013 so far). Add a `Limit`/`FixedLimit` to add a paper.
- `hzplot/stars.py` + `data/main_sequence.csv` – Teff → L, M (main sequence).
- `hzplot/planets.py` + `data/planets.csv` – Solar System planets.
- `hzplot/archive.py` – NASA Exoplanet Archive query (exoplanets).
- `hzplot/plot.py` – `PlotConfig` (every UI knob: bands, planets, ranges, labels, theme) and `make_figure`.

## Caveats – verify before publishing
- Kopparapu coefficients and the main-sequence CSV were entered from memory, not downloaded. The Sun check
  reproduces the paper's 0.75/0.97/0.99/1.70/1.77 AU, but check the CSV against Mamajek's table.
- Kopparapu's fits are valid for 2600–7200 K. Bands are drawn down to 2500 K (`hz_teff_range`) so they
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
