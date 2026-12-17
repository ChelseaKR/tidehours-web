"""What scripts/check_site.py holds a build to for the flood levels and the
live gauge reading (docs/DECISIONS.md 0079). It lives here, beside
flood.py, so that check_site.py only has to call it.

The site's rule is that its numbers are predictions, not observations. The
live reading is the one exception, and this is where the exception is kept
narrow:

- Every station page still says its own numbers are predictions, not
  observed water levels.
- The build never writes an observation. The live section is hidden, its
  reading is empty, and nothing in it is a number.
- Only the page of a station whose gauge is in data/flood.json has the
  section and the script, and only with the switch on. The script names
  one host, NOAA's data service. No other page names it in a script.
- A page with the section says the reading is an observation and that
  every other number is a prediction, and names the National Weather
  Service as the source of flood watches, warnings and advisories.
- The privacy page says the reader's browser asks NOAA, exactly while the
  switch is on.

The flood levels section is rebuilt from the page's own tide tables and
compared word for word, so a level, a reaching tide or the caveat cannot
drift from what flood.py would write. With a switch off, no trace of its
feature may be anywhere in the build.
"""

from __future__ import annotations

import datetime as dt
import html as htmllib
import re
from pathlib import Path
from typing import Any

from . import flood
from .catalog import Station

SCRIPT = re.compile(r"<script.*?</script>", re.S)
TAG = re.compile(r"<[^>]+>")
DAY_SECTION = re.compile(r'<section class="day"[^>]*\bdata-date="(\d{4}-\d{2}-\d{2})">(.*?)</section>', re.S)
HIGH_ROW = re.compile(
    r'<tr class="ev-high"><th scope="row">High</th><td><time datetime="[^"]*">([^<]*)</time></td>'
    r"<td>([−\d.]+) ft "
)
FLOOD_SECTION = re.compile(
    r'<section class="flood" aria-labelledby="flood" data-flood="([^"]*)" data-flood-minor="([^"]*)" '
    r'data-flood-reach="([^"]*)">(.*?)</section>',
    re.S,
)
LIVE_SECTION = re.compile(
    r'<section class="live callout" id="live-water" aria-labelledby="live" data-live="([^"]*)" hidden>(.*?)</section>',
    re.S,
)
PARAGRAPH = re.compile(r'<p class="([a-z-]+)">(.*?)</p>', re.S)
HEADING = re.compile(r'<h2 id="(?:flood|live)">(.*?)</h2>', re.S)
HREF = re.compile(r'href="([^"]*)"')
PREDICTIONS = "They are predictions, not observed water levels"
NOAA_HOST = "api.tidesandcurrents.noaa.gov/api/"
FLOOD_TRACES = ('class="flood', "data-flood")
LIVE_TRACES = ("live-water", "data-live", "live-reading", "tidehoursLive", NOAA_HOST)
PRIVACY_SECTION = re.compile(r'<h2 id="live">(.*?)</h2>\s*<p>(.*?)</p>', re.S)


def plain(fragment: str) -> str:
    return " ".join(htmllib.unescape(TAG.sub("", fragment)).split())


def page_highs(body: str) -> tuple[list[dt.date], list[flood.High]]:
    """The page's days and its predicted high tides, read from its tables."""
    dates: list[dt.date] = []
    highs: list[flood.High] = []
    for iso, section in DAY_SECTION.findall(body):
        date = dt.date.fromisoformat(iso)
        dates.append(date)
        for time, height in HIGH_ROW.findall(section):
            highs.append(flood.High(date, time, float(height.replace("−", "-"))))
    return dates, highs


def _check_levels(where: str, body: str, want: dict[str, Any] | None) -> list[str]:
    found = FLOOD_SECTION.findall(body)
    if want is None:
        return [f"{where}: a flood levels section on a page that is due none"] if found else []
    if len(found) != 1:
        return [f"{where}: {len(found)} flood levels sections, exactly 1 expected"]
    source, minor, reach, inner = found[0]
    problems = []
    if (source, minor, reach) != (want["source"], want["minor"], want["reach"]):
        problems.append(
            f"{where}: flood levels stamped {(source, minor, reach)}, "
            f"expected {(want['source'], want['minor'], want['reach'])}"
        )
    heading = HEADING.search(inner)
    if heading is None or plain(heading.group(1)) != want["heading"]:
        problems.append(f"{where}: the flood levels heading is not {want['heading']!r}")
    expect = {
        "flood-levels": want["levels"],
        "flood-reach": want["reaching"],
        "flood-caveat": (
            f"{want['caveat']} {want['nws_before']} {want['nws_link']}. {want['noaa_before']} {want['noaa_link']}."
        ),
        "meta": want["meta"],
    }
    shown = {name: plain(text) for name, text in PARAGRAPH.findall(inner)}
    for name, words in expect.items():
        if shown.get(name) != words:
            problems.append(f"{where}: the flood levels section's {name} reads {shown.get(name)!r}, expected {words!r}")
    if len(shown) != len(expect):
        problems.append(f"{where}: the flood levels section has {len(shown)} paragraphs, {len(expect)} expected")
    links = [htmllib.unescape(h) for h in HREF.findall(inner)]
    if links != [want["nws_url"], want["noaa_url"]]:
        problems.append(f"{where}: the flood levels section links to {links}")
    if not body.find("</table>") < body.find('<section class="flood"') < body.find('id="what"'):
        problems.append(f"{where}: the flood levels section is not between the tide tables and the closing notes")
    return problems


