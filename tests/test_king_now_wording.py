"""The king-tide wording approved for the Dec 17 pull request (docs/DECISIONS.md
0067): search fixes 1 to 5 of 2026-11-17 with their 2026-11-19 amendments
(growth/tidehours-search-fixes-2026-12), and D2 to D6 of 2026-11-22
(growth/king-tides-january-2027/CTR-2026-11-22.md, option A each). Where they
overlap, the 11-22 text.

- Fix 1: the West Coast calendars' descriptions name the next run and one
  place's highest tide in it, ending with the 11-19 tails ("Times for 10
  places, Puget Sound to Neah Bay."; "… on the Oregon coast.").
- Fix 2: "{state} king tide schedule 2026–2027, by month"; the hub's H1
  "King tides 2026–2027 on the West Coast" and H2 "When is the next king
  tide? {dates}".
- Fix 4: the titles name only the month's runs still ahead.
- Fix 5: each English hub state line links on to its state's calendar.

- D2: the Washington, Oregon and California calendars' descriptions say
  "{state} king tides now: …" while one of the page's own stretches of
  king-tide days is under way on the state's clock, and "{state}'s next king
  tides are …" otherwise. Maine and Massachusetts are unchanged.
- D3: the English king-tide page's description gives one date range per
  state: "King tides now: …" while king tides are under way (only the states
  with runs under way), "Next king tides: …" before. Spanish is unchanged.
- D4: Oregon's in-season title is "Oregon coast king tides {dates}: schedule
  by month".
- D5: California's title is unchanged.
- D6: the hub's Prints section comes right after the three state lines,
  before the places' table (test_king_shop_link.py holds it word for word).

Pinned to Dec 17 (before the December run), every day of the Dec 20-30 run,
Jan 5 (between runs) and every day of the Jan 18-27 run, in English and, on
the king-tide page, Spanish. Two builds (Dec 21 and Jan 25, at the daily
build's 11:20 UTC) read the words back from the pages."""

from __future__ import annotations

import dataclasses
import datetime as dt
import json
import re
from pathlib import Path

import pytest

from tidehours import cli, htmlq, ktformat, site
from tidehours import kingtides as kt
from tidehours.catalog import DATA_DIR, load

COPY = json.loads((Path(site.__file__).parent / "copy" / "king_tides.json").read_text(encoding="utf-8"))
KC, ES = COPY["en"], COPY["es"]
URL = "https://www.etsy.com/shop/TideHours"
WEST = ("WA", "OR", "CA")
NAMES = {"WA": "Washington", "OR": "Oregon", "CA": "California", "ME": "Maine", "MA": "Massachusetts"}
# The standing wording rules for tide copy, checked on every new string.
BANNED = re.compile(r"\b(fish\w*|boat\w*|surf\w*|clam\w*|tide[ -]?pool\w*|swim\w*|div(e|es|ed|ing))\b", re.I)

DEC_RUN = [dt.date(2026, 12, 20) + dt.timedelta(days=i) for i in range(11)]  # Dec 20-30
JAN_RUN = [dt.date(2027, 1, 18) + dt.timedelta(days=i) for i in range(10)]  # Jan 18-27
PINNED = [dt.date(2026, 12, 17), *DEC_RUN, dt.date(2027, 1, 5), *JAN_RUN]
SAMPLES = ["2026-12-17", "2026-12-21", "2026-12-28", "2027-01-05", "2027-01-25"]

WA_TAIL = " Times for 10 places, Puget Sound to Neah Bay."
OR_TAIL = " Times and heights for 5 places on the Oregon coast."
CA_TAIL = " Times and heights for 16 places."
WA_TITLE = "Washington king tides {}: Seattle, Puget Sound"
OR_TITLE = "Oregon coast king tides {}: schedule by month"
CA_TITLE = "California king tides {}: San Francisco to San Diego"
SEATTLE_DEC = " Seattle's highest: Dec 26, 7:22 AM, 13.0 ft above MLLW."
SEATTLE_JAN = " Seattle's highest: Jan 25, 7:15 AM, 13.1 ft above MLLW."
NEWPORT_DEC = " Newport's highest: Dec 24, 11:39 AM, 10.6 ft above MLLW."
NEWPORT_JAN = " Newport's highest: Jan 22, 11:34 AM, 10.4 ft above MLLW."
SF_DEC = " San Francisco's highest: Dec 24, 10:37 AM, 7.2 ft above MLLW."
SF_JAN = " San Francisco's highest: Jan 21, 9:39 AM, 7.1 ft above MLLW."

