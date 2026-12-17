"""The portal's API: validation, rendering, filtering. UI behaviour was checked in a browser separately."""
import pytest

flask = pytest.importorskip("flask")
from webapp.app import app, MAX_LABELLED

client = app.test_client()
PNG = b"\x89PNG\r\n\x1a\n"


def planets(q):
    r = client.get("/plot.png?" + q)
    assert r.status_code == 200, r.get_json()
    return int(r.headers["X-HZ-Planets"]), r.headers["X-HZ-Notes"], r.data


def test_default_plot_matches_script_defaults():
    n, notes, data = planets("")
    assert data.startswith(PNG) and n == 34 and notes == ""         # 3 Solar System + 31 archive (GJ 3323 c excluded)


def test_svg_and_download_header():
    r = client.get("/plot.svg?download=1&solar=Earth&archive=0")
    assert r.mimetype == "image/svg+xml" and b"<svg" in r.data[:400]
    assert "attachment" in r.headers["Content-Disposition"]


def test_options_cover_the_registry():
    o = client.get("/api/options").get_json()
    assert len(o["limits"]) >= 70 and o["solar"] == ["Venus", "Earth", "Mars"] and o["archive"]["count"] > 100
    assert {p["key"] for p in o["presets"]} >= {"optimistic", "kasting93", "k16-lowmet"}
    assert {s["key"] for s in o["marker_sets"]} >= {"wolf-toon", "abe11", "way16"}
    for k, (lo, hi) in o["ranges"].items():
        assert lo <= o["defaults"][k] <= hi


@pytest.mark.parametrize("q", [
    "bands=nope", "bands=k13_early_mars:k13_recent_venus", "bands=a:b", "markers=nope", "tmin=5000&tmax=5100",
    "xmin=1&xmax=1.1", "smin=500&smax=400", "rmax=abc", "solar=Pluto",
    "bands=" + "&bands=".join(["optimistic"] * 9),
])
def test_bad_requests_get_400_with_message(q):
    r = client.get("/plot.png?" + q)
    assert r.status_code == 400 and r.get_json()["error"]


def test_unknown_format_path_is_404():
    assert client.get("/plot.gif").status_code == 404


def test_values_are_clamped_not_trusted():
    r = client.get("/plot.png?dpi=100000&w=1000&h=1000")            # would be a huge image if unclamped
    assert r.status_code == 200 and len(r.data) < 3_000_000


def test_custom_band_empty_bands_and_markers_render():
    assert client.get("/plot.png?bands=k13_runaway_greenhouse:k13_maximum_greenhouse:My band&legend=1").status_code == 200
    assert client.get("/plot.png?bands=&markers=wolf-toon&markers=kasting88_runaway").status_code == 200


def test_archive_cuts_filter_planets_and_label_cap_note():
    n_small, _, _ = planets("rmax=1.0")
    n_default, _, _ = planets("")
    n_wide, notes, _ = planets("rmax=4&smin=60&smax=6000&xmin=0.05&xmax=5")
    assert n_small < n_default < n_wide
    assert n_wide > MAX_LABELLED and "labels are off" in notes
    assert planets("archive=0")[0] == 3 and planets("archive=0&solar=Earth")[0] == 1


def test_exclusion_list_and_security_headers():
    assert planets("exclude=")[0] == 35                              # GJ 3323 c is back
    r = client.get("/api/options")
    assert r.headers["X-Content-Type-Options"] == "nosniff" and "default-src 'self'" in r.headers["Content-Security-Policy"]


def test_repeat_request_is_served_from_cache():
    import webapp.app as w
    planets("tmin=2600")
    size = len(w._cache)
    planets("tmin=2600")
    assert len(w._cache) == size
