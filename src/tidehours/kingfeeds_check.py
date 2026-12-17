"""The gate's rule for the king-tide calendar feeds (docs/DECISIONS.md
0081), called by scripts/check_site.py on a built site.

With the switch off: no `.ics` file anywhere, and no feed sentence or
`webcal:` link on any page.

With it on, for every feed the build should have written, and no other:

- the file reads as RFC 5545 with kingfeeds.read, a reader that shares no
  code with the writer;
- its events are exactly the days (a station's feed) or the runs (a state's
  feed) recomputed here from kingtides, in order, each under its UID;
- each `DTSTART`, taken from UTC to the station's own zone, reads the date
  and time kingtides computed. That direction is never ambiguous, so it
  checks the writer's instant without trusting how the writer found it;
- each title carries that time with the zone's abbreviation on that day
  (PST or PDT, EST or EDT) and the height the pages print;
- each description says prediction, not for navigation and not a NOAA
  product, and links to the station's page;
- a state's feed matches the rows of its own page (`data-kt-cal`);
- the file is, byte for byte, what kingfeeds.render writes for it;
- the page that names the feed carries its sentence once, with one link,
  to that feed's `webcal:` address, and no other page links to a feed.
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from . import kingfeeds, kingtides, ktformat, site
from .catalog import Catalog

FEED_P = re.compile(r'<p[^>]*\bdata-kt-feed="([^"]*)"[^>]*>(.*?)</p>', re.S)
HREF = re.compile(r'<a\b[^>]*\bhref="([^"]*)"')
BASE = re.compile(r'<link rel="canonical" href="(https?://[^/"]+/)')
KT_CAL = re.compile(r'data-kt-cal="([^"]*)"')
SAYS = ("not an observation", "Not for navigation", "Not a NOAA product")
HUB = "king-tides/index.html"

# (the day, its run, its station), in a feed's order.
Want = tuple[kingtides.Day, list[kingtides.Day], kingtides.StationSeason]


def _when(value: str, tz: str) -> dt.datetime:
    return dt.datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.UTC).astimezone(ZoneInfo(tz))


def _event_problems(
    rel: str, e: dict[str, str], want: Want, uid: str, tz: str, base: str, kc: dict[str, Any]
) -> list[str]:
    day, _, season = want
    where = f"{rel}: {e['UID']}"
    if e["UID"] != uid:
        return [f"{rel}: event {e['UID']}, expected {uid}"]
    problems = []
    local = _when(e["DTSTART"], tz)
    if (local.date().isoformat(), local.strftime("%H:%M")) != (day.date, day.time):
        problems.append(f"{where}: starts {local:%Y-%m-%d %H:%M} at the station, computed {day.date} {day.time}")
    if _when(e["DTEND"], tz) - local != dt.timedelta(minutes=kingfeeds.EVENT_MINUTES):
        problems.append(f"{where}: is not {kingfeeds.EVENT_MINUTES} minutes long")
    clock = f"{ktformat.fmt_time(day.time, 'en')} {local:%Z}"
    for words in (season.place, clock, ktformat.fmt_feet(day.height, "en", kc)):
        if words not in e["SUMMARY"]:
            problems.append(f"{where}: title {e['SUMMARY']!r} does not say {words!r}")
    page = f"{base}stations/{season.id}/"
    for words in (*SAYS, clock, page):
        if words not in e["DESCRIPTION"]:
            problems.append(f"{where}: description does not say {words!r}")
    if e["URL"] != page:
        problems.append(f"{where}: links to {e['URL']}, not {page}")
    return problems


def _calendar_problems(rel: str, calendar: dict[str, str], url: str) -> list[str]:
    problems = []
    if calendar["URL"] != url:
        problems.append(f"{rel}: its calendar links to {calendar['URL']}, not {url}")
    if "(predicted)" not in calendar["NAME"] or calendar["NAME"] != calendar["X-WR-CALNAME"]:
        problems.append(f"{rel}: its name {calendar['NAME']!r} does not say '(predicted)' in both forms")
    for words in ("not observations", "Not for navigation", "Not a NOAA product"):
        if words not in calendar["DESCRIPTION"]:
            problems.append(f"{rel}: its description does not say {words!r}")
    return problems


def _feed_problems(
    root: Path, cat: Catalog, feed: kingfeeds.Feed, want: list[Want], uids: list[str], base: str, kc: dict[str, Any]
) -> list[str]:
    rel = feed.path
    f = root / rel
    if not f.is_file():
        return [f"{rel}: no feed"]
    data = f.read_bytes()
    try:
        got = kingfeeds.read(data)
    except kingfeeds.FeedError as err:
        return [f"{rel}: not RFC 5545: {err}"]
    problems = []
    if [e["UID"] for e in got.events] != uids:
        shown = [e["UID"] for e in got.events]
        extra = [u for u in shown if u not in uids]
        missing = [u for u in uids if u not in shown]
        return [f"{rel}: events differ: written but not computed {extra}, computed but not written {missing}"]
    made = kingfeeds.stamp(cat.retrieved)
    for e, w, uid in zip(got.events, want, uids, strict=True):
        station = cat.station(w[2].id)
        if station is None:
            return [f"{rel}: {w[2].id} is not in the catalog"]
        problems += _event_problems(rel, e, w, uid, station.tz, base, kc)
        if e["DTSTAMP"] != made:
            problems.append(f"{rel}: {e['UID']}: stamped {e['DTSTAMP']}, not the data's day {made}")
    problems += _calendar_problems(rel, got.calendar, feed.url)
    if not problems and data != kingfeeds.render(feed, cat.retrieved):
        problems.append(f"{rel}: is not what the build computes for it")
    return problems


def _sentences(root: Path) -> tuple[dict[str, list[tuple[str, str]]], list[str]]:
    """Each page's feed sentences as (key, inner HTML), and every page that
    has a `webcal:` link outside one."""
    found: dict[str, list[tuple[str, str]]] = {}
    stray = []
    for f in sorted(root.rglob("*.html")):
        text = f.read_text(encoding="utf-8")
        if "data-kt-feed" not in text and "webcal:" not in text:
            continue
        rel = f.relative_to(root).as_posix()
        found[rel] = FEED_P.findall(text)
        if "webcal:" in FEED_P.sub("", text):
            stray.append(rel)
    return found, stray


def _page_problems(
    found: dict[str, list[tuple[str, str]]],
    want: dict[str, list[tuple[str, str]]],
    sentences: dict[str, dict[str, str]],
) -> list[str]:
    """`want` is page -> [(key, feed path's webcal address)], in order."""
    problems = []
    for rel in sorted(set(found) | set(want)):
        shown = found.get(rel, [])
        expected = want.get(rel, [])
        if [k for k, _ in shown] != [k for k, _ in expected]:
            problems.append(f"{rel}: feed sentences for {[k for k, _ in shown]}, expected {[k for k, _ in expected]}")
            continue
        for (key, inner), (_, href) in zip(shown, expected, strict=True):
            if HREF.findall(inner) != [href]:
                problems.append(f"{rel}: the {key} feed sentence links to {HREF.findall(inner)}, expected only {href}")
            if sentences[key]["link"] not in re.sub(r"<[^>]+>", "", inner).replace("&#39;", "'"):
                problems.append(f"{rel}: the {key} feed sentence does not read {sentences[key]['link']!r}")
    return problems


def problems(
    root: Path,
    cat: Catalog,
    on: bool,
    kt: dict[str, Any] | None = None,
    computed: list[kingfeeds.Feed] | None = None,
) -> list[str]:
    """`kt` is site.king_tide_context(cat) and `computed` kingfeeds.feeds for
    the site's own address, for a caller that has them already (the tests)."""
    files = sorted(f.relative_to(root).as_posix() for f in root.rglob("*.ics"))
    found, stray = _sentences(root)
    out = [f"{rel}: a webcal link outside a feed sentence" for rel in stray]
    if not on:
        out += [f"{rel}: a calendar feed, and the feeds are off" for rel in files]
        out += [f"{rel}: a feed sentence, and the feeds are off" for rel, shown in found.items() if shown]
        return out
    hub = root / HUB
    base_found = BASE.findall(hub.read_text(encoding="utf-8")) if hub.is_file() else []
    if len(base_found) != 1:
        return [*out, "king feeds: the king-tide page has no canonical address to take the site's from"]
    base = base_found[0]
    kt = site.king_tide_context(cat) if kt is None else kt
    kc = kt["copy"]["en"]
    sentences = kingfeeds.sentences(True, base)
    expected = kingfeeds.feeds(cat, kt, base) if computed is None else computed
    if files != sorted(f.path for f in expected):
        extra = [f for f in files if f not in {e.path for e in expected}]
        out.append(f"king feeds: files differ from the feeds computed; not computed: {extra}")
    by_path = {f.path: f for f in expected}
    want_pages: dict[str, list[tuple[str, str]]] = {HUB: []}
    for s in kt["seasons"]:
        want: list[Want] = [(day, run, s) for run in s.series for day in run]
        uids = [f"king-tide-{s.id}-{day.date.replace('-', '')}@{kingfeeds.UID_DOMAIN}" for day, _, _ in want]
        path = kingfeeds.station_path(s.id)
        out += _feed_problems(root, cat, by_path[path], want, uids, base, kc)
        want_pages[HUB].append((s.id, kingfeeds.webcal(base, path)))
    for code in kingtides.CALENDAR_STATES:
        runs = [u for m in kingtides.calendar(kt["calendar_seasons"], code) for u in m.runs]
        want = [(u.peak, u.run, u.season) for u in runs]
        uids = [f"king-tide-run-{u.season.id}-{u.peak.date.replace('-', '')}@{kingfeeds.UID_DOMAIN}" for u in runs]
        path = kingfeeds.state_path(code)
        out += _feed_problems(root, cat, by_path[path], want, uids, base, kc)
        rel = kingtides.calendar_path(code) + "index.html"
        want_pages[rel] = [(code, kingfeeds.webcal(base, path))]
        page = root / rel
        rows = KT_CAL.findall(page.read_text(encoding="utf-8")) if page.is_file() else []
        if rows != [u.stamp() for u in runs]:
            out.append(f"{path}: its runs are not the rows of {rel}")
    return out + _page_problems(found, want_pages, sentences)
