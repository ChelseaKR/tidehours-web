"""The king-tide calendar feeds (docs/DECISIONS.md 0081).

Every feed is parsed here with the `icalendar` library, a real RFC 5545
parser that shares nothing with kingfeeds.render, and with kingfeeds.read,
the strict reader the gate uses. The events are held to the days and runs
kingtides computes, to the minute and in the station's own zone, on both
sides of each daylight-saving change and inside the hour that repeats when
clocks go back. The gate's rule (kingfeeds_check) has a negative control for
each thing it claims, each asserting the sabotage changed the build.
"""

from __future__ import annotations

import datetime as dt
import re
import shutil
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import icalendar
import pytest

from tidehours import cli, kingfeeds, kingfeeds_check, kingtides, site
from tidehours.catalog import Catalog, load

NOW = "2026-12-17T11:20:00Z"
BASE = "https://tidehours.com/"
PACIFIC = ZoneInfo("America/Los_Angeles")
EASTERN = ZoneInfo("America/New_York")
FEED_P = re.compile(r'[ ]*<p[^>]*\bdata-kt-feed="[^"]*"[^>]*>.*?</p>\n', re.S)
# The standing wording rules for tide copy, and no urgency or claim.
BANNED = re.compile(
    r"\b(fish\w*|boat\w*|surf\w*|clam\w*|tide[ -]?pool\w*|swim\w*|div(e|es|ed|ing)|snorkel\w*|kayak\w*|"
    r"hurry|today only|last chance|limited|don't miss|act fast|safe\w*|danger\w*|best|official)\b|[$%★!]",
    re.I,
)


@pytest.fixture(scope="module")
def cat() -> Catalog:
    return load()


@pytest.fixture(scope="module")
def kt(cat: Catalog) -> dict[str, Any]:
    return site.king_tide_context(cat)


@pytest.fixture(scope="module")
def feeds(cat: Catalog, kt: dict[str, Any]) -> list[kingfeeds.Feed]:
    return kingfeeds.feeds(cat, kt, BASE)


