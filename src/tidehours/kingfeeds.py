"""King-tide calendar feeds: static `.ics` files a visitor subscribes to
(docs/DECISIONS.md 0081).

Two kinds, both written at build time from the runs kingtides.py already
ranks, so a feed can only say what its page says:

- one per station on the king-tide page, `king-tides/stations/ID.ics`: one
  event for each day of each of the station's runs, at that day's highest
  predicted tide;
- one per state calendar, `king-tides/STATE.ics`: one event for each run
  the state's calendar page lists, at the run's highest tide.

Off by default (`site.Config.king_feeds`, `tidehours --king-feeds`): with
the switch off no file is written and no page changes by a byte.

How an event is written, and why:

- **The instant, in UTC.** `DTSTART` is the high tide's instant as a UTC
  date-time, so no VTIMEZONE is needed and every calendar app places it
  right. kingtides.Day keeps only the station's wall time, which is
  ambiguous for an hour each November, so `instant` finds the engine's own
  event for that day and takes its epoch; it never converts a wall time.
- **The station's own clock, in words.** The title and description give
  the time on the station's clock with its abbreviation ("8:12 AM PST"),
  because a subscriber elsewhere sees `DTSTART` in their own zone.
- **A stable UID** from the station and the local date, so a feed fetched
  again, or subscribed to twice, updates events and never duplicates them.
- **A fixed DTSTAMP**, the day the harmonic constants were retrieved: a
  rebuild of the same data is byte-identical, and the stamp moves only when
  the numbers can.
- **Thirty minutes long.** A high tide is an instant; an event with no
  length is drawn differently by each app, so each runs EVENT_MINUTES from
  the instant. `TRANSP:TRANSPARENT` keeps it from marking anyone busy.

`render` writes RFC 5545 by hand (CRLF, 75-octet folds that never split a
character, TEXT escaping); `read` is a separate strict reader that
scripts/check_site.py uses on the built files, and tests/test_king_feeds.py
parses every feed with the `icalendar` library as well.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from . import kingtides, ktformat
from .catalog import Catalog

COPY = Path(__file__).parent / "copy" / "king_feeds.json"
PRODID = "-//Tide Hours//tidehours.com king tides//EN"
# Part of every UID. It must never change once a feed is live, or every
# subscriber's app would take the next build's events for new ones.
UID_DOMAIN = "tidehours.com"
EVENT_MINUTES = 30
# The site rebuilds daily, though a feed changes only when the harmonic
# constants or the season do: no app is asked to fetch more than daily.
REFRESH = "P1D"
STATION_DIR = "king-tides/stations/"
MAX_OCTETS = 75


class FeedError(ValueError):
    """A feed that a strict RFC 5545 client could reject, or that says
    something other than what was computed."""


@dataclass(frozen=True)
class Event:
    uid: str
    start: int  # epoch seconds, a whole minute
    summary: str
    description: str
    url: str


@dataclass(frozen=True)
class Feed:
    path: str  # "king-tides/washington.ics"
    name: str
    about: str
    url: str  # the page that links to the feed
    events: tuple[Event, ...]


def copy() -> dict[str, Any]:
    text: dict[str, Any] = json.loads(COPY.read_text(encoding="utf-8"))
    return text


def station_path(station_id: str) -> str:
    return f"{STATION_DIR}{station_id}.ics"


def state_path(state: str) -> str:
    return f"king-tides/{kingtides.CALENDAR_STATES[state][1]}.ics"


def webcal(base: str, path: str) -> str:
    """The feed's address as a subscribe link: the same host and path under
    `webcal:`, which calendar apps open as a subscription."""
    return "webcal://" + base.split("://", 1)[1] + path


def instants(cat: Catalog, station_id: str, tz: str, start: str = kingtides.SEASON_START) -> dict[tuple[str, str], int]:
    """Each high tide of the season's window at a station, as (local date,
    local HH:MM) -> its epoch second (a whole minute): the engine's own
    events over the same window kingtides.season ranks, rounded as
    kingtides.local_events prints them. An event is found, never converted
    back from its wall time, so the repeated hour when clocks go back cannot
    pick the wrong instant; two highs printed as the same date and time are
    an error. The window must be the season's own: the engine refines each
    event from a grid that starts at the window's start, so a shorter window
    can land a second away, on the other side of a minute."""
    zone = ZoneInfo(tz)
    first, last = kingtides.window(start)
    t0 = dt.datetime.combine(dt.date.fromisoformat(first), dt.time(), zone).timestamp()
    t1 = dt.datetime.combine(dt.date.fromisoformat(last) + dt.timedelta(days=1), dt.time(), zone).timestamp()
    out: dict[tuple[str, str], int] = {}
    for e in cat.harmonic(station_id).events(t0, t1):
        if e.kind != "H":
            continue
        t = round(e.time / 60) * 60
        local = dt.datetime.fromtimestamp(t, zone)
        key = (local.date().isoformat(), local.strftime("%H:%M"))
        if key in out:
            raise FeedError(f"king feeds: two high tides at {station_id} read {key[0]} {key[1]}")
        out[key] = t
    return out


Instants = dict[str, dict[tuple[str, str], int]]


def _instants_of(cat: Catalog, season: kingtides.StationSeason, cache: Instants) -> dict[tuple[str, str], int]:
    """`instants` for a station, computed once per build (`cache`)."""
    if season.id not in cache:
        station = cat.station(season.id)
        if station is None:
            raise FeedError(f"king feeds: {season.id} is not in the catalog")
        cache[season.id] = instants(cat, season.id, station.tz)
    return cache[season.id]


def season_words(start: str = kingtides.SEASON_START) -> str:
    """ "2026–27", as the pages name the season."""
    year = dt.date.fromisoformat(start).year
    return f"{year}–{(year + 1) % 100:02d}"


def _month_year(date: str, kc: dict[str, Any]) -> str:
    d = dt.date.fromisoformat(date)
    return f"{kc['monthsLong'][d.month - 1]} {d.year}"


def _event(
    cat: Catalog,
    when: dict[tuple[str, str], int],
    season: kingtides.StationSeason,
    run: list[kingtides.Day],
    day: kingtides.Day,
    uid: str,
    body: str,
    base: str,
    kc: dict[str, Any],
    text: dict[str, Any],
) -> Event:
    station = cat.station(season.id)
    if station is None:
        raise FeedError(f"king feeds: {season.id} is not in the catalog")
    if (day.date, day.time) not in when:
        raise FeedError(f"king feeds: no high tide at {season.id} reads {day.date} {day.time}")
    start = when[(day.date, day.time)]
    zone = dt.datetime.fromtimestamp(start, ZoneInfo(station.tz)).strftime("%Z")
    url = f"{base}stations/{season.id}/"
    words = {
        "place": season.place,
        "id": season.id,
        "time": ktformat.fmt_time(day.time, "en"),
        "zone": zone,
        "date": ktformat.fmt_date(day.date, "en", kc),
        "height": ktformat.fmt_feet(day.height, "en", kc),
        "above": ktformat.fmt_feet(season.above_mhhw(day), "en", kc, True),
        "range": ktformat.fmt_range(run[0].date, run[-1].date, "en", kc),
        "url": url,
    }
    description = "\n\n".join(ktformat.fill(text[k], **words) for k in (body, "notice", "more"))
    return Event(uid, start, ktformat.fill(text["summary"], **words), description, url)


def station_feed(
    cat: Catalog, season: kingtides.StationSeason, base: str, kc: dict[str, Any], cache: Instants | None = None
) -> Feed:
    """A station's feed: every day of every run in the season's window."""
    text = copy()
    when = _instants_of(cat, season, {} if cache is None else cache)
    events = tuple(
        _event(
            cat,
            when,
            season,
            run,
            day,
            f"king-tide-{season.id}-{day.date.replace('-', '')}@{UID_DOMAIN}",
            "day",
            base,
            kc,
            text,
        )
        for run in season.series
        for day in run
    )
    first, last = kingtides.window()
    words = {
        "place": season.place,
        "id": season.id,
        "season": season_words(),
        "start": ktformat.fmt_long_date(first, "en", kc),
        "end": ktformat.fmt_long_date(last, "en", kc),
    }
    return Feed(
        station_path(season.id),
        ktformat.fill(text["stationName"], **words),
        ktformat.fill(text["stationAbout"], **words),
        f"{base}king-tides/#station-{season.id}",
        events,
    )


def state_feed(
    cat: Catalog,
    seasons: list[kingtides.StationSeason],
    state: str,
    base: str,
    kc: dict[str, Any],
    cache: Instants | None = None,
) -> Feed:
    """A state calendar's feed: each run its page lists, at the run's
    highest tide, in the page's order."""
    text = copy()
    seen: Instants = {} if cache is None else cache
    events = []
    for month in kingtides.calendar(seasons, state):
        for u in month.runs:
            uid = f"king-tide-run-{u.season.id}-{u.peak.date.replace('-', '')}@{UID_DOMAIN}"
            events.append(
                _event(cat, _instants_of(cat, u.season, seen), u.season, u.run, u.peak, uid, "peak", base, kc, text)
            )
    words = {
        "state": kingtides.CALENDAR_STATES[state][0],
        "season": season_words(),
        "count": str(sum(1 for s in seasons if s.state == state)),
        "first": _month_year(kingtides.CALENDAR_FIRST, kc),
        "last": _month_year(kingtides.CALENDAR_LAST, kc),
    }
    return Feed(
        state_path(state),
        ktformat.fill(text["stateName"], **words),
        ktformat.fill(text["stateAbout"], **words),
        base + kingtides.calendar_path(state),
        tuple(events),
    )