# (day, state): (title, description), exactly: search fixes 1 and 4 with
# their 11-19 tails, and D2 and D4 (the approved strings of
# CTR-2026-11-22.md and the search-fixes plan).
CALENDARS: dict[tuple[str, str], tuple[str, str]] = {
    # Dec 17: Washington's Dec 8-16 runs are over, so Dec 20-30 (fix 4).
    ("2026-12-17", "WA"): (
        WA_TITLE.format("Dec 20–30, 2026"),
        "Washington's next king tides are Dec 20–30, 2026." + SEATTLE_DEC + WA_TAIL,
    ),
    ("2026-12-17", "OR"): (
        OR_TITLE.format("Dec 21–26, 2026"),
        "Oregon's next king tides are Dec 21–26, 2026." + NEWPORT_DEC + OR_TAIL,
    ),
    ("2026-12-17", "CA"): (
        CA_TITLE.format("Dec 21–26"),
        "California's next king tides are Dec 21–26, 2026." + SF_DEC + CA_TAIL,
    ),
    ("2026-12-20", "WA"): (
        WA_TITLE.format("Dec 20–30, 2026"),
        "Washington king tides now: Dec 20–30, 2026." + SEATTLE_DEC + WA_TAIL,
    ),
    ("2026-12-20", "OR"): (
        OR_TITLE.format("Dec 21–26, 2026"),
        "Oregon's next king tides are Dec 21–26, 2026." + NEWPORT_DEC + OR_TAIL,
    ),
    ("2026-12-21", "WA"): (
        WA_TITLE.format("Dec 20–30, 2026"),
        "Washington king tides now: Dec 20–30, 2026." + SEATTLE_DEC + WA_TAIL,
    ),
    ("2026-12-21", "OR"): (
        OR_TITLE.format("Dec 21–26, 2026"),
        "Oregon king tides now: Dec 21–26, 2026." + NEWPORT_DEC + OR_TAIL,
    ),
    ("2026-12-21", "CA"): (
        CA_TITLE.format("Dec 21–26"),
        "California king tides now: Dec 21–26, 2026." + SF_DEC + CA_TAIL,
    ),
    # Dec 28: the title names only Washington's runs still ahead (fix 4); the
    # description, the stretch under way (D2), as the Next line does.
    ("2026-12-28", "WA"): (
        WA_TITLE.format("Dec 22–30, 2026"),
        "Washington king tides now: Dec 20–30, 2026." + SEATTLE_DEC + WA_TAIL,
    ),
    ("2026-12-28", "OR"): (
        OR_TITLE.format("Jan 19–24, 2027"),
        "Oregon's next king tides are Jan 19–24, 2027." + NEWPORT_JAN + OR_TAIL,
    ),
    ("2026-12-28", "CA"): (
        CA_TITLE.format("Jan 19–23"),
        "California's next king tides are Jan 19–23, 2027." + SF_JAN + CA_TAIL,
    ),
    ("2027-01-05", "WA"): (
        WA_TITLE.format("Jan 18–27, 2027"),
        "Washington's next king tides are Jan 18–27, 2027." + SEATTLE_JAN + WA_TAIL,
    ),
    ("2027-01-05", "OR"): (
        OR_TITLE.format("Jan 19–24, 2027"),
        "Oregon's next king tides are Jan 19–24, 2027." + NEWPORT_JAN + OR_TAIL,
    ),
    ("2027-01-05", "CA"): (
        CA_TITLE.format("Jan 19–23"),
        "California's next king tides are Jan 19–23, 2027." + SF_JAN + CA_TAIL,
    ),
    ("2027-01-18", "WA"): (
        WA_TITLE.format("Jan 18–27, 2027"),
        "Washington king tides now: Jan 18–27, 2027." + SEATTLE_JAN + WA_TAIL,
    ),
    ("2027-01-19", "OR"): (
        OR_TITLE.format("Jan 19–24, 2027"),
        "Oregon king tides now: Jan 19–24, 2027." + NEWPORT_JAN + OR_TAIL,
    ),
    ("2027-01-19", "CA"): (
        CA_TITLE.format("Jan 19–23"),
        "California king tides now: Jan 19–23, 2027." + SF_JAN + CA_TAIL,
    ),
    ("2027-01-25", "WA"): (
        WA_TITLE.format("Jan 18–27, 2027"),
        "Washington king tides now: Jan 18–27, 2027." + SEATTLE_JAN + WA_TAIL,
    ),
    # Oregon's January run ended Jan 24: its February run is next.
    ("2027-01-25", "OR"): (
        OR_TITLE.format("Feb 18–21, 2027"),
        "Oregon's next king tides are Feb 18–21, 2027. Newport's highest: Feb 20, 11:28 AM, 9.7 ft above MLLW."
        + OR_TAIL,
    ),
    # California has no February run: the season's title and description.
    ("2027-01-25", "CA"): (
        "California king tides 2026–27: San Francisco to San Diego",
        "Predicted king tides in California by month, Nov 2026 to Feb 2027: Crescent City, San Francisco Bay,"
        " Monterey, Los Angeles and San Diego.",
    ),
}

