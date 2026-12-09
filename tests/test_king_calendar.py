"""The winter king-tide calendar pages, one per state (docs/DECISIONS.md
0024): each station's runs of the year's highest predicted tides that peak
from November 2026 through February 2027, by month, checked against
Washington Sea Grant's and the Coastal Commission's published dates, and the
gate's check of the built pages, with a negative control."""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from tidehours import cli, ktformat, site
from tidehours import kingtides as kt
from tidehours.catalog import DATA_DIR, load

NOW = "2026-11-01T11:20:00Z"
STATES = "CA,HI"


@pytest.fixture(scope="module")
def seasons() -> list[kt.StationSeason]:
    raw = json.loads((DATA_DIR / "datums.json").read_text(encoding="utf-8"))["datums"]
    datums = {k: v["mhhwAboveMllwFt"] for k, v in raw.items()}
    # The calendars' stations: the king-tide page's, then Maine's and
    # Massachusetts's (docs/DECISIONS.md 0049), as site.king_tide_context.
    return kt.season(load(), datums) + kt.season(load(), datums, stations=kt.EAST_STATIONS)


KC = json.loads((Path(site.__file__).parent / "copy" / "king_tides.json").read_text(encoding="utf-8"))["en"]


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("site")
    assert cli.main(["--out", str(out), "--now", NOW, "--states", STATES]) == 0
    return out


def test_every_month_in_order_and_runs_filed_by_peak(seasons: list[kt.StationSeason]) -> None:
    for code in ("WA", "OR", "CA"):
        months = kt.calendar(seasons, code)
        assert [(m.year, m.month) for m in months] == [(2026, 11), (2026, 12), (2027, 1), (2027, 2)]
        for m in months:
            for u in m.runs:
                peak = dt.date.fromisoformat(u.peak.date)
                assert (peak.year, peak.month) == (m.year, m.month)
                assert u.season.state == code
            assert [u.first for u in m.runs] == sorted(u.first for u in m.runs)
        # Every king-tide station has its first winter run in November.
        assert months[0].stations == sum(1 for s in seasons if s.state == code)


def test_matches_published_dates(seasons: list[kt.StationSeason]) -> None:
    wa = {(m.year, m.month): m for m in kt.calendar(seasons, "WA")}
    # Washington Sea Grant's Seattle table: Feb 20 to 24, 2027, highest
    # Feb 22 at 05:55, 12.62 ft.
    seattle = [u for u in wa[(2027, 2)].runs if u.season.id == "9447130"]
    assert [(u.first, u.last, u.peak.date, u.peak.time) for u in seattle] == [
        ("2027-02-20", "2027-02-24", "2027-02-22", "05:55")
    ]
    assert abs(seattle[0].peak.height - 12.62) <= 0.02
    # Some Washington stations have two runs in December; the page counts
    # stations, not runs.
    assert len(wa[(2026, 12)].runs) > wa[(2026, 12)].stations == 10
    # California: the Coastal Commission's peak days, and no run peaks in
    # February (the page says so in words).
    ca = kt.calendar(seasons, "CA")
    assert {u.peak.date for u in ca[0].runs} == {"2026-11-25"}
    assert {u.peak.date for u in ca[1].runs} == {"2026-12-24"}
    assert {u.peak.date for u in ca[2].runs} <= {"2027-01-21", "2027-01-22"}
    assert ca[3].runs == [] and ca[3].stations == 0


def test_calendar_refuses_bad_input(seasons: list[kt.StationSeason]) -> None:
    with pytest.raises(ValueError, match="no calendar for HI"):
        kt.calendar(seasons, "HI")
    with pytest.raises(ValueError, match="before it starts"):
        kt.calendar(seasons, "CA", "2027-02-28", "2026-11-01")
    with pytest.raises(ValueError, match="no datum epoch for"):
        kt.epochs(seasons, {}, "OR")
    assert kt.epochs(seasons, {s.id: "1983-2001" for s in seasons}, "OR") == ["1983-2001"]