def feeds(cat: Catalog, kt: dict[str, Any], base: str) -> list[Feed]:
    """Every feed of a build: the king-tide page's stations, then the state
    calendars. `kt` is site.king_tide_context's result."""
    kc = kt["copy"]["en"]
    cache: Instants = {}
    out = [station_feed(cat, s, base, kc, cache) for s in kt["seasons"]]
    out += [state_feed(cat, kt["calendar_seasons"], code, base, kc, cache) for code in kingtides.CALENDAR_STATES]
    return out


def sentences(on: bool, base: str) -> dict[str, dict[str, str]]:
    """What the templates need for each feed's sentence, keyed by station id
    or state code; empty with the switch off, so the pages carry nothing."""
    if not on:
        return {}
    text = copy()
    out: dict[str, dict[str, str]] = {}
    for _, sid, place in kingtides.STATIONS:
        s = text["station"]
        out[sid] = {
            "before": s["before"],
            "link": ktformat.fill(s["link"], place=place),
            "after": s["after"],
            "href": webcal(base, station_path(sid)),
        }
    for code in kingtides.CALENDAR_STATES:
        s = text["state"]
        out[code] = {
            "before": s["before"],
            "link": s["link"],
            "after": s["after"],
            "href": webcal(base, state_path(code)),
        }
    return out