# The English king-tide page's description, exactly (D3).
NOAA = " Day, time and height at {} NOAA stations."
HUB: dict[str, str] = {
    "2026-12-17": "Next king tides: Washington Dec 20–30, Oregon and California Dec 21–26, 2026." + NOAA.format(31),
    "2026-12-20": "King tides now: Washington Dec 20–30, Oregon and California Dec 21–26, 2026." + NOAA.format(31),
    "2026-12-21": "King tides now: Washington Dec 20–30, Oregon and California Dec 21–26, 2026." + NOAA.format(31),
    "2026-12-26": "King tides now: Washington Dec 21–30, Oregon and California Dec 21–26, 2026." + NOAA.format(31),
    # Oregon's and California's December runs ended Dec 26: never "now" for
    # their January dates.
    "2026-12-27": "King tides now: Washington Dec 22–30, 2026." + NOAA.format(31),
    "2026-12-28": "King tides now: Washington Dec 22–30, 2026." + NOAA.format(31),
    "2026-12-30": "King tides now: Washington Dec 24–30, 2026." + NOAA.format(31),
    "2027-01-05": (
        "Next king tides: Washington Jan 18–27, Oregon Jan 19–24, California Jan 19–23, 2027." + NOAA.format(31)
    ),
    "2027-01-18": (
        "King tides now: Washington Jan 18–27, Oregon Jan 19–24, California Jan 19–23, 2027." + NOAA.format(31)
    ),
    "2027-01-24": "King tides now: Washington Jan 18–27, Oregon Jan 19–24, 2027." + NOAA.format(12),
    "2027-01-25": "King tides now: Washington Jan 18–27, 2027." + NOAA.format(12),
}


@pytest.fixture(scope="module")
def seasons() -> list[kt.StationSeason]:
    raw = json.loads((DATA_DIR / "datums.json").read_text(encoding="utf-8"))["datums"]
    datums = {k: v["mhhwAboveMllwFt"] for k, v in raw.items()}
    return kt.season(load(), datums) + kt.season(load(), datums, stations=kt.EAST_STATIONS)


def calendar_head(seasons: list[kt.StationSeason], code: str, day: dt.date) -> tuple[str, str]:
    return site.king_calendar_head(code, kt.calendar(seasons, code), day, KC)