def test_station_page_calendar_link(seasons: list[kt.StationSeason]) -> None:
    sf = next(s for s in seasons if s.id == "9414290")
    assert site.king_calendar(sf, None) == ("king-tides/california/", "California")
    up = kt.Upcoming(sf, sf.series[0])
    assert site.king_calendar(None, site.KingLink(up, 3.0)) == ("king-tides/california/", "California")
    assert site.king_calendar(None, None) is None


def test_built_pages(built: Path, seasons: list[kt.StationSeason]) -> None:
    sitemap = (built / "sitemap.xml").read_text(encoding="utf-8")
    for code, (name, slug) in kt.CALENDAR_STATES.items():
        html = (built / "king-tides" / slug / "index.html").read_text(encoding="utf-8")
        title, description = site.king_calendar_head(code, kt.calendar(seasons, code), dt.date(2026, 11, 1), KC)
        lead = "Oregon coast" if code == "OR" else name  # 0067, D4
        assert title.startswith(f"{lead} king tides") and f"<title>{title}</title>" in html
        assert f'<meta name="description" content="{description.replace("'", "&#39;")}">' in html
        assert "These are predictions, not observations or flood forecasts." in html
        assert "feet above mean lower low water (MLLW)" in html
        assert "mean higher high water (MHHW)" in html and "1983–2001 tidal datum epoch" in html
        zone = "Eastern time" if code in ("ME", "MA") else "Pacific time"
        assert f"Times are {zone}." in html and html.count(zone) == 2
        assert f"https://tidehours.com/king-tides/{slug}/" in sitemap
        assert '"@type": "WebPage"' in html or '"@type":"WebPage"' in html
        # A West Coast calendar points at its state's list on the king-tide
        # page; Maine and Massachusetts are not on that page (0049).
        assert (f'href="/king-tides/#kt-{code}"' in html) == kt.on_hub(code)
    ca = (built / "king-tides/california/index.html").read_text(encoding="utf-8")
    assert "At none of the 16 stations does a run of the year's highest predicted tides peak in February 2027" in ca
    assert '<a href="/states/ca/">California tide times</a>' in ca
    wa = (built / "king-tides/washington/index.html").read_text(encoding="utf-8")
    assert "/states/wa/" not in wa  # not built here, so not linked
    assert "(some have two)" in wa
    # Links in: the king-tide pages, the state page, a king-tide station and
    # a station near one.
    en = (built / "king-tides/index.html").read_text(encoding="utf-8")
    es = (built / "es/king-tides/index.html").read_text(encoding="utf-8")
    for slug in ("washington", "oregon", "california"):
        assert f'href="/king-tides/{slug}/"' in en
        assert f'href="/king-tides/{slug}/" hreflang="en"' in es
    assert 'href="/king-tides/california/"' in (built / "states/ca/index.html").read_text(encoding="utf-8")
    assert "California king tides by month" in (built / "stations/9414290/index.html").read_text(encoding="utf-8")
    assert "King tides nearby" in (built / "stations/9410166/index.html").read_text(encoding="utf-8")
    assert "California king tides by month" in (built / "stations/9410166/index.html").read_text(encoding="utf-8")
    assert "king tides by month" not in (built / "stations/1612340/index.html").read_text(encoding="utf-8")


