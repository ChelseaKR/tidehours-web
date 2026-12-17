"""The drawings on the About page (docs/DECISIONS.md 0083): each is the
engine's own numbers, not an illustration. The waves add up to the
prediction, the moved highs and lows are the subordinate predictor's, and
the reading chart is the station page's own."""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pytest

from tidehours import aboutfigs, catalog, cli
from tidehours.days import local_midnight, station_day

NOW = "2026-12-17T11:20:00Z"


@pytest.fixture(scope="module")
def cat() -> catalog.Catalog:
    return catalog.load()


def test_the_constituents_add_up_to_the_prediction(cat: catalog.Catalog) -> None:
    p = cat.harmonic(aboutfigs.REFERENCE)
    start = local_midnight(aboutfigs.FIRST, ZoneInfo("America/Los_Angeles"))
    times = np.arange(start, start + 2 * 86_400.0, 600.0)
    parts = aboutfigs.contributions(p, times)
    assert parts.shape == (len(times), len(cat.constituent_names(aboutfigs.REFERENCE)))
    assert float(np.abs(parts.sum(axis=1) + p.z0 - p.heights(times)).max()) < 1e-9
    # Negative control: without the largest constituent it is not the prediction.
    assert float(np.abs(parts[:, 1:].sum(axis=1) + p.z0 - p.heights(times)).max()) > 1.0
    with pytest.raises(ValueError, match="two years"):
        aboutfigs.contributions(
            p, np.array([dt.datetime(2026, 12, 31, 23, tzinfo=dt.UTC).timestamp() + 7_200.0 * i for i in range(2)])
        )


def test_the_waves_drawn_are_the_four_largest(cat: catalog.Catalog) -> None:
    w = aboutfigs.waves(cat)
    assert [x.name for x in w.waves] == ["M2", "K1", "O1", "S2"] and w.total == 33
    assert [round(x.period_hours, 2) for x in w.waves] == [12.42, 23.93, 25.82, 12.0]
    assert w.waves[0].amplitude_ft > w.waves[1].amplitude_ft > w.waves[2].amplitude_ft > w.waves[3].amplitude_ft
    assert w.svg.count('class="wave wave-') == 4 and w.svg.count('class="curve"') == 1
    assert "<text" not in w.svg and 'aria-hidden="true"' in w.svg
    assert (w.first, w.last) == (aboutfigs.FIRST, aboutfigs.FIRST + dt.timedelta(days=1))


def test_the_moved_highs_and_lows_are_the_subordinate_predictors(cat: catalog.Catalog) -> None:
    m = aboutfigs.moved(cat)
    zone = ZoneInfo("America/Los_Angeles")
    start = local_midnight(aboutfigs.FIRST, zone)
    ref = cat.predictor(aboutfigs.REFERENCE).events(start, start + 86_400.0)
    assert [(k, t, h) for k, t, h, _, _ in m.pairs] == [
        ("High" if e.kind == "H" else "Low", *aboutfigs._row(e, zone)) for e in ref
    ]
    sub = {aboutfigs._row(e, zone) for e in cat.predictor(aboutfigs.SUBORDINATE).events(start, start + 2 * 86_400.0)}
    assert len(m.pairs) == 4 and all((t, h) in sub for _, _, _, t, h in m.pairs)
    assert m.offsets == cat.offsets(aboutfigs.SUBORDINATE) and m.offsets.reference_id == aboutfigs.REFERENCE
    assert m.svg.count('class="shift"') == 4 and m.svg.count('class="dot-moved') == 4 and "<text" not in m.svg


def test_the_reading_chart_is_the_station_pages(cat: catalog.Catalog) -> None:
    station = cat.station(aboutfigs.REFERENCE)
    assert station is not None
    day = aboutfigs.reading(cat)
    assert day == station_day(station, cat.predictor(aboutfigs.REFERENCE), aboutfigs.FIRST) and day.svg


def test_the_about_page_has_the_three_drawings(tmp_path: Path, cat: catalog.Catalog) -> None:
    out = tmp_path / "site"
    assert cli.main(["--out", str(out), "--now", NOW, "--states", "OR"]) == 0
    about = (out / "about/index.html").read_text(encoding="utf-8")
    figures = re.findall(r'<figure class="about-fig[^"]*" id="(fig-\w+)">(.*?)</figure>', about, re.S)
    assert [f[0] for f in figures] == ["fig-waves", "fig-moved", "fig-day"]
    for name, body in figures:
        assert body.count("<figcaption") == 1 and '<ul class="fig-key">' in body, name
        assert "<text" not in body, name
    assert aboutfigs.waves(cat).svg in about and aboutfigs.moved(cat).svg in about
    assert "all 33 of the station's constituents added together" in about
    assert "2 h 5 min later and each low 2 h 37 min later" in about
    # The page is the same on another day: the drawings are of fixed days.
    again = tmp_path / "again"
    assert cli.main(["--out", str(again), "--now", "2027-03-02T11:20:00Z", "--states", "OR"]) == 0
    later = (again / "about/index.html").read_text(encoding="utf-8")
    assert [f[1] for f in re.findall(r'<figure class="about-fig[^"]*" id="(fig-\w+)">(.*?)</figure>', later, re.S)] == [
        f[1] for f in figures
    ]


def test_a_catalog_without_the_example_stations_stops_the_build(cat: catalog.Catalog) -> None:
    class Empty:
        def station(self, station_id: str) -> None:
            return None

    for figure in (aboutfigs.waves, aboutfigs.reading, aboutfigs.moved):
        with pytest.raises(ValueError, match="94"):
            figure(Empty())  # type: ignore[arg-type]