def hub_head(seasons: list[kt.StationSeason], day: dt.date, lang: str = "en") -> tuple[str, str]:
    up = kt.coming_up([s for s in seasons if kt.on_hub(s.state)], day)
    span, _ = site.king_spans(up, day)
    return site.king_hub_head(lang, KC if lang == "en" else ES, up, kt.months(up, day), span, day.isoformat())


@pytest.mark.parametrize(("day", "code"), sorted(CALENDARS))
def test_calendar_heads_at_pinned_dates(seasons: list[kt.StationSeason], day: str, code: str) -> None:
    assert calendar_head(seasons, code, dt.date.fromisoformat(day)) == CALENDARS[(day, code)]


@pytest.mark.parametrize("day", PINNED, ids=str)
def test_now_only_while_the_pages_own_stretch_is_under_way(seasons: list[kt.StationSeason], day: dt.date) -> None:
    """D2: "now" and the stretch's own days while it is under way; "next"
    and the month's days otherwise. Never the month's span with "now"."""
    for code in WEST:
        months = kt.calendar(seasons, code)
        title, description = calendar_head(seasons, code, day)
        now = kt.stretch_now(months, day)
        if now is not None:
            dates = ktformat.fmt_range(now.first, now.last, "en", KC)
            assert description.startswith(f"{NAMES[code]} king tides now: {dates}"), (code, day)
        else:
            # The next run's days, or out of season (California after Jan 23) the season's.
            assert description.startswith((f"{NAMES[code]}'s next king tides are ", "Predicted king tides ")), (
                code,
                day,
            )
            assert " now" not in description, (code, day)
        assert len(title) <= site.TITLE_MAX and len(description) <= site.DESCRIPTION_MAX, (code, day)
        assert BANNED.search(title + " " + description) is None, (code, day)
    # Washington's Dec 8-16 stretch is over by Dec 17, so its month span never
    # follows "now".
    assert all("now: Dec 8" not in calendar_head(seasons, "WA", d)[1] for d in PINNED)


def test_now_every_day_of_the_season(seasons: list[kt.StationSeason]) -> None:
    """Every day from October 2026 to March 2027: the West Coast calendars say
    "now" exactly on the days of their own stretches, and Maine and
    Massachusetts never do."""
    day = dt.date(2026, 10, 1)
    nows = {code: 0 for code in WEST}
    while day <= dt.date(2027, 3, 31):
        for code in kt.CALENDAR_STATES:
            _, description = calendar_head(seasons, code, day)
            under_way = code in WEST and kt.stretch_now(kt.calendar(seasons, code), day) is not None
            assert (" king tides now: " in description) == under_way, (code, day)
            if code in WEST:
                nows[code] += under_way
        day += dt.timedelta(days=1)
    # The negative control: the check above is not vacuous.
    assert all(n > 0 for n in nows.values()), nows


def test_stretch_now_includes_its_first_and_last_days(seasons: list[kt.StationSeason]) -> None:
    wa = kt.calendar(seasons, "WA")
    assert kt.stretch_now(wa, dt.date(2026, 12, 19)) is None
    for day in (dt.date(2026, 12, 20), dt.date(2026, 12, 30)):
        now = kt.stretch_now(wa, day)
        assert now is not None and (now.first, now.last) == ("2026-12-20", "2026-12-30")
    assert kt.stretch_now(wa, dt.date(2026, 12, 31)) is None
    assert kt.stretch_now(wa, dt.date(2026, 12, 17)) is None  # Dec 8-16 is over


def test_oregon_title_says_oregon_coast_and_california_is_unchanged(seasons: list[kt.StationSeason]) -> None:
    """D4 and D5, on every day of the season."""
    day = dt.date(2026, 10, 1)
    while day <= dt.date(2027, 3, 31):
        for code in WEST:
            title, _ = calendar_head(seasons, code, day)
            month = kt.calendar_now(kt.calendar(seasons, code), day)
            if month is None or month.span is None:
                season = kt.CALENDAR_SEARCH[code]["title"]
                assert title in (season, f"{season} | Tide Hours"), (code, day)
            elif code == "OR":
                assert title.startswith("Oregon coast king tides ") and title.endswith(": schedule by month"), day
            else:
                assert title.startswith(f"{NAMES[code]} king tides "), (code, day)
        day += dt.timedelta(days=1)
    assert calendar_head(seasons, "CA", dt.date(2026, 12, 17))[0].endswith(": San Francisco to San Diego")


