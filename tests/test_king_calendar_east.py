"""The Maine and Massachusetts king-tide calendars (docs/DECISIONS.md 0049):
the same page as the West Coast states', for stations that are not on the
king-tide page, in Eastern time.

The runs are held to NOAA's own published predictions
(tests/fixtures/king-tides-noaa-2026-27-east.json, scripts/fetch_king_tides.py)
with the tolerances tests/test_kingtides.py uses for the West Coast. Pages
are read back with tidehours.htmlq, the standard library's HTML parser."""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from tidehours import cli, htmlq, site
from tidehours import kingtides as kt
from tidehours.catalog import DATA_DIR, load

NOAA = json.loads((Path(__file__).parent / "fixtures/king-tides-noaa-2026-27-east.json").read_text(encoding="utf-8"))
KC: dict[str, Any] = json.loads((Path(site.__file__).parent / "copy" / "king_tides.json").read_text(encoding="utf-8"))[
    "en"
]
EAST = {"ME": ("Maine", "maine"), "MA": ("Massachusetts", "massachusetts")}
WEST = {"WA": "washington", "OR": "oregon", "CA": "california"}


def minutes(hhmm: str) -> int:
    return int(hhmm[:2]) * 60 + int(hhmm[3:])


@pytest.fixture(scope="module")
def east() -> list[kt.StationSeason]:
    raw = json.loads((DATA_DIR / "datums.json").read_text(encoding="utf-8"))["datums"]
    return kt.season(load(), {k: v["mhhwAboveMllwFt"] for k, v in raw.items()}, stations=kt.EAST_STATIONS)


def build(out: Path, now: str) -> Path:
    assert cli.main(["--out", str(out), "--now", now, "--states", "ME,MA"]) == 0
    return out