@pytest.fixture(scope="module")
def on(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("feeds-on")
    assert cli.main(["--out", str(out), "--now", NOW, "--states", "WA,ME", "--king-feeds"]) == 0
    return out


@pytest.fixture(scope="module")
def off(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("feeds-off")
    assert cli.main(["--out", str(out), "--now", NOW, "--states", "WA,ME"]) == 0
    return out


def utc(year: int, month: int, day: int, hour: int, minute: int) -> int:
    return int(dt.datetime(year, month, day, hour, minute, tzinfo=dt.UTC).timestamp())


def by_path(feeds: list[kingfeeds.Feed], path: str) -> kingfeeds.Feed:
    return next(f for f in feeds if f.path == path)


# ---- the writer ----------------------------------------------------------


def test_a_fold_is_at_most_75_octets_and_never_splits_a_character() -> None:
    line = "DESCRIPTION:" + "Nov 25–Dec 1 · " * 30
    parts = kingfeeds.fold(line)
    assert len(parts) > 1
    assert all(len(p.encode("utf-8")) <= 75 for p in parts)
    assert all(p.startswith(" ") for p in parts[1:])
    assert parts[0] + "".join(p[1:] for p in parts[1:]) == line
    assert kingfeeds.fold("SHORT:line") == ["SHORT:line"]


def test_text_is_escaped_and_reads_back() -> None:
    text = "Seattle, WA; 12.4 ft\nback\\slash"
    assert kingfeeds.escape(text) == "Seattle\\, WA\\; 12.4 ft\\nback\\\\slash"
    assert kingfeeds.unescape(kingfeeds.escape(text)) == text
    assert kingfeeds.unescape("bare, comma") is None
    assert kingfeeds.unescape("bare; semicolon") is None
    assert kingfeeds.unescape("bad \\x escape") is None


def test_webcal_address() -> None:
    assert kingfeeds.webcal(BASE, "king-tides/oregon.ics") == "webcal://tidehours.com/king-tides/oregon.ics"
    assert kingfeeds.webcal("http://127.0.0.1:8000/", "a.ics") == "webcal://127.0.0.1:8000/a.ics"


# ---- daylight saving -----------------------------------------------------


def test_the_hour_that_repeats_when_clocks_go_back(cat: Catalog) -> None:
    """On 2026-11-01 the hour from 1:00 to 2:00 AM happens twice in the US.
    Cape Cod Canal's high tide is at 1:24 AM in the second one (EST, 06:24
    UTC) and Fall River's at 1:33 AM in the first (EDT, 05:33 UTC). The wall
    time alone cannot tell them apart: converting Cape Cod Canal's 1:24 the
    usual way gives 05:24 UTC, an hour early."""
    canal = kingfeeds.instants(cat, "8447270", "America/New_York")
    river = kingfeeds.instants(cat, "8447386", "America/New_York")
    assert canal[("2026-11-01", "01:24")] == utc(2026, 11, 1, 6, 24)
    assert river[("2026-11-01", "01:33")] == utc(2026, 11, 1, 5, 33)
    naive = int(dt.datetime(2026, 11, 1, 1, 24, tzinfo=EASTERN).timestamp())
    assert naive == utc(2026, 11, 1, 5, 24) != canal[("2026-11-01", "01:24")]


def test_both_sides_of_each_change(cat: Catalog, kt: dict[str, Any], feeds: list[kingfeeds.Feed]) -> None:
    """Winter events are on standard time and summer events on daylight
    time, in the instant and in the words. San Diego's and Seattle's are the
    feeds' own events; Boston's summer high is not in a feed (its state feed
    is November to February), so it is read from `instants`."""
    seattle = {e.uid: e for e in by_path(feeds, "king-tides/stations/9447130.ics").events}
    winter = seattle["king-tide-9447130-20261125@tidehours.com"]
    assert winter.start == utc(2026, 11, 25, 13, 57)  # 5:57 AM PST, UTC-8
    assert winter.summary == "Predicted king tide, Seattle: 12.4 ft at 5:57 AM PST"
    san_diego = {e.uid: e for e in by_path(feeds, "king-tides/stations/9410170.ics").events}
    summer = san_diego["king-tide-9410170-20270702@tidehours.com"]
    assert summer.start == utc(2027, 7, 3, 3, 22)  # 8:22 PM PDT, UTC-7, the next day in UTC
    assert summer.summary == "Predicted king tide, San Diego: 7.2 ft at 8:22 PM PDT"
    boston = kingfeeds.instants(cat, "8443970", "America/New_York")
    assert boston[("2027-07-03", "23:14")] == utc(2027, 7, 4, 3, 14)  # EDT, UTC-4
    mass = by_path(feeds, "king-tides/massachusetts.ics")
    assert mass.events and all(" EST" in e.summary for e in mass.events)
    # Every event of every feed, read back from UTC into its station's zone,
    # is the day and minute kingtides computed, with that day's abbreviation.
    seasons = {s.id: s for s in kt["calendar_seasons"]}
    seen = set()
    for feed in feeds:
        for e in feed.events:
            sid = e.uid.split("@")[0].split("-")[-2]
            station = cat.station(sid)
            assert station is not None
            local = dt.datetime.fromtimestamp(e.start, ZoneInfo(station.tz))
            days = {d.date: d for run in seasons[sid].series for d in run}
            assert days[local.date().isoformat()].time == local.strftime("%H:%M"), e.uid
            assert f" {local:%Z}" in e.summary
            seen.add(local.strftime("%Z"))
    assert seen == {"PST", "PDT", "EST"}


def test_an_unknown_time_is_an_error_never_a_guess(cat: Catalog, kt: dict[str, Any]) -> None:
    season = kt["seasons"][0]
    wrong = kingtides.StationSeason(
        season.state,
        season.id,
        season.place,
        season.noaa_name,
        season.mhhw_ft,
        [[kingtides.Day("2026-12-25", "03:33", 9.999)]],
    )
    with pytest.raises(kingfeeds.FeedError, match="no high tide"):
        kingfeeds.station_feed(cat, wrong, BASE, kt["copy"]["en"])


# ---- RFC 5545, with a real parser ----------------------------------------


def test_every_feed_parses_with_icalendar(cat: Catalog, feeds: list[kingfeeds.Feed]) -> None:
    assert len(feeds) == len(kingtides.STATIONS) + len(kingtides.CALENDAR_STATES)
    for feed in feeds:
        data = kingfeeds.render(feed, cat.retrieved)
        parsed: Any = icalendar.Calendar.from_ical(data)
        assert str(parsed["VERSION"]) == "2.0"
        # Nothing in a name needs escaping, so it reads the same whether or
        # not an app unescapes it (icalendar does not unescape NAME).
        assert not set(feed.name) & set(",;\\\n")
        assert str(parsed["X-WR-CALNAME"]) == str(parsed["NAME"]) == feed.name
        assert str(parsed["X-WR-CALDESC"]) == feed.about
        assert str(parsed["DESCRIPTION"]) == feed.about
        assert str(parsed["URL"]) == feed.url
        events: list[Any] = parsed.walk("VEVENT")
        assert len(events) == len(feed.events) > 0
        assert len({str(e["UID"]) for e in events}) == len(events)
        for got, want in zip(events, feed.events, strict=True):
            start = got["DTSTART"].dt
            assert isinstance(start, dt.datetime) and start.utcoffset() == dt.timedelta(0)
            assert int(start.timestamp()) == want.start
            assert got["DTEND"].dt - start == dt.timedelta(minutes=30)
            assert str(got["UID"]) == want.uid
            assert str(got["SUMMARY"]) == want.summary
            assert str(got["DESCRIPTION"]) == want.description
            assert str(got["URL"]) == want.url == f"{BASE}stations/{want.uid.split('-')[-2]}/"
            assert got["DTSTAMP"].dt == dt.datetime(2026, 10, 24, tzinfo=dt.UTC)
            assert str(got["TRANSP"]) == "TRANSPARENT"
        # The gate's reader agrees with the library.
        mine = kingfeeds.read(data)
        assert [e["UID"] for e in mine.events] == [str(e["UID"]) for e in events]
        assert [e["DESCRIPTION"] for e in mine.events] == [str(e["DESCRIPTION"]) for e in events]


def test_what_an_event_says(feeds: list[kingfeeds.Feed]) -> None:
    for feed in feeds:
        assert "(predicted)" in feed.name
        for words in ("Predictions, not observations.", "Not for navigation.", "Not a NOAA product."):
            assert words in feed.about
        for e in feed.events:
            assert e.summary.startswith("Predicted king tide, ")
            for words in ("not an observation", "not a flood forecast", "Not for navigation.", "Not a NOAA product."):
                assert words in e.description
            assert e.description.endswith(e.url)
            assert not BANNED.search(e.summary) and not BANNED.search(e.description.replace(e.url, ""))
    day = by_path(feeds, "king-tides/stations/9447130.ics").events[0]
    assert day.description == (
        "Predicted high tide at Seattle, NOAA station 9447130: 5:57 AM PST on Nov 25, 2026, 12.4 ft above MLLW "
        "(+1.1 ft compared with a normal high tide, MHHW). One day of this station's run of highest predicted "
        "tides, Nov 25–Dec 1, 2026.\n\n"
        "A prediction computed from NOAA's harmonic constants, not an observation and not a flood forecast. "
        "Wind, rain and air pressure change the real water level. Not for navigation. Not a NOAA product.\n\n"
        "Today's tides at Seattle: https://tidehours.com/stations/9447130/"
    )


def test_uids_are_stable(cat: Catalog, kt: dict[str, Any], feeds: list[kingfeeds.Feed]) -> None:
    """The same data gives the same bytes, and another address for the site
    moves the links and no UID: a feed fetched again, or subscribed to
    twice, never duplicates an event."""
    feed = by_path(feeds, "king-tides/washington.ics")
    again = kingfeeds.state_feed(cat, kt["calendar_seasons"], "WA", BASE, kt["copy"]["en"])
    assert kingfeeds.render(again, cat.retrieved) == kingfeeds.render(feed, cat.retrieved)
    moved = kingfeeds.state_feed(cat, kt["calendar_seasons"], "WA", "http://127.0.0.1:8000/", kt["copy"]["en"])
    assert [e.uid for e in moved.events] == [e.uid for e in feed.events]
    assert moved.events[0].url != feed.events[0].url
    assert re.fullmatch(r"king-tide-run-\d{7}-\d{8}@tidehours\.com", feed.events[0].uid)
    every = [e.uid for f in feeds for e in f.events]
    assert len(set(every)) == len(every)


def test_a_state_feed_is_its_pages_rows(on: Path, feeds: list[kingfeeds.Feed], cat: Catalog) -> None:
    for code, (_, slug) in kingtides.CALENDAR_STATES.items():
        rows = re.findall(r'data-kt-cal="([^"]*)"', (on / "king-tides" / slug / "index.html").read_text("utf-8"))
        feed = by_path(feeds, f"king-tides/{slug}.ics")
        assert (on / feed.path).read_bytes() == kingfeeds.render(feed, cat.retrieved)
        zone = ZoneInfo(kingtides.STATE_ZONES[code])
        got = []
        for e in feed.events:
            local = dt.datetime.fromtimestamp(e.start, zone)
            got.append(f"{e.uid.split('-')[-2]} {local:%Y-%m-%d} {local:%H:%M}")
        assert got == [f"{r.split()[0]} {r.split()[3]} {r.split()[4]}" for r in rows]


# ---- the switch ----------------------------------------------------------


def files(root: Path) -> dict[str, bytes]:
    return {f.relative_to(root).as_posix(): f.read_bytes() for f in sorted(root.rglob("*")) if f.is_file()}


def test_off_is_the_site_without_the_feature(on: Path, off: Path) -> None:
    """With the switch off there is no feed and no sentence. With it on, the
    only files that differ are the feeds, the six pages that name them, and
    the manifest of page hashes; and each of those pages, less its feed
    sentences, is the page of the build without them, byte for byte."""
    a, b = files(off), files(on)
    assert not [p for p in a if p.endswith(".ics")]
    assert not [p for p, data in a.items() if b"data-kt-feed" in data or b"webcal:" in data]
    added = sorted(set(b) - set(a))
    assert set(a) <= set(b)
    assert added == sorted(
        [f"king-tides/stations/{sid}.ics" for _, sid, _ in kingtides.STATIONS]
        + [f"king-tides/{slug}.ics" for _, slug in kingtides.CALENDAR_STATES.values()]
    )
    pages = ["king-tides/index.html"] + [
        f"king-tides/{slug}/index.html" for _, slug in kingtides.CALENDAR_STATES.values()
    ]
    assert sorted(p for p in a if a[p] != b[p]) == sorted([*pages, "lastmod.json"])
    for p in pages:
        text = b[p].decode("utf-8")
        assert FEED_P.search(text)
        assert FEED_P.sub("", text).encode("utf-8") == a[p]


def test_the_sentences(on: Path) -> None:
    hub = (on / "king-tides/index.html").read_text("utf-8")
    shown = re.findall(r'<p class="meta" data-kt-feed="(\d+)"><a href="([^"]*)">([^<]*)</a>([^<]*)</p>', hub)
    assert [s[0] for s in shown] == [sid for _, sid, _ in kingtides.STATIONS]
    assert shown[5] == (
        "9447130",
        "webcal://tidehours.com/king-tides/stations/9447130.ics",
        "Add the king tides at Seattle to your calendar",
        " (a subscription feed).",
    )
    # The Spanish page has none: the events are in English.
    assert "data-kt-feed" not in (on / "es/king-tides/index.html").read_text("utf-8")
    maine = (on / "king-tides/maine/index.html").read_text("utf-8")
    assert maine.count("data-kt-feed") == 1
    assert (
        '<p data-kt-feed="ME"><a href="webcal://tidehours.com/king-tides/maine.ics">Add these king tides to your '
        "calendar</a> (a subscription feed; in Google Calendar, paste the link&#39;s address under “From URL”).</p>"
    ) in maine
    text = kingfeeds.copy()
    for kind in ("station", "state"):
        assert not BANNED.search(text[kind]["before"] + text[kind]["link"] + text[kind]["after"])
    assert kingfeeds.sentences(False, BASE) == {}


# ---- the gate's rule, and its negative controls --------------------------

SEATTLE = "king-tides/stations/9447130.ics"


def test_the_gate_passes_what_was_built(on: Path, off: Path, cat: Catalog) -> None:
    assert kingfeeds_check.problems(on, cat, True) == []
    assert kingfeeds_check.problems(off, cat, False) == []


def test_the_gate_knows_which_way_the_switch_is(on: Path, off: Path, cat: Catalog) -> None:
    told_off = kingfeeds_check.problems(on, cat, False)
    assert f"{SEATTLE}: a calendar feed, and the feeds are off" in told_off
    assert "king-tides/maine/index.html: a feed sentence, and the feeds are off" in told_off
    told_on = kingfeeds_check.problems(off, cat, True)
    assert f"{SEATTLE}: no feed" in told_on
    assert "king-tides/maine/index.html: feed sentences for [], expected ['ME']" in told_on


def copy_of(on: Path, root: Path) -> Path:
    """The parts of the build the rule reads closely, and one other page."""
    for part in ("king-tides", "es/king-tides", "about"):
        shutil.copytree(on / part, root / part)
    return root


def sabotaged(
    tmp_path: Path,
    on: Path,
    cat: Catalog,
    kt: dict[str, Any],
    feeds: list[kingfeeds.Feed],
    name: str,
    rel: str,
    old: str,
    new: str,
) -> list[str]:
    """The gate's problems for a copy of the build in which `old` in `rel`
    became `new`; asserts the change was made."""
    root = copy_of(on, tmp_path / name)
    f = root / rel
    before = f.read_bytes()
    assert before.count(old.encode("utf-8")) >= 1, f"{name}: nothing to sabotage"
    after = before.replace(old.encode("utf-8"), new.encode("utf-8"), 1)
    assert after != before
    f.write_bytes(after)
    found: list[str] = kingfeeds_check.problems(root, cat, True, kt, feeds)
    return found


def test_the_gate_catches_a_wrong_feed(
    tmp_path: Path, on: Path, cat: Catalog, kt: dict[str, Any], feeds: list[kingfeeds.Feed]
) -> None:
    def gate(name: str, old: str, new: str, rel: str = SEATTLE) -> list[str]:
        return sabotaged(tmp_path, on, cat, kt, feeds, name, rel, old, new)

    uid = "king-tide-9447130-20261125@tidehours.com"
    # An hour out, as a daylight-saving mistake would be: still a valid file.
    assert gate("hour", "DTSTART:20261125T135700Z", "DTSTART:20261125T125700Z") == [
        f"{SEATTLE}: {uid}: starts 2026-11-25 04:57 at the station, computed 2026-11-25 05:57",
        f"{SEATTLE}: {uid}: is not 30 minutes long",
    ]
    assert gate("height", "Seattle: 12.4 ft at 5:57 AM PST", "Seattle: 13.4 ft at 5:57 AM PST") == [
        f"{SEATTLE}: {uid}: title 'Predicted king tide, Seattle: 13.4 ft at 5:57 AM PST' does not say '12.4 ft'"
    ]
    assert gate("zone", "at 5:57 AM PST", "at 5:57 AM PDT") == [
        f"{SEATTLE}: {uid}: title 'Predicted king tide, Seattle: 12.4 ft at 5:57 AM PDT' does not say '5:57 AM PST'"
    ]
    assert gate("uid", f"UID:{uid}", "UID:king-tide-9447130-20261124@tidehours.com")[0].startswith(
        f"{SEATTLE}: events differ: written but not computed ['king-tide-9447130-20261124@tidehours.com']"
    )
    assert gate(
        "disclaimer", "Not for navigation. Not a NOAA pro\r\n duct.\\n\\n", "Not a NOAA pro\r\n duct.\\n\\n"
    ) == [f"{SEATTLE}: {uid}: description does not say 'Not for navigation'"]
    assert gate(
        "link", "URL:https://tidehours.com/stations/9447130/", "URL:https://tidehours.com/stations/9447131/"
    ) == [
        f"{SEATTLE}: {uid}: links to https://tidehours.com/stations/9447131/, not https://tidehours.com/stations/9447130/"
    ]
    assert gate("stamp", "DTSTAMP:20261024T000000Z", "DTSTAMP:20261217T112000Z") == [
        f"{SEATTLE}: {uid}: stamped 20261217T112000Z, not the data's day 20261024T000000Z"
    ]
    # Words the rule does not name one by one are still held to the build's.
    assert gate("words", "Wind\\, rain and ai", "Wind\\, hail and ai") == [
        f"{SEATTLE}: is not what the build computes for it"
    ]
    assert gate("name", "(predicted)", "(observed)") == [
        f"{SEATTLE}: its name 'Seattle king tides 2026–27 (observed)' does not say '(predicted)' in both forms"
    ]


def test_the_gate_catches_a_file_a_strict_client_could_reject(
    tmp_path: Path, on: Path, cat: Catalog, kt: dict[str, Any], feeds: list[kingfeeds.Feed]
) -> None:
    def gate(name: str, old: str, new: str) -> list[str]:
        return sabotaged(tmp_path, on, cat, kt, feeds, name, SEATTLE, old, new)

    first = "UID:king-tide-9447130-20261125@tidehours.com"
    assert gate("lf", "VERSION:2.0\r\n", "VERSION:2.0\n") == [f"{SEATTLE}: not RFC 5545: a bare CR or LF"]
    assert gate("comma", "Predicted king tide\\, Seattle", "Predicted king tide, Seattle") == [
        f"{SEATTLE}: not RFC 5545: event king-tide-9447130-20261125@tidehours.com: SUMMARY is not escaped as TEXT"
    ]
    assert gate("twice", "UID:king-tide-9447130-20261126@", "UID:king-tide-9447130-20261125@") == [
        f"{SEATTLE}: not RFC 5545: a UID repeats"
    ]
    assert gate("local", "DTSTART:20261125T135700Z", "DTSTART:20261125T055700") == [
        f"{SEATTLE}: not RFC 5545: event king-tide-9447130-20261125@tidehours.com: "
        "DTSTART '20261125T055700' is not a UTC date-time"
    ]
    assert gate("no-uid", first + "\r\n", "") == [f"{SEATTLE}: not RFC 5545: event ?: no UID"]
    assert gate("long", "TRANSP:TRANSPARENT", "TRANSP:TRANSPARENT" + "T" * 70) == [
        f"{SEATTLE}: not RFC 5545: a line of 88 octets"
    ]


def test_the_gate_catches_a_wrong_page_or_a_stray_file(
    tmp_path: Path, on: Path, cat: Catalog, kt: dict[str, Any], feeds: list[kingfeeds.Feed]
) -> None:
    def gate(name: str, rel: str, old: str, new: str) -> list[str]:
        return sabotaged(tmp_path, on, cat, kt, feeds, name, rel, old, new)

    maine = "king-tides/maine/index.html"
    assert gate("gone", maine, ' data-kt-feed="ME"', "") == [
        f"{maine}: a webcal link outside a feed sentence",
        f"{maine}: feed sentences for [], expected ['ME']",
    ]
    assert gate(
        "other", maine, "webcal://tidehours.com/king-tides/maine.ics", "webcal://tidehours.com/king-tides/oregon.ics"
    ) == [
        f"{maine}: the ME feed sentence links to ['webcal://tidehours.com/king-tides/oregon.ics'], "
        "expected only webcal://tidehours.com/king-tides/maine.ics"
    ]
    assert gate("elsewhere", "about/index.html", "</main>", '<a href="webcal://tidehours.com/x.ics">x</a></main>') == [
        "about/index.html: a webcal link outside a feed sentence"
    ]
    assert gate("row", maine, 'data-kt-cal="8413320 ', 'data-kt-cal="8413321 ') == [
        f"king-tides/maine.ics: its runs are not the rows of {maine}"
    ]
    root = copy_of(on, tmp_path / "stray")
    (root / "king-tides/stations/0000000.ics").write_bytes((root / SEATTLE).read_bytes())
    (root / "king-tides/oregon.ics").unlink()
    assert kingfeeds_check.problems(root, cat, True, kt, feeds) == [
        "king feeds: files differ from the feeds computed; not computed: ['king-tides/stations/0000000.ics']",
        "king-tides/oregon.ics: no feed",
    ]


@pytest.mark.parametrize(
    ("data", "problem"),
    [
        (b"BEGIN:VCALENDAR\r\nEND:VCALENDAR", "does not end in CRLF"),
        (b" x\r\n", "starts with a continuation line"),
        (b"BEGIN:VCALENDAR\r\n\xe2\x80\r\n \x93\r\nEND:VCALENDAR\r\n", "a fold splits a character"),
        (b"BEGIN:VEVENT\r\nEND:VEVENT\r\n", "not one VCALENDAR"),
        (b"BEGIN:VCALENDAR\r\nno colon\r\nEND:VCALENDAR\r\n", "not a content line"),
        (b"BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nBEGIN:VEVENT\r\nEND:VCALENDAR\r\n", "a VEVENT inside a VEVENT"),
        (b"BEGIN:VCALENDAR\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n", "END:VEVENT with no BEGIN"),
        (b"BEGIN:VCALENDAR\r\nBEGIN:VTODO\r\nEND:VCALENDAR\r\n", "unexpected BEGIN:VTODO"),
        (b"BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nEND:VCALENDAR\r\n", "a VEVENT is not closed"),
        (b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nVERSION:2.0\r\nEND:VCALENDAR\r\n", "calendar: VERSION twice"),
        (b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nEND:VCALENDAR\r\n", "calendar: no PRODID"),
        (
            b"BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nUID:a\r\nDTSTAMP:20261024T000000Z\r\nDTSTART:20261125T135700Z\r\n"
            b"DTEND:20261125T135700Z\r\nSUMMARY:s\r\nDESCRIPTION:d\r\nURL:u\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n",
            "event a: ends before it starts",
        ),
    ],
)
def test_the_reader_rejects(data: bytes, problem: str) -> None:
    with pytest.raises(kingfeeds.FeedError, match=re.escape(problem)):
        kingfeeds.read(data)