@pytest.mark.parametrize("day", sorted(HUB))
def test_hub_description_at_pinned_dates(seasons: list[kt.StationSeason], day: str) -> None:
    _, description = hub_head(seasons, dt.date.fromisoformat(day))
    assert description == HUB[day]
    assert len(description) <= site.DESCRIPTION_MAX and BANNED.search(description) is None


@pytest.mark.parametrize("day", PINNED, ids=str)
def test_hub_description_says_now_only_for_states_under_way(seasons: list[kt.StationSeason], day: dt.date) -> None:
    """D3: "now" exactly while king tides are under way, naming only the
    states with runs under way; the Spanish description is the one it was,
    with the heading's dates."""
    up = kt.coming_up([s for s in seasons if kt.on_hub(s.state)], day)
    now = site.king_under_way(up, day)
    _, description = hub_head(seasons, day)
    assert description.startswith("King tides now: " if now else "Next king tides: "), day
    named = {code for code in WEST if NAMES[code] in description}
    assert named == {u.season.state for u in (now or up)}, day
    span, _ = site.king_spans(up, day)
    assert span is not None
    es_range = ktformat.fmt_range(span.first, span.last, "es", ES)
    assert hub_head(seasons, day, "es")[1] == ktformat.fill(ES["descriptionNext"], range=es_range, count=str(len(up)))


def test_hub_description_every_day_fits_and_never_falls_back(seasons: list[kt.StationSeason]) -> None:
    day = dt.date(2026, 10, 1)
    while day <= dt.date(2027, 10, 31):
        up = kt.coming_up([s for s in seasons if kt.on_hub(s.state)], day)
        _, description = hub_head(seasons, day)
        assert len(description) <= site.DESCRIPTION_MAX, day
        if up:
            assert description == site.king_hub_states(KC, up, day), day
        day += dt.timedelta(days=1)


def test_one_range_per_state_merges_only_equal_ranges(seasons: list[kt.StationSeason]) -> None:
    """Oregon and California share a range only when theirs are equal, and
    the year is said once only when every range is in one year."""
    jan = kt.coming_up([s for s in seasons if kt.on_hub(s.state)], dt.date(2027, 1, 5))
    assert "Oregon Jan 19–24, California Jan 19–23, 2027." in site.king_hub_states(KC, jan, dt.date(2027, 1, 5))
    # A run across the new year names each year.
    moved = [
        kt.Upcoming(
            u.season,
            [
                dataclasses.replace(d, date=(dt.date(2026, 12, 30) + dt.timedelta(days=i)).isoformat())
                for i, d in enumerate(u.run)
            ],
        )
        if u.season.state == "WA"
        else u
        for u in kt.coming_up([s for s in seasons if kt.on_hub(s.state)], dt.date(2026, 12, 17))
    ]
    words = site.king_hub_states(KC, moved, dt.date(2026, 12, 17))
    assert words.startswith("Next king tides: Washington Dec 30, 2026–Jan "), words
    assert ", 2027, Oregon and California Dec 21–26, 2026. Day, time and height at 31 NOAA stations." in words, words


LEAD = {"WA": ("9447130", "Seattle"), "OR": ("9435380", "Newport"), "CA": ("9414290", "San Francisco")}