@pytest.fixture(scope="module")
def january(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Maine and Massachusetts on the day the pages are due to ship."""
    return build(tmp_path_factory.mktemp("january"), "2027-01-05T11:20:00Z")


@pytest.fixture(scope="module")
def april(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Out of season: no run within 30 days."""
    return build(tmp_path_factory.mktemp("april"), "2027-04-10T11:20:00Z")


def page(root: Path, rel: str) -> list[htmlq.Element]:
    return htmlq.read((root / rel / "index.html").read_text(encoding="utf-8"))


def test_stations_are_harmonic_eastern_and_their_own_states(east: list[kt.StationSeason]) -> None:
    cat = load()
    assert [s.id for s in east] == [sid for _, sid, _ in kt.EAST_STATIONS]
    assert {s.state for s in east} == set(EAST) and len(east) == 13
    for state, sid, _ in kt.EAST_STATIONS:
        station = cat.station(sid)
        assert station is not None and not station.is_subordinate, sid
        assert station.state == state and station.tz == "America/New_York", sid
    # No station is on the king-tide page too, and the page's own list is unchanged.
    assert not {sid for _, sid, _ in kt.EAST_STATIONS} & {sid for _, sid, _ in kt.STATIONS}
    assert len(kt.STATIONS) == 31
    assert [kt.on_hub(code) for code in kt.CALENDAR_STATES] == [True, True, True, False, False]


def test_matches_noaa_published_predictions(east: list[kt.StationSeason]) -> None:
    """Same days at every station; times within a minute, heights within
    0.02 ft, MHHW identical: the West Coast test's tolerances."""
    noaa = {s["id"]: s for s in NOAA["stations"]}
    assert NOAA["window"] == {"start": "2026-11-01", "end": "2027-10-31"}
    assert set(noaa) == {s.id for s in east}
    for s in east:
        ref = noaa[s.id]
        assert s.mhhw_ft == ref["mhhwFt"], s.id
        theirs = {d["date"]: d for series in ref["series"] for d in series["days"]}
        ours = {d.date: d for series in s.series for d in series}
        assert set(ours) == set(theirs), s.id
        for date, d in ours.items():
            assert abs(minutes(d.time) - minutes(theirs[date]["time"])) <= 1, (s.id, date)
            assert abs(d.height - theirs[date]["ft"]) <= 0.02, (s.id, date)


def test_a_station_in_another_zone_is_refused() -> None:
    raw = json.loads((DATA_DIR / "datums.json").read_text(encoding="utf-8"))["datums"]
    datums = {k: v["mhhwAboveMllwFt"] for k, v in raw.items()}
    with pytest.raises(ValueError, match="8413320 is in America/New_York, not America/Los_Angeles"):
        kt.season(load(), datums, stations=[("WA", "8413320", "Bar Harbor")])


def test_today_is_the_states_own_day() -> None:
    late = dt.datetime(2027, 1, 22, 4, 30, tzinfo=dt.UTC)  # 11:30 PM Eastern on the 21st, 8:30 PM Pacific
    assert kt.today_in(late, "ME") == dt.date(2027, 1, 21) == kt.today_in(late, "WA")
    early = dt.datetime(2027, 1, 22, 6, 0, tzinfo=dt.UTC)  # 1 AM Eastern on the 22nd, 10 PM Pacific on the 21st
    assert kt.today_in(early, "MA") == dt.date(2027, 1, 22)
    assert kt.today_in(early, "CA") == dt.date(2027, 1, 21) == kt.today_on_coast(early)


def test_winter_runs(east: list[kt.StationSeason]) -> None:
    """Bar Harbor's and Boston's winter runs, as NOAA's predictions rank them."""
    months = kt.calendar(east, "ME")
    assert [(m.year, m.month) for m in months] == [(2026, 11), (2026, 12), (2027, 1), (2027, 2)]
    bar_harbor = {(m.year, m.month): [(u.first, u.last) for u in m.runs if u.season.id == "8413320"] for m in months}
    assert bar_harbor == {
        (2026, 11): [("2026-11-24", "2026-11-27")],
        (2026, 12): [("2026-12-23", "2026-12-26")],
        (2027, 1): [("2027-01-22", "2027-01-24")],
        (2027, 2): [],
    }
    boston = [(u.first, u.last, u.peak.date, u.peak.time) for m in kt.calendar(east, "MA") for u in m.runs]
    assert ("2027-01-22", "2027-01-24", "2027-01-23", "11:24") in [b for b in boston if b[0] >= "2027-01"]
    # Massachusetts has no run peaking in February: the page says so in words.
    assert kt.calendar(east, "MA")[3].runs == []


def test_titles_and_descriptions(east: list[kt.StationSeason]) -> None:
    def head(code: str, day: str) -> tuple[str, str]:
        return site.king_calendar_head(code, kt.calendar(east, code), dt.date.fromisoformat(day), KC)

    assert head("ME", "2027-01-05") == (
        "Maine king tides Jan 21–25, 2027: Portland, Bar Harbor",
        "Maine's next king tides are Jan 21–25, 2027, highest on Jan 23. Predicted times and heights for Eastport, "
        "Bar Harbor, Rockland, Portland and Kennebunkport.",
    )
    assert head("MA", "2027-01-05") == (
        "Massachusetts king tides Jan 21–24, 2027: Boston, Cape Cod",
        "Massachusetts's next king tides are Jan 21–24, 2027, highest on Jan 23. Predicted times and heights for "
        "Newburyport, Gloucester, Boston and Plymouth.",
    )
    # Out of season, the season's title and description.
    assert head("ME", "2027-04-10") == (
        "Maine king tides 2026–27: Portland, Bar Harbor, Eastport",
        "Predicted king tides in Maine by month, Nov 2026 to Feb 2027: Eastport, Bar Harbor, Rockland, Portland "
        "and Kennebunkport, with times and heights.",
    )
    assert head("MA", "2027-04-10") == (
        "Massachusetts king tides 2026–27: Boston, Cape Cod",
        "Predicted king tides in Massachusetts by month, Nov 2026 to Feb 2027: Newburyport, Gloucester, Boston, "
        "Plymouth and Provincetown, with times and heights.",
    )
    # Every day of the season: a title within 60 characters, a description within 155.
    day = dt.date(2026, 10, 1)
    while day <= dt.date(2027, 3, 31):
        for code in EAST:
            title, description = site.king_calendar_head(code, kt.calendar(east, code), day, KC)
            assert len(title) <= site.TITLE_MAX and len(description) <= site.DESCRIPTION_MAX, (code, day)
        day += dt.timedelta(days=1)


def test_the_pages_as_built(january: Path, east: list[kt.StationSeason]) -> None:
    for code, (name, slug) in EAST.items():
        elements = page(january, f"king-tides/{slug}")
        title, description = site.king_calendar_head(code, kt.calendar(east, code), dt.date(2027, 1, 5), KC)
        assert [el.text for el in htmlq.tagged(elements, "title")] == [title]
        assert htmlq.meta(elements, "description") == description
        assert [el.text for el in htmlq.tagged(elements, "h1")] == [f"{name} king tides 2026–27, by month"]
        count = sum(1 for s in east if s.state == code)
        lead = [el.text for el in elements if el.tag == "p" and el.attrs.get("class") == "lead"]
        assert lead == [
            f"The days with the highest predicted tides from November 1, 2026 to February 28, 2027 at {count} NOAA "
            f"tide stations in {name}, computed from NOAA's harmonic constants."
        ]
        headings = [el.text for el in htmlq.tagged(elements, "h2")]
        assert headings[:6] == [
            f"When are the king tides in {name}?",
            "A prediction, not a flood forecast",
            "November 2026",
            "December 2026",
            "January 2027",
            "February 2027",
        ]
        main = next(el.text for el in elements if el.tag == "main")
        # Eastern time, twice, and never Pacific; predicted, and not a flood forecast.
        assert main.count("Eastern time") == 2 and "Pacific" not in main
        assert "These are predictions, not observations or flood forecasts. Times are Eastern time." in main
        assert "for NOAA's 1983–2001 tidal datum epoch" in main
        # Every run of the calendar is a row, linked to its station page, in order.
        rows = htmlq.marked(elements, "data-kt-cal", "tr")
        want = [u for m in kt.calendar(east, code) for u in m.runs]
        assert [el.attrs["data-kt-cal"] for el in rows] == [u.stamp() for u in want]
        assert [el.links[0] for el in rows] == [(f"/stations/{u.season.id}/", u.season.place) for u in want]
        # Not on the king-tide page, so no link to a list there; the method is linked instead.
        hrefs = [el.attrs.get("href", "") for el in htmlq.tagged(elements, "a")]
        assert not any(h.startswith("/king-tides/#kt-") and h != "/king-tides/#kt-method" for h in hrefs)
        assert "/king-tides/#kt-method" in hrefs
        other = "massachusetts" if code == "ME" else "maine"
        last = [el for el in elements if el.tag == "p" and el.text.startswith("Other places:")]
        assert len(last) == 1
        assert last[0].links == [
            ("/king-tides/", "West Coast king tides"),
            (f"/king-tides/{other}/", f"{EAST['MA' if code == 'ME' else 'ME'][0]} by month"),
            (f"/states/{code.lower()}/", f"{name} tide times"),
        ]
        assert f"https://tidehours.com/king-tides/{slug}/</loc>" in (january / "sitemap.xml").read_text(
            encoding="utf-8"
        )
    ma = next(el.text for el in page(january, "king-tides/massachusetts") if el.tag == "main")
    assert "At none of the 7 stations does a run of the year's highest predicted tides peak in February 2027" in ma


def test_bar_harbor_row_shows_the_computed_numbers(january: Path) -> None:
    rows = htmlq.marked(page(january, "king-tides/maine"), "data-kt-cal", "tr")
    row = next(el for el in rows if el.attrs["data-kt-cal"].startswith("8413320 2027-01-22"))
    # Place, days, highest tide, height above MLLW, above a normal high tide (MHHW 11.37 ft).
    assert row.text == "Bar Harbor Jan 22–24, 2027 Jan 23, 2027, 10:54 AM 13.2 ft +1.8 ft"


def test_links_in(january: Path) -> None:
    """The king-tide page, the other calendar and each state page link the new
    calendars; the West Coast calendars and the Spanish page do not."""
    hub = htmlq.marked(page(january, "king-tides"), "data-kt-calendars-east")
    assert len(hub) == 1 and hub[0].tag == "p"
    assert hub[0].text == "On the East Coast, by month: Maine · Massachusetts"
    assert hub[0].links == [("/king-tides/maine/", "Maine"), ("/king-tides/massachusetts/", "Massachusetts")]
    west_line = htmlq.marked(page(january, "king-tides"), "data-kt-calendars")
    assert [href for href, _ in west_line[0].links] == [f"/king-tides/{slug}/" for slug in WEST.values()]
    assert htmlq.marked(page(january, "es/king-tides"), "data-kt-calendars-east") == []
    for code, (name, slug) in EAST.items():
        state = [el for el in page(january, f"states/{code.lower()}") if el.tag == "p" and el.links]
        want = (f"/king-tides/{slug}/", f"{name} king tides by month, November 2026 to February 2027")
        assert any(el.links == [want] for el in state), code
    for slug in WEST.values():
        hrefs = [el.attrs.get("href", "") for el in htmlq.tagged(page(january, f"king-tides/{slug}"), "a")]
        assert "/king-tides/maine/" not in hrefs and "/king-tides/massachusetts/" not in hrefs
        main = next(el.text for el in page(january, f"king-tides/{slug}") if el.tag == "main")
        assert main.count("Pacific time") == 2 and "Eastern" not in main
        assert "Other places on the coast: all West Coast king tides" in main


def test_out_of_season_title(april: Path) -> None:
    elements = page(april, "king-tides/maine")
    assert [el.text for el in htmlq.tagged(elements, "title")] == [
        "Maine king tides 2026–27: Portland, Bar Harbor, Eastport"
    ]


def _check_site() -> Any:
    spec = importlib.util.spec_from_file_location("check_site", Path(__file__).parent.parent / "scripts/check_site.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_check_site_catches_a_wrong_east_calendar(tmp_path: Path, january: Path) -> None:
    """Negative control: the gate passes on the build and fails once a
    Maine row is dropped, its title is stale, or its times are named in
    another zone."""
    check: Any = _check_site()
    cat = load()

    def problems(change: str) -> list[str]:
        root = tmp_path / change
        shutil.copytree(january, root)
        f = root / "king-tides/maine/index.html"
        text = f.read_text(encoding="utf-8")
        if change == "row":
            start = text.index('<tr data-kt-cal="8413320 2027-01-22')
            text = text[:start] + text[text.index("</tr>", start) + len("</tr>") :]
        elif change == "title":
            assert "Jan 21–25, 2027: Portland" in text
            text = text.replace("Jan 21–25, 2027: Portland", "Dec 23–27, 2026: Portland", 1)
        elif change == "zone":
            assert "Times are Eastern time." in text
            text = text.replace("Times are Eastern time.", "Times are Pacific time.", 1)
        f.write_text(text, encoding="utf-8")
        found: list[str] = check.check_king_calendar(root, cat)
        return found

    assert problems("none") == []
    assert any(p.startswith("king-tides/maine/: runs differ") for p in problems("row"))
    assert any(p.startswith("king-tides/maine/: title ") for p in problems("title"))
    assert problems("zone") == [
        "king-tides/maine/: its times are not named as Eastern time, twice, and as no other zone"
    ]
