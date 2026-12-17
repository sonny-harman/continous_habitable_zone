"""Every limit with a `check` must reproduce the paper's quoted solar-case distance."""
import pytest
from hzplot import LIMITS, hz_distance

CHECKED = [l for l in LIMITS.values() if l.check]


@pytest.mark.parametrize("lim", CHECKED, ids=lambda l: l.key)
def test_paper_solar_distance(lim):
    c = lim.check
    if "seff" in c:
        assert float(lim.seff(c["teff"])) == pytest.approx(c["seff"], abs=c["tol"])
    else:
        assert float(hz_distance(lim, c["teff"], c["lum"])) == pytest.approx(c["distance_au"], abs=c["tol"])


@pytest.mark.parametrize("lim", list(LIMITS.values()), ids=lambda l: l.key)
def test_positive_and_smooth(lim):
    import numpy as np
    t = np.linspace(*lim.teff_range, 200)
    s = lim.seff(t)
    assert (s > 0).all()
    assert np.abs(np.diff(s, 2)).max() < 0.01 * np.median(s)   # no wiggles (relative: Zsom limits sit at 3-7 S_earth)


def test_2014_close_to_2013():
    """Kopparapu 2014 revises 2013 by only a few percent; a transcription error would show up here."""
    import numpy as np
    t = np.linspace(2600, 7200, 60)
    for a, b in (("recent_venus", "recent_venus"), ("runaway_greenhouse", "runaway_greenhouse_1Me"),
                 ("maximum_greenhouse", "maximum_greenhouse"), ("early_mars", "early_mars")):
        r = LIMITS["k14_" + b].seff(t) / LIMITS["k13_" + a].seff(t)
        assert 0.95 < r.min() and r.max() < 1.08, (a, r.min(), r.max())


def test_runaway_ordering_with_mass():
    """Larger planets have inner edges at higher flux: 0.1 < 1 < 5 M_earth."""
    import numpy as np
    t = np.linspace(2600, 7200, 60)
    s = [LIMITS[f"k14_runaway_greenhouse_{m}Me"].seff(t) for m in ("0p1", "1", "5")]
    assert (s[0] < s[1]).all() and (s[1] < s[2]).all()


@pytest.mark.parametrize("key,fname", [("k16_sync_rotator_lowmet", "Kopparapu2016_lowmet.dat"),
                                       ("k16_sync_rotator_highmet", "Kopparapu2016_highmet.dat")])
def test_kopparapu2016_matches_raw_table(key, fname):
    """The JSON entry must reproduce the original data file exactly."""
    import numpy as np
    from pathlib import Path
    raw = np.loadtxt(Path(__file__).parents[1] / "hzplot" / "data" / "raw" / fname)
    assert LIMITS[key].seff(raw[:, 0]) == pytest.approx(raw[:, 1], rel=1e-9)


def test_yang_rapid_inside_slow():
    """Slow rotators tolerate more flux than rapid ones (inner edge at higher S)."""
    import numpy as np
    t = np.linspace(3400, 6800, 50)
    assert (LIMITS["yang14_slow_rotator"].seff(t) > LIMITS["yang14_rapid_rotator"].seff(t)).all()


def test_ramirez2018_classical_close_to_kopparapu2014():
    """R&K 2018 revised the classical fits; they should stay within ~5% of K14 where both apply."""
    import numpy as np
    # Early Mars departs increasingly below ~4500 K in the published R&K 2018 fit (verified against Table 2)
    for a, b, t0 in (("recent_venus", "recent_venus", 2600), ("max_greenhouse", "maximum_greenhouse", 2600),
                     ("early_mars", "early_mars", 4500)):
        t = np.linspace(t0, 7200, 60)
        r = LIMITS["r18_" + a].seff(t) / LIMITS["k14_" + b].seff(t)
        assert 0.93 < r.min() and r.max() < 1.07, (a, r.min(), r.max())


def test_more_hydrogen_or_methane_pushes_outer_edge_out():
    import numpy as np
    t = np.linspace(2600, 7200, 40)
    outer = [LIMITS[f"r17_outer_h2_{f}pct"].seff(t) for f in (1, 5, 10, 20, 30, 50)]
    for lo, hi in zip(outer[1:], outer[:-1]):
        assert (lo < hi).all()                       # more H2 -> lower flux -> larger distance
    t = np.linspace(5000, 7200, 20)               # methane warms (lowers outer S) for stars hotter than ~5000 K
    assert (LIMITS["r18_outer_ch4_0p1co2"].seff(t) < LIMITS["r18_max_greenhouse"].seff(t)).all()


def test_selsis_cloud_cover_ordering():
    """More cloud: inner edge moves in (higher flux allowed), outer edge moves out (lower flux)."""
    import numpy as np
    t = np.linspace(3700, 7200, 40)
    i0, i50, i100 = (LIMITS[f"selsis07_inner_runaway_{c}cloud"].seff(t) for c in (0, 50, 100))
    o0, o50, o100 = (LIMITS[f"selsis07_outer_{c}cloud"].seff(t) for c in ("0", "50", "100"))
    assert (i0 < i50).all() and (i50 < i100).all()
    assert (o0 > o50).all() and (o50 > o100).all()