@pytest.mark.parametrize("day", PINNED, ids=str)
def test_the_named_highest_tide_is_the_places_own(seasons: list[kt.StationSeason], day: dt.date) -> None:
    """Fix 1: the place's highest tide is its own run's peak, in the days the
    description names, with the page's count of places and its datum."""
    for code in WEST:
        months = kt.calendar(seasons, code)
        _, description = calendar_head(seasons, code, day)
        sid, place = LEAD[code]
        m = re.search(rf"{place}'s highest: (\w+ \d+), (\d+:\d+ [AP]M), (\d+\.\d) ft above MLLW\.", description)
        if m is None:
            assert "Predicted king tides" in description, (code, day)  # out of season
            continue
        runs = [u for mo in months for u in mo.runs if u.season.id == sid]
        assert any(
            m.groups()
            == (
                ktformat.fmt_range_short(u.peak.date, u.peak.date, KC),
                ktformat.fmt_time(u.peak.time, "en"),
                f"{u.peak.height:.1f}",
            )
            and ktformat.fmt_range_short(u.peak.date, u.peak.date, KC) in description
            for u in runs
        ), (code, day)
        count = len({u.season.id for mo in months for u in mo.runs})
        assert f" {count} places" in description, (code, day)
    assert [len({u.season.id for mo in kt.calendar(seasons, c) for u in mo.runs}) for c in WEST] == [10, 5, 16]
    for code, (sid, place) in LEAD.items():
        assert kt.CALENDAR_SEARCH[code]["lead_station"] == sid and kt.CALENDAR_SEARCH[code]["lead_place"] == place
        # The named place is the lead station's own place.
        assert any(s.id == sid and s.state == code and place in s.place for s in seasons), code


def test_titles_name_only_runs_still_ahead(seasons: list[kt.StationSeason]) -> None:
    """Fix 4, every day of the season: the title's dates are those of the
    month's runs that have not ended."""
    day = dt.date(2026, 10, 1)
    while day <= dt.date(2027, 3, 31):
        for code in kt.CALENDAR_STATES:
            months = kt.calendar(seasons, code)
            month = kt.calendar_now(months, day)
            title, _ = calendar_head(seasons, code, day)
            ahead = [u for u in month.runs if u.last >= day.isoformat()] if month is not None else []
            if ahead:
                first, last = min(u.first for u in ahead), max(u.last for u in ahead)
                assert ktformat.fmt_range_short(first, last, KC) in title, (code, day)
        day += dt.timedelta(days=1)
    assert "Dec 8" not in calendar_head(seasons, "WA", dt.date(2026, 12, 17))[0]
    assert calendar_head(seasons, "WA", dt.date(2026, 12, 2))[0] == WA_TITLE.format("Dec 8–30, 2026")


@pytest.mark.parametrize("day", SAMPLES)
def test_sample_dates_read_as_approved(seasons: list[kt.StationSeason], day: str) -> None:
    """The five dates of the hand-back table, every page."""
    today = dt.date.fromisoformat(day)
    for code in WEST:
        assert calendar_head(seasons, code, today) == CALENDARS[(day, code)], (day, code)
    assert hub_head(seasons, today)[1] == HUB[day]


def test_new_strings_break_no_wording_rule() -> None:
    new = [KC["descriptionNow"], KC["descriptionSoon"], KC["next"]["headingSoon"], KC["next"]["stateCalendar"]]
    new += [KC["heading"], *(str(v) for code in WEST for v in kt.CALENDAR_SEARCH[code].values())]
    assert all(BANNED.search(w) is None for w in new)
    assert BANNED.search("tide pools at dawn") is not None  # the check can fail


# The two builds read back: Dec 21 (every state under way) and Jan 25 (only
# Washington under way), with the shop on, West Coast only.
_built: dict[str, Path] = {}


def built(tmp_path_factory: pytest.TempPathFactory, day: str) -> Path:
    if day not in _built:
        out = tmp_path_factory.mktemp(f"wording-{day}")
        argv = ["--out", str(out), "--now", f"{day}T11:20:00Z", "--states", "CA,OR,WA", "--print-shop-url", URL]
        assert cli.main(argv) == 0
        _built[day] = out
    return _built[day]


def head_of(page: Path) -> tuple[str, str]:
    els = htmlq.read(page.read_text(encoding="utf-8"))
    title = next(el.text for el in els if el.tag == "title")
    description = htmlq.meta(els, "description")
    og = next((el.attrs.get("content") for el in els if el.attrs.get("property") == "og:description"), None)
    assert description is not None and og == description
    return title, description