# ---- writing -------------------------------------------------------------


def escape(text: str) -> str:
    """A TEXT value (RFC 5545 3.3.11)."""
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def fold(line: str) -> list[str]:
    """A content line as physical lines of at most 75 octets, each after the
    first starting with one space, never splitting a character (3.1)."""
    out: list[str] = []
    current = ""
    size = 0
    for ch in line:
        n = len(ch.encode("utf-8"))
        if size + n > MAX_OCTETS:
            out.append(current)
            current, size = " ", 1
        current += ch
        size += n
    out.append(current)
    return out


def utc(epoch: int) -> str:
    return dt.datetime.fromtimestamp(epoch, dt.UTC).strftime("%Y%m%dT%H%M%SZ")


def stamp(retrieved: str) -> str:
    """Every event's DTSTAMP: midnight UTC on the day the harmonic constants
    were retrieved (catalog.retrieved)."""
    return dt.date.fromisoformat(retrieved).strftime("%Y%m%dT000000Z")


def render(feed: Feed, retrieved: str) -> bytes:
    if any(ch in feed.name for ch in ",;\\\n") or "\n" in feed.about:
        # NAME is TEXT (RFC 7986) and X-WR-CALNAME is shown as written, and
        # parsers differ on which of the two they unescape: a name with
        # nothing to escape reads the same in every app.
        raise FeedError(f"king feeds: {feed.path}: a calendar name with a comma, semicolon, backslash or line break")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"NAME:{escape(feed.name)}",
        f"DESCRIPTION:{escape(feed.about)}",
        # The older names for the two above, which Apple, Google and Outlook
        # still read. No RFC defines them and apps show their value as
        # written, so they are not escaped as TEXT.
        f"X-WR-CALNAME:{feed.name}",
        f"X-WR-CALDESC:{feed.about}",
        f"URL:{feed.url}",
        f"REFRESH-INTERVAL;VALUE=DURATION:{REFRESH}",
        f"X-PUBLISHED-TTL:{REFRESH}",
    ]
    made = stamp(retrieved)
    for e in feed.events:
        lines += [
            "BEGIN:VEVENT",
            f"UID:{e.uid}",
            f"DTSTAMP:{made}",
            f"DTSTART:{utc(e.start)}",
            f"DTEND:{utc(e.start + EVENT_MINUTES * 60)}",
            f"SUMMARY:{escape(e.summary)}",
            f"DESCRIPTION:{escape(e.description)}",
            f"URL:{e.url}",
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "".join(p + "\r\n" for line in lines for p in fold(line)).encode("utf-8")


def write(out: Path, cat: Catalog, kt: dict[str, Any], base: str) -> int:
    """Writes every feed under `out`; returns how many."""
    built = feeds(cat, kt, base)
    for feed in built:
        target = out / feed.path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(render(feed, cat.retrieved))
    return len(built)


# ---- reading (scripts/check_site.py) -------------------------------------

CONTENT_LINE = re.compile(r"^(?P<name>[A-Z0-9-]+)(?P<params>(?:;[A-Z0-9-]+=[^;:,\"]*)*):(?P<value>.*)$")
CONTROL = re.compile(r"[\x00-\x08\x0a-\x1f\x7f]")
UTC_TIME = re.compile(r"^\d{8}T\d{6}Z$")
TEXT = ("SUMMARY", "DESCRIPTION", "NAME")
CALENDAR_NEEDS = ("VERSION", "PRODID", "NAME", "X-WR-CALNAME", "DESCRIPTION", "URL")
EVENT_NEEDS = ("UID", "DTSTAMP", "DTSTART", "DTEND", "SUMMARY", "DESCRIPTION", "URL")


@dataclass(frozen=True)
class Read:
    """A feed as read back: the calendar's properties and each event's, with
    TEXT values unescaped."""

    calendar: dict[str, str]
    events: tuple[dict[str, str], ...]


def unescape(value: str) -> str | None:
    """A TEXT value's text, or None when it is not escaped as 3.3.11 says: a
    bare comma or semicolon, or a backslash before anything else."""
    out = []
    chars = iter(value)
    for ch in chars:
        if ch in ";,":
            return None
        if ch == "\\":
            nxt = next(chars, "")
            if nxt not in ("\\", ";", ",", "n", "N"):
                return None
            out.append("\n" if nxt in "nN" else nxt)
        else:
            out.append(ch)
    return "".join(out)


def _content_lines(data: bytes) -> list[str]:
    if not data.endswith(b"\r\n"):
        raise FeedError("does not end in CRLF")
    physical = data[:-2].split(b"\r\n")
    lines: list[str] = []
    for raw in physical:
        if b"\r" in raw or b"\n" in raw:
            raise FeedError("a bare CR or LF")
        if len(raw) > MAX_OCTETS:
            raise FeedError(f"a line of {len(raw)} octets")
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as err:
            raise FeedError("a fold splits a character") from err
        if text.startswith((" ", "\t")):
            if not lines:
                raise FeedError("starts with a continuation line")
            lines[-1] += text[1:]
        else:
            lines.append(text)
    return lines


def _checked(name: str, value: str, where: str) -> str:
    if name in ("DTSTAMP", "DTSTART", "DTEND") and not UTC_TIME.match(value):
        raise FeedError(f"{where}: {name} {value!r} is not a UTC date-time")
    if name in TEXT:
        text = unescape(value)
        if text is None:
            raise FeedError(f"{where}: {name} is not escaped as TEXT")
        return text
    return value


def read(data: bytes) -> Read:  # noqa: C901
    """Reads a feed the way RFC 5545's grammar does (3.1, 3.3.11, 3.6.1) and
    raises FeedError at the first thing a strict client could reject. It
    reads what these feeds write: one VCALENDAR of VEVENTs, UTC times."""
    lines = _content_lines(data)
    if lines[:1] != ["BEGIN:VCALENDAR"] or lines[-1:] != ["END:VCALENDAR"]:
        raise FeedError("not one VCALENDAR")
    calendar: dict[str, str] = {}
    events: list[dict[str, str]] = []
    event: dict[str, str] | None = None
    for line in lines[1:-1]:
        m = CONTENT_LINE.match(line)
        if m is None or CONTROL.search(line):
            raise FeedError(f"not a content line: {line[:40]!r}")
        name, value = m.group("name"), m.group("value")
        if (name, value) == ("BEGIN", "VEVENT"):
            if event is not None:
                raise FeedError("a VEVENT inside a VEVENT")
            event = {}
        elif (name, value) == ("END", "VEVENT"):
            if event is None:
                raise FeedError("END:VEVENT with no BEGIN")
            missing = [k for k in EVENT_NEEDS if k not in event]
            if missing:
                raise FeedError(f"event {event.get('UID', '?')}: no {', '.join(missing)}")
            if event["DTEND"] <= event["DTSTART"]:
                raise FeedError(f"event {event['UID']}: ends before it starts")
            events.append(event)
            event = None
        elif name in ("BEGIN", "END"):
            raise FeedError(f"unexpected {name}:{value}")
        else:
            into = calendar if event is None else event
            where = "calendar" if event is None else f"event {event.get('UID', '?')}"
            if name in into:
                raise FeedError(f"{where}: {name} twice")
            into[name] = _checked(name, value, where)
    if event is not None:
        raise FeedError("a VEVENT is not closed")
    missing = [k for k in CALENDAR_NEEDS if k not in calendar]
    if missing or calendar.get("VERSION") != "2.0":
        raise FeedError(f"calendar: no {', '.join(missing) or 'VERSION:2.0'}")
    uids = [e["UID"] for e in events]
    if len(set(uids)) != len(uids):
        raise FeedError("a UID repeats")
    return Read(calendar, tuple(events))