def _check_live(where: str, text: str, body: str, want: dict[str, Any] | None) -> list[str]:
    found = LIVE_SECTION.findall(body)
    scripts = "".join(SCRIPT.findall(text))
    if want is None:
        traces = [t for t in LIVE_TRACES if t in text]
        return [f"{where}: {t!r} on a page that is due no live reading" for t in traces]
    if len(found) != 1:
        return [f"{where}: {len(found)} live reading sections, exactly 1 expected (hidden, as the build leaves it)"]
    station, inner = found[0]
    problems = []
    if station != want["station"]:
        problems.append(f"{where}: the live reading asks for station {station!r}")
    if '<p id="live-reading"></p>' not in inner:
        problems.append(f"{where}: the build wrote something into the live reading")
    if any(ch.isdigit() for ch in plain(inner)):
        problems.append(f"{where}: a number in the live reading section, which the build must leave empty")
    heading = HEADING.search(inner)
    if heading is None or plain(heading.group(1)) != want["heading"]:
        problems.append(f"{where}: the live reading heading is not {want['heading']!r}")
    words = f"{want['source']} {want['nws_before']} {want['nws_link']}."
    shown = [plain(p) for name, p in PARAGRAPH.findall(inner) if name == "live-source"]
    if shown != [words]:
        problems.append(f"{where}: the live reading's source line reads {shown!r}, expected {words!r}")
    if [htmllib.unescape(h) for h in HREF.findall(inner)] != [want["nws_url"]]:
        problems.append(f"{where}: the live reading section's links are not the one to the forecast")
    if scripts.count("var tidehoursLive") != 1 or scripts.count(NOAA_HOST) != 1:
        problems.append(f"{where}: the live reading's script is missing, doubled or names NOAA's service twice")
    if not body.find('class="lead"') < body.find('id="live-water"') < body.find('<section class="day"'):
        problems.append(f"{where}: the live reading is not between the lead and the first day")
    return problems


def check(
    root: Path,
    stations: list[Station],
    *,
    flood_on: bool = False,
    live_on: bool = False,
    flood_file: Path | None = None,
) -> list[str]:
    problems: list[str] = []
    if live_on and not flood_on:
        return ["the live reading is on without the flood levels"]
    gauges, retrieved = flood.load(flood_file) if flood_on else ({}, "")
    text_of = flood.copy() if flood_on else {}
    station_pages = set()
    for s in stations:
        f = root / "stations" / s.id / "index.html"
        if not f.exists():
            continue
        station_pages.add(f)
        where = f"stations/{s.id}"
        text = f.read_text(encoding="utf-8")
        body = SCRIPT.sub("", text)
        if PREDICTIONS not in body:
            problems.append(f"{where}: does not say its numbers are predictions, not observed water levels")
        levels: dict[str, Any] | None = None
        live: dict[str, Any] | None = None
        if flood_on:
            dates, highs = page_highs(body)
            if len(dates) != 2:
                problems.append(
                    f"{where}: {len(dates)} days on the page, 2 expected, to check the flood levels against"
                )
                continue
            levels = flood.block(
                gauges.get(s.id),
                station_id=s.id,
                lat=s.lat,
                lon=s.lon,
                dates=dates,
                highs=highs,
                retrieved=retrieved,
                text=text_of,
            )
            if live_on:
                live = flood.live_block(gauges.get(s.id), station_id=s.id, lat=s.lat, lon=s.lon, text=text_of)
        problems += _check_levels(where, body, levels)
        problems += _check_live(where, text, body, live)
    for f in sorted(root.rglob("*.html")):
        rel = f.relative_to(root).as_posix()
        text = f.read_text(encoding="utf-8")
        if f not in station_pages:
            problems += [
                f"{rel}: {t!r} on a page that is not a station's" for t in FLOOD_TRACES + LIVE_TRACES if t in text
            ]
        if rel == "privacy/index.html":
            said = [(plain(h), plain(p)) for h, p in PRIVACY_SECTION.findall(text)]
            want = [(text_of["privacy"]["heading"], text_of["privacy"]["body"])] if live_on else []
            if said != want:
                problems.append(f"{rel}: the live water section reads {said!r}, expected {want!r}")
    return problems