@pytest.mark.parametrize("day", ["2026-12-21", "2027-01-25"])
def test_built_pages_carry_the_words(
    tmp_path_factory: pytest.TempPathFactory, seasons: list[kt.StationSeason], day: str
) -> None:
    out = built(tmp_path_factory, day)
    today = dt.date.fromisoformat(day)
    assert head_of(out / "king-tides/index.html")[1] == HUB[day]
    assert head_of(out / "es/king-tides/index.html")[1] == hub_head(seasons, today, "es")[1]
    assert head_of(out / "es/king-tides/index.html")[1].startswith("Mareas reales en la costa oeste, ")
    for code in WEST:
        title, description = head_of(out / kt.calendar_path(code) / "index.html")
        assert (title, description) == calendar_head(seasons, code, today), (day, code)
        if (day, code) in CALENDARS:
            assert (title, description) == CALENDARS[(day, code)], (day, code)


@pytest.mark.parametrize("day", ["2026-12-21", "2027-01-25"])
def test_built_headings_and_state_links(tmp_path_factory: pytest.TempPathFactory, day: str) -> None:
    """Fix 2 with its 11-19 season, and fix 5, on the built pages. Spanish,
    Maine and Massachusetts are unchanged."""
    out = built(tmp_path_factory, day)
    for code in WEST:
        els = htmlq.read((out / kt.calendar_path(code) / "index.html").read_text(encoding="utf-8"))
        assert [el.text for el in htmlq.tagged(els, "h1")] == [f"{NAMES[code]} king tide schedule 2026–2027, by month"]
    en = htmlq.read((out / "king-tides/index.html").read_text(encoding="utf-8"))
    assert [el.text for el in htmlq.tagged(en, "h1")] == ["King tides 2026–2027 on the West Coast"]
    h2 = next(el.text for el in en if el.tag == "h2" and el.attrs.get("id") == "kt-next")
    assert h2.startswith("King tides now: ")  # both builds are during a run; before one, see test_king_hub_dates.py
    links = [(el.attrs["href"], el.text) for el in htmlq.marked(en, "data-kt-state-calendar", "a")]
    # One per state line: on Jan 25 California has no run coming up, so no line.
    lined = [c for c in WEST if any(href == f"#kt-{c}" for el in en if el.tag == "li" for href, _ in el.links[:1])]
    assert lined == (list(WEST) if day == "2026-12-21" else ["WA", "OR"])
    assert links == [(f"/{kt.calendar_path(c)}", f"{NAMES[c]} king tide schedule by month") for c in lined]
    for li in [el for el in en if el.tag == "li" and el.links and el.links[0][0].startswith("#kt-")]:
        assert li.text.endswith(" king tide schedule by month") and len(li.links) == 2
    es = htmlq.read((out / "es/king-tides/index.html").read_text(encoding="utf-8"))
    assert htmlq.marked(es, "data-kt-state-calendar") == []
    assert [el.text for el in htmlq.tagged(es, "h1")] == [ES["heading"]] and "2026–2027" not in ES["heading"]


@pytest.mark.parametrize("day", ["2026-12-21", "2027-01-25"])
def test_built_hub_prints_follow_the_state_lines(tmp_path_factory: pytest.TempPathFactory, day: str) -> None:
    """D6 on the built pages: English Prints between the state lines and the
    table; the Spanish page still has none, and its table follows its state
    lines."""
    out = built(tmp_path_factory, day)
    en = (out / "king-tides/index.html").read_text(encoding="utf-8")
    lines_end = en.index("</section>", en.index('<section class="callout kt-next"'))
    assert lines_end < en.index('<section class="print-shop"') < en.index('<tr data-kt-next="')
    es = (out / "es/king-tides/index.html").read_text(encoding="utf-8")
    assert 'class="print-shop"' not in es
    assert es.index('<section class="callout kt-next"') < es.index('<tr data-kt-next="')