def _check_site() -> Any:
    spec = importlib.util.spec_from_file_location("check_site", Path(__file__).parent.parent / "scripts/check_site.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_check_site_catches_a_wrong_calendar(tmp_path: Path, built: Path) -> None:
    """Negative control: the gate's calendar check passes on the build and
    fails on a changed run, a missing month, a month whose absence is no
    longer said, and a missing page."""
    check = _check_site()
    site_dir = tmp_path / "site"
    shutil.copytree(built, site_dir)
    cat = load()
    assert check.check_king_calendar(site_dir, cat) == []

    ca = site_dir / "king-tides/california/index.html"
    html = ca.read_text(encoding="utf-8")
    sabotaged = html.replace(
        "9414290 2026-11-24 2026-11-26 2026-11-25 10:49", "9414290 2026-11-24 2026-11-26 2026-11-25 11:49"
    )
    sabotaged = sabotaged.replace('data-kt-cal-month="2027-01"', "")
    sabotaged = sabotaged.replace("stations does a run of the year's highest predicted tides peak in", "stations: 0")
    sabotaged = sabotaged.replace("<title>California king tides Nov 23–27:", "<title>California king tides Dec 21–26:")
    sabotaged = sabotaged.replace("next king tides are Nov 23–27, 2026", "next king tides are Nov 23–28, 2026")
    assert sabotaged.count("11:49") == html.count("11:49") + 1  # the sabotage applied
    assert 'data-kt-cal-month="2027-01"' not in sabotaged and "stations: 0" in sabotaged
    assert "<title>California king tides Dec 21–26:" in sabotaged and "are Nov 23–28, 2026" in sabotaged
    ca.write_text(sabotaged, encoding="utf-8")
    shutil.rmtree(site_dir / "king-tides/oregon")

    found = check.check_king_calendar(site_dir, cat)
    assert "king-tides/oregon/: no page" in found
    assert any(p.startswith("king-tides/california/: runs differ") and "11:49" in p for p in found)
    assert any(p.startswith("king-tides/california/: months") for p in found)
    assert "king-tides/california/: 1 month(s) without a run, not each said in words" in found
    assert any(p.startswith("king-tides/california/: title") and "Nov 23–27" in p for p in found)
    assert any(p.startswith("king-tides/california/: description") and "Nov 23–27, 2026" in p for p in found)
    assert not any(p.startswith("king-tides/washington/") for p in found)
    assert len(found) == 6
    # Without a king-tide station page to date the build, it says so.
    assert "king-tides: no king-tide station page to date the calendars' titles" in check.check_king_calendar(
        tmp_path / "empty", cat
    )


def test_calendar_rows_show_the_computed_numbers(built: Path, seasons: list[kt.StationSeason]) -> None:
    html = (built / "king-tides/california/index.html").read_text(encoding="utf-8")
    row = re.search(r'<tr data-kt-cal="9414290 2026-11-24 2026-11-26 2026-11-25 10:49">(.*?)</tr>', html, re.S)
    assert row is not None
    cells = re.sub(r"<[^>]+>", "|", row.group(1))
    sf = next(s for s in seasons if s.id == "9414290")
    peak = kt.series_peak(sf.series[0])
    assert f"{round(peak.height, 1):.1f} ft" in cells
    assert "Nov 24–26, 2026" in cells and "Nov 25, 2026, 10:49 AM" in cells
    assert re.search(r"\+\d\.\d ft", cells)


def _unbacked(seasons: list[kt.StationSeason], code: str, places: list[str]) -> list[str]:
    """Places a calendar page's title or description would name that are not
    a king-tide station's place or catalog region in that state."""
    cat = load()
    known = [s.place for s in seasons if s.state == code]
    regions = set()
    for s in seasons:
        st = cat.station(s.id)
        if s.state == code and st is not None and st.region:
            regions.add(st.region)
    return [p for p in places if p not in regions and not any(p in k for k in known)]


def test_search_copy_names_only_places_with_dates(seasons: list[kt.StationSeason]) -> None:
    """DECISIONS 0028: each calendar title and description names places the
    page has dates for, its state, and fits in 60 characters (0020)."""
    assert set(kt.CALENDAR_SEARCH) == set(kt.CALENDAR_STATES)
    for code, (name, _) in kt.CALENDAR_STATES.items():
        search = kt.CALENDAR_SEARCH[code]
        assert search["title"].startswith(f"{name} king tides 2026–27")
        assert len(search["title"]) <= 60
        assert _unbacked(seasons, code, search["places"]) == []
    assert "Puget Sound" in kt.CALENDAR_SEARCH["WA"]["places"]
    # The in-season titles' places (0045), too.
    assert kt.CALENDAR_SEARCH["WA"]["tail"] == "Seattle, Puget Sound"
    assert _unbacked(seasons, "WA", ["Seattle", "Puget Sound"]) == []
    assert _unbacked(seasons, "CA", ["San Francisco", "San Diego"]) == []
    # Negative control: a place with no king-tide station is caught.
    assert _unbacked(seasons, "OR", ["Astoria", "Portland"]) == ["Portland"]
    assert _unbacked(seasons, "WA", ["San Diego"]) == ["San Diego"]


def test_month_span(seasons: list[kt.StationSeason]) -> None:
    wa = kt.calendar(seasons, "WA")
    assert wa[0].span == ("2026-11-23", "2026-12-01", "2026-11-25", "2026-11-27")
    ca = kt.calendar(seasons, "CA")
    assert ca[0].span == ("2026-11-23", "2026-11-27", "2026-11-25", "2026-11-25")
    assert ca[3].span is None  # February 2027: no run, never an empty span


def test_answer_first_summary_and_links(built: Path, seasons: list[kt.StationSeason]) -> None:
    """The month summary comes before the first month's table and agrees with
    it; the king-tide pages define the term and link the calendars before the
    station lists; the home page links each calendar."""
    for code, (name, slug) in kt.CALENDAR_STATES.items():
        html = (built / "king-tides" / slug / "index.html").read_text(encoding="utf-8")
        glance = html.index(f"When are the king tides in {name}?")
        assert glance < html.index("data-kt-cal-month=") and glance < html.index('id="kt-safety"')
        for m in kt.calendar(seasons, code):
            key = f"{m.year}-{m.month:02d}"
            item = re.search(rf'<li data-kt-glance="{key}">(.*?)</li>', html, re.S)
            assert item is not None, key
            text = re.sub(r"<[^>]+>", "", item.group(1))
            if m.span is None:
                assert "no run of the year's highest predicted tides peaks this month" in text
            else:
                assert f'href="#m-{key}"' in item.group(1)
                assert f"Together the runs span {text.split(': ', 1)[1].split(',')[0]}" in html
        assert kt.ZONE_WORDS[kt.STATE_ZONES[code]] in html and "MLLW" in html
    ca = (built / "king-tides/california/index.html").read_text(encoding="utf-8")
    assert "February 2027: no run of the year's highest predicted tides peaks this month" in ca
    en = (built / "king-tides/index.html").read_text(encoding="utf-8")
    es = (built / "es/king-tides/index.html").read_text(encoding="utf-8")
    assert "is a popular, non-scientific name for the highest predicted tides" in en
    assert "It does not forecast storms, waves or flooding." in en
    assert "nombre popular, no científico" in es
    for page in (en, es):
        links = page.index("data-kt-calendars")
        assert links < page.index('id="kt-definition"') < page.index('id="kt-safety"')
        assert links < page.index('id="kt-stations"')
    home = (built / "index.html").read_text(encoding="utf-8")
    for slug in ("washington", "oregon", "california"):
        assert f'href="/king-tides/{slug}/"' in home


def test_titles_name_the_dates_in_season(seasons: list[kt.StationSeason]) -> None:
    """DECISIONS 0045: while a month's runs are in season, each calendar's
    title and description name that month's days, from the same span as the
    page's summary, and move on to the next month's once its last run ends;
    out of season, the season's. Every day of the season, titles fit in 60
    characters and descriptions in 155."""

    def head(code: str, day: str) -> tuple[str, str]:
        return site.king_calendar_head(code, kt.calendar(seasons, code), dt.date.fromisoformat(day), KC)

    assert head("WA", "2026-11-15") == (
        "Washington king tides Nov 23–Dec 1: Seattle, Puget Sound",
        # Search fix 1 with its 11-19 tail (0067).
        "Washington's next king tides are Nov 23–Dec 1, 2026. Seattle's highest: Nov 27, 7:39 AM, 12.7 ft above"
        " MLLW. Times for 10 places, Puget Sound to Neah Bay.",
    )
    assert head("OR", "2026-11-15")[0] == "Oregon coast king tides Nov 23–27, 2026: schedule by month"  # 0067
    assert head("CA", "2026-11-15")[0] == "California king tides Nov 23–27: San Francisco to San Diego"
    # Seattle's run lasts to Dec 1, so Washington keeps November's dates
    # through it; Oregon's ended Nov 27, so it names December's.
    # On Dec 1 only the runs still ahead (search fix 4, 0067).
    assert head("WA", "2026-12-01")[0] == "Washington king tides Nov 25–Dec 1: Seattle, Puget Sound"
    assert head("OR", "2026-11-28")[0] == "Oregon coast king tides Dec 21–26, 2026: schedule by month"
    assert head("WA", "2026-12-02")[0] == "Washington king tides Dec 8–30, 2026: Seattle, Puget Sound"
    assert head("WA", "2026-12-31")[0] == "Washington king tides Jan 18–27, 2027: Seattle, Puget Sound"
    # California has no February run, and in March no state has one coming up.
    season_ca = "California king tides 2026–27: San Francisco to San Diego"
    assert head("CA", "2027-01-24")[0] == season_ca
    assert head("CA", "2027-01-24")[1].startswith("Predicted king tides in California by month, Nov 2026 to Feb 2027")
    assert head("WA", "2027-03-15")[0] == "Washington king tides 2026–27: Seattle, Puget Sound, coast"
    # More than 30 days before a month's first run, the season's title.
    assert kt.calendar_now(kt.calendar(seasons, "WA"), dt.date(2026, 10, 23)) is None
    assert kt.calendar_now(kt.calendar(seasons, "WA"), dt.date(2026, 10, 24)) is not None
    day = dt.date(2026, 10, 1)
    while day <= dt.date(2027, 3, 31):
        for code in kt.CALENDAR_STATES:
            title, description = head(code, day.isoformat())
            assert len(title) <= site.TITLE_MAX and len(description) <= site.DESCRIPTION_MAX, (code, day)
            month = kt.calendar_now(kt.calendar(seasons, code), day)
            if month is not None and month.span is not None:
                # The month's runs still ahead (search fix 4, 0067).
                ahead = [u for u in month.runs if u.last >= day.isoformat()]
                span = (min(u.first for u in ahead), max(u.last for u in ahead))
                assert ktformat.fmt_range_short(*span, KC) in title, (code, day)
                # While a stretch is under way on the West Coast, the
                # description names it with "now" (0067, test_king_now_wording.py).
                now = kt.stretch_now(kt.calendar(seasons, code), day) if code in kt.NOW_DESCRIPTION_STATES else None
                first, last = (now.first, now.last) if now else span
                assert ktformat.fmt_range(first, last, "en", KC) in description, (code, day)
        day += dt.timedelta(days=1)


def test_hub_title_fits_and_rolls(seasons: list[kt.StationSeason]) -> None:
    """The king-tide page's English title is the longest of its titles that
    fits in 60 characters (0045); it names the months of the runs coming up
    (0015) and their days are in the description. Spanish is unchanged."""
    es = json.loads((Path(site.__file__).parent / "copy" / "king_tides.json").read_text(encoding="utf-8"))["es"]

    def head(day: str, lang: str = "en") -> tuple[str, str]:
        today = dt.date.fromisoformat(day)
        # The king-tide page's own stations: not Maine's or Massachusetts's (0049).
        up = kt.coming_up([s for s in seasons if kt.on_hub(s.state)], today)
        span, _ = site.king_spans(up, today)
        return site.king_hub_head(lang, KC if lang == "en" else es, up, kt.months(up, today), span, day)

    assert head("2026-11-15") == (
        "King tides November 2026: Washington, Oregon and California",
        "Next king tides: Washington Nov 23–Dec 1, Oregon and California Nov 23–27, 2026. Day, time and height"
        " at 31 NOAA stations.",  # one range per state (0067)
    )
    assert head("2026-11-28")[0] == "King tides November and December 2026: WA, OR and CA"
    assert head("2026-12-02")[0] == "King tides December 2026: Washington, Oregon and California"
    assert head("2026-12-02")[1].startswith(
        "Next king tides: Washington Dec 8–30, Oregon and California Dec 21–26, 2026."
    )
    assert head("2027-03-15")[0] == "King tides 2026–27: Washington, Oregon and California dates"
    assert head("2026-11-15", "es")[0] == (
        "Mareas reales (king tides) noviembre de 2026: WA, OR y CA, fechas y horas | Tide Hours"
    )
    day = dt.date(2026, 10, 1)
    while day <= dt.date(2027, 10, 31):
        title, description = head(day.isoformat())
        assert len(title) <= site.TITLE_MAX and len(description) <= site.DESCRIPTION_MAX, day
        day += dt.timedelta(days=1)
