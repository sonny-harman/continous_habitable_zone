"""Every limit with a `check` must reproduce the paper's quoted solar-case distance."""
import pytest
from hzplot import LIMITS, hz_distance

CHECKED = [l for l in LIMITS.values() if l.check]


@pytest.mark.parametrize("lim", CHECKED, ids=lambda l: l.key)
def test_paper_solar_distance(lim):
    c = lim.check
    assert float(hz_distance(lim, c["teff"], c["lum"])) == pytest.approx(c["distance_au"], abs=c["tol"])


@pytest.mark.parametrize("lim", list(LIMITS.values()), ids=lambda l: l.key)
def test_positive_and_smooth(lim):
    import numpy as np
    t = np.linspace(*lim.teff_range, 200)
    s = lim.seff(t)
    assert (s > 0).all()
    assert np.abs(np.diff(s, 2)).max() < 0.01          # no wiggles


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