def test_zsom_dry_ordering_and_leconte():
    """High-albedo dry planets can sit much closer (higher flux) than low-albedo; Leconte 3-D is just beyond Kopparapu's runaway."""
    import numpy as np
    t = np.linspace(3000, 6800, 30)
    assert (LIMITS["zsom13_dry_albedo0p8"].seff(t) > LIMITS["zsom13_dry_albedo0p2"].seff(t)).all()
    assert (LIMITS["zsom13_dry_albedo0p2"].seff(t) > LIMITS["k13_runaway_greenhouse"].seff(t)).all()   # dry limit is inside the runaway edge
    assert abs(float(LIMITS["leconte13_runaway_sun"].seff(5780)) - 1.098) < 0.001


def test_kasting93_reproduces_table_III():
    """All three stellar types of Kasting+93 Table III, for all six limits (S_eff in 1360 W/m^2 units)."""
    TAB = {"recent_venus": (1.60, 1.76, 2.00), "runaway_greenhouse": (1.05, 1.41, 1.90), "water_loss": (1.00, 1.10, 1.25),
           "co2_condensation": (0.46, 0.53, 0.61), "maximum_greenhouse": (0.27, 0.36, 0.46), "early_mars": (0.24, 0.32, 0.41)}
    for k, vals in TAB.items():
        for teff, s in zip((3700, 5700, 7200), vals):
            assert float(LIMITS["kasting93_" + k].seff(teff)) == pytest.approx(s * 1360 / 1366, abs=2e-4), (k, teff)


def test_kasting93_ordering_and_wolf_toon():
    import numpy as np
    t = np.linspace(3700, 7200, 30)
    order = ["recent_venus", "runaway_greenhouse", "water_loss", "co2_condensation", "maximum_greenhouse", "early_mars"]
    for a, b in zip(order, order[1:]):
        assert (LIMITS["kasting93_" + a].seff(t) > LIMITS["kasting93_" + b].seff(t)).all(), (a, b)
    # Wolf & Toon: the 3-D thresholds lie beyond Kopparapu's 1-D inner edge for the Sun; the 2014 +15.5% run (Ts = 312.9 K)
    # is hotter than the 310 K limit (+12.5%) but short of the water-loss limit (+19%)
    w14, w15h, w15w = (float(LIMITS[k].seff(5780)) for k in ("wt14_hottest_stable_3d", "wt15_human_310K_3d", "wt15_water_loss_3d"))
    assert float(LIMITS["k13_moist_greenhouse"].seff(5780)) < w15h < w14 < w15w


def test_marker_limits_match_paper_numbers():
    """Sun-only limits retyped from the papers (AU, percent of present flux, W/m2), converted independently of limits.json."""
    q = 1361.6 / 1366.0            # Vladilo's solar constant relative to Earth's 1366
    expect = {
        "vladilo13_inner_1bar": q / 0.82**2, "vladilo13_outer_1bar": q / 1.08**2,
        "vladilo13_inner_3bar": q / 0.77**2, "vladilo13_outer_3bar": q / 1.18**2,
        "vladilo13_inner_0p1bar": q / 0.87**2, "vladilo13_outer_0p1bar": q / 1.02**2,
        "yang13_hottest_stable_3400K": 2600 / 1366, "yang13_hottest_stable_4500K": 2600 / 1366,
        "abe11_land_inner": 1.70, "abe11_aqua_inner": 1.35, "abe11_land_outer": 0.77, "abe11_aqua_outer": 0.90,
        "abe11_land_outer_hiobl": 0.58, "abe11_aqua_outer_hiobl": 0.72,
        "goldblatt13_cloudfree_runaway": 282 / 286, "kasting88_runaway": 1.4, "kasting88_water_loss": 1.1,
        "hart79_chz_inner": 1 / 0.958**2, "hart79_chz_outer": 1 / 1.004**2,
        "wt15_water_loss_3d": 1619.91 / 1366, "wt15_human_310K_3d": 1531.43 / 1366,
        "wt14_hottest_stable_3d": 1.155 * 1367 / 1366,
        "way16_slow_rotator_2p9Gya": 1.46, "way16_slow_rotator_0p715Gya": 1.70, "wordsworth15_early_mars_flux": 441.1 / 1366,
    }
    for k, v in expect.items():
        assert float(LIMITS[k].seff(5780)) == pytest.approx(v, abs=6e-4), k


def test_marker_sets_resolve_and_yang_rows():
    from hzplot.plot import MARKER_SETS, parse_markers
    for name in MARKER_SETS:
        assert parse_markers([name])
    assert LIMITS["yang13_hottest_stable_3400K"].marker_teff == 3400.0 and LIMITS["abe11_land_inner"].marker_teff == 0.0
