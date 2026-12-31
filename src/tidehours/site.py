"""Renders the static site: a page per station (today and tomorrow), state
and region indexes, the king-tide pages, about, privacy, terms, the list of
printable calendars and posters, 404, sitemap and robots.txt. Every number
on a page is computed at build time from NOAA's constants
(docs/DECISIONS.md 0002); nothing is fetched while building."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import re
import shutil
import string
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

import numpy as np
from jinja2 import Environment, PackageLoader, StrictUndefined, Template, select_autoescape

from . import (
    aboutfigs,
    affiliate,
    booklets,
    calendars,
    clocklinks,
    custom,
    flood,
    gifts,
    indexnow,
    kingfeeds,
    kingtides,
    ktformat,
    llms,
    moon,
    posters,
    printables,
    printshop,
    rings,
    schema,
    sister,
    stateyear,
    subordinate,
    tideclock,
    yearpage,
)
from .catalog import DATA_DIR, STATE_NAMES, Catalog, Station, tidy_name
from .days import Day, feet, local_midnight, local_today, long_date, short_date, station_day
from .engine import Offsets
from .zones import UNKNOWN as ZONE_UNKNOWN
from .zones import label as zone_label

DEFAULT_BASE_URL = "https://tidehours.com/"
# A link to the Tide Hours shop on Etsy, as every Etsy link on the site is
# written (printshop.URL_PATTERN, calendars, posters, gifts).
ETSY_LINK = 'href="https://www.etsy.com/'
# Analytics regions where analytics_storage defaults to denied (EEA, UK, CH),
# as on the portfolio's other sites.
GA4_DENIED_REGIONS = [
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU", "IS", "IE", "IT", "LV",
    "LI", "LT", "LU", "MT", "NL", "NO", "PL", "PT", "RO", "SK", "SI", "ES", "SE", "GB", "CH",
]  # fmt: skip

OTHER = "other"
# Region pages that moved (docs/DECISIONS.md 0017): the old path is built as a
# noindex stub, out of the sitemap, that sends visitors to the new page. The
# site is static files on S3 behind CloudFront, with no redirect rules.
MOVED_REGIONS = {
    "states/pr/st-croix-island/": "states/vi/st-croix-island/",
    "states/pr/st-johns-island/": "states/vi/st-johns-island/",
    "states/pr/st-thomas-island/": "states/vi/st-thomas-island/",
}
OTHER_NAME = "Stations without a state"


def indexable(station: Station) -> bool:
    """Whether a station's page asks search engines to index it.

    Harmonic stations are indexed, and so are subordinate stations: each
    shows its own times and heights (its reference's moved and scaled by
    NOAA's published corrections), its own name, coordinates, corrections and
    nearby list (docs/DECISIONS.md 0033, superseding 0013's noindex). The
    exception is a twin, whose corrections leave every time and every high
    tide as its reference's: it is served, linked and followed, but carries
    ``noindex`` with a canonical link to the reference station's page, and is
    left out of the sitemap (and so of IndexNow)."""
    return station.twin_of is None


# A region page lists its stations, and its state page lists the same
# stations under the same heading, so a region of one or two stations is a
# near-empty copy of part of its state page (about 120 to 130 words). Those
# pages are served, linked and followed, but carry noindex and are left out of
# the sitemap and lastmod.json (docs/DECISIONS.md 0022). Their stations are
# linked from the state page either way, and each station page is indexed or
# not by its own rule (indexable above).
REGION_MIN_STATIONS = 3


def region_indexable(region: Region) -> bool:
    """Whether a region page asks search engines to index it: only when it
    lists at least REGION_MIN_STATIONS stations (docs/DECISIONS.md 0022)."""
    return len(region.stations) >= REGION_MIN_STATIONS


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "region"


# A station page's <title> (and og:title): the longest of these that fits in
# TITLE_MAX characters, else the shortest (docs/DECISIONS.md 0020). The words
# follow what people search for: the place, then "tides", "today", "high and
# low" and "tide chart" (0032). A name too long for the first keeps "tide
# chart", the words searched most after "tides", before "high and low" (0088).
TITLE_MAX = 60
TITLE_TIERS = (
    "{} tides today: high and low tide chart",
    "{} tides today: tide chart",
    "{} tides today: high and low",
    "{} tides today",
    "{} tides",
)


def fit(tiers: tuple[str, ...], *args: object) -> str:
    """The first of `tiers`, formatted, that fits in TITLE_MAX characters,
    else the last."""
    for tier in tiers:
        title = tier.format(*args)
        if len(title) <= TITLE_MAX:
            return title
    return title


def station_title(name: str) -> str:
    return fit(TITLE_TIERS, name)


PLACE_NAMES_FILE = Path(__file__).parent / "copy" / "place_names.json"

# Copied to the site's root unchanged (docs/DECISIONS.md 0042). The images are
# drawn once and committed (scripts/share_image.py); the build draws nothing.
STATIC_DIR = Path(__file__).parent / "static"
STATIC_FILES = ("share.png", "favicon.ico", "apple-touch-icon.png", "icon-192.png", "icon-512.png", "manifest.json")


def place_names(path: Path = PLACE_NAMES_FILE) -> dict[str, dict[str, str]]:
    """Station id -> its entry in copy/place_names.json (0032)."""
    data: dict[str, dict[str, str]] = json.loads(path.read_text(encoding="utf-8"))["stations"]
    return data


def place_name(station: Station, names: dict[str, dict[str, str]]) -> str:
    """The name a station page leads with: the searched-for place name from
    copy/place_names.json while the station's display name is still the one
    the entry is pinned to, else the display name."""
    entry = names.get(station.id)
    if entry is not None and entry["station"] == station.display_name:
        return entry["name"]
    return station.display_name


# A state page links each station's tide chart; a region page lists every
# station's highs and lows for the day, which is the "tide schedule" people
# search a region for (docs/DECISIONS.md 0088).
STATE_TITLE_TIERS = ("{} tides today: tide charts for {} stations", "{} tides today: {} stations", "{} tides")
REGION_TITLE_TIERS = ("{} tides today: tide schedule", "{} tides today: tide times", "{} tides today", "{} tides")
REGION_TITLE_TIERS_UNDATED = REGION_TITLE_TIERS[1:]


def state_title(state: State) -> str:
    if state.code == OTHER:
        return f"{state.name}: {state.count} tide stations"
    return fit(STATE_TITLE_TIERS, state.name, state.count)


def region_place(region: Region, state: State) -> str:
    """A region's name with its state after it, unless the label already
    names the state ("Alabama", "Christina River, Delaware", "Florida Keys"),
    so no page says "Alabama, Alabama" (0032)."""
    if state.code == OTHER or re.search(rf"\b{re.escape(state.name)}\b", region.name, re.I):
        return region.name
    return f"{region.name}, {state.name}"


def region_title(region: Region, state: State, hub_date: dt.date | None) -> str:
    """ "tide schedule" only on a page that lists its stations' times: one
    with no day (hub_day) shows names only and keeps "tide times" (0088)."""
    return fit(REGION_TITLE_TIERS if hub_date else REGION_TITLE_TIERS_UNDATED, region_place(region, state))


def region_description(region: Region, state: State, hub_date: dt.date | None) -> str:
    """A region page's meta description (0088). With a day, what the page
    lists, dated so the text is true whenever it is read: the highs and lows
    at each of its stations. Without one, with a single station, or when
    even the shortest form is too long, the description the page had before."""
    place, count = region_place(region, state), len(region.stations)
    stations = f"each of {count} NOAA tide stations" if count != 1 else "1 NOAA tide station"
    before = f"Today's high and low tide times and a tide chart for {stations} in {place}."
    if hub_date is None or count == 1:
        return before
    lead = f"{place} tide schedule for {short_date(hub_date)}: high and low tide times at {count} NOAA stations."
    tiers = (
        f"{lead} Each place links to its tide chart and the next day's tides.",
        f"{lead} Each place links to its tide chart.",
        lead,
    )
    return next((t for t in tiers if len(t) <= DESCRIPTION_MAX), before)


# A station page's meta description: the day's highs and lows, today's and
# tomorrow's when they fit in DESCRIPTION_MAX characters (0032). Dates, not
# "today": the description is true whenever it is read.
DESCRIPTION_MAX = 155


def day_answer(day: Day) -> str:
    """ "high 5:40 AM (5.6 ft), 6:12 PM (4.9 ft); low 11:58 AM (0.8 ft)"; a
    kind the day has none of says so."""
    if not day.events:
        return "no high or low tide predicted"
    parts = []
    for kind in ("High", "Low"):
        times = [f"{e.time} ({e.height_ft})" for e in day.events if e.kind == kind]
        parts.append(f"{kind.lower()} {', '.join(times)}" if times else f"no {kind.lower()} tide")
    return "; ".join(parts)


def station_description(name: str, days: list[Day], extra: str = "") -> str:
    first, second = days[0], days[1]
    today = f"{name} tides {short_date(first.date)}: {day_answer(first)}."
    tiers = (
        f"{today} {short_date(second.date)}: {day_answer(second)}.",
        f"{today} {short_date(second.date)} too, with a tide chart.",
        today,
        f"{name} high and low tides, {short_date(first.date)} and {short_date(second.date)}.",
    )
    text = next((t for t in tiers if len(t) <= DESCRIPTION_MAX), tiers[-1])
    if extra and len(f"{text} {extra}") <= DESCRIPTION_MAX:
        text = f"{text} {extra}"
    return text


STATE_DAY_FILE = Path(__file__).parent / "copy" / "state_day.json"


@dataclass(frozen=True)
class StateDay:
    """The one place a state page shows the day's highs and lows for
    (docs/DECISIONS.md 0066): its station, the short name the description
    uses, and its first day as built."""

    station: Station
    name: str
    day: Day


STATE_TOWNS_FILE = Path(__file__).parent / "copy" / "state_towns.json"


def state_towns_entries(path: Path = STATE_TOWNS_FILE) -> dict[str, list[dict[str, str]]]:
    """State code -> its entries in copy/state_towns.json (0089)."""
    data: dict[str, list[dict[str, str]]] = json.loads(path.read_text(encoding="utf-8"))["states"]
    return data


def state_towns(state: State, entries: dict[str, list[dict[str, str]]]) -> list[tuple[Station, str]]:
    """The searched-for places a state page links near its top (0089), in
    the file's order: each entry whose station is one of the state's
    stations in this build, with the display name the entry is pinned to
    and the link text a part of that name. An entry that no longer applies
    is left out; with none left, the page shows no list."""
    ours = {s.id: s for r in state.regions for s in r.stations} | {s.id: s for s in state.unregioned}
    out: list[tuple[Station, str]] = []
    for e in entries.get(state.code, []):
        s = ours.get(e["id"])
        if s is None or s.display_name != e["station"] or e["name"] not in s.display_name:
            continue
        out.append((s, e["name"]))
    return out


def state_day_entries(path: Path = STATE_DAY_FILE) -> dict[str, dict[str, str]]:
    """State code -> its entry in copy/state_day.json (0066)."""
    data: dict[str, dict[str, str]] = json.loads(path.read_text(encoding="utf-8"))["states"]
    return data


def state_day(state: State, entries: dict[str, dict[str, str]], first_days: dict[str, Day]) -> StateDay | None:
    """The state's entry when it still applies: the station is one of the
    state's stations in this build, its page is indexed, its display name is
    the one the entry is pinned to, and the short name is part of it. Else
    None, and the page shows no such line."""
    entry = entries.get(state.code)
    if entry is None or entry["id"] not in first_days:
        return None
    station = next((s for r in state.regions for s in r.stations if s.id == entry["id"]), None)
    if station is None:
        station = next((s for s in state.unregioned if s.id == entry["id"]), None)
    if (
        station is None
        or not indexable(station)
        or station.display_name != entry["station"]
        or entry["name"] not in station.display_name
    ):
        return None
    return StateDay(station, entry["name"], first_days[station.id])


def day_times(day: Day) -> str:
    """ "high 4:50 AM, 4:54 PM; low 10:36 AM, 11:10 PM": `day_answer`
    without the heights, since a state page names no datum (0039, 0066)."""
    if not day.events:
        return "no high or low tide predicted"
    parts = []
    for kind in ("High", "Low"):
        times = [e.time for e in day.events if e.kind == kind]
        parts.append(f"{kind.lower()} {', '.join(times)}" if times else f"no {kind.lower()} tide")
    return "; ".join(parts)


def state_description(state: State, sd: StateDay | None) -> str:
    """A state page's meta description (0066). With a place, its highs and
    lows on the built date lead, dated so the text is true whenever it is
    read; then the station count when it fits in DESCRIPTION_MAX. Without
    one, or when even the shortest form is too long, the description the
    page had before."""
    where = "that NOAA lists without a state" if state.code == OTHER else f"in {state.name}"
    before = (
        f"Today's tide times at {state.count} NOAA tide stations {where}, by region: "
        "high and low tides and a tide curve for each."
    )
    if sd is None or not sd.day.events:
        return before
    lead = f"{state.name} tides {short_date(sd.day.date)} at {sd.name}: {day_times(sd.day)}."
    tiers = (
        f"{lead} Tide times for {state.count} NOAA stations, by region.",
        f"{lead} Times for {state.count} stations.",
        lead,
    )
    return next((t for t in tiers if len(t) <= DESCRIPTION_MAX), before)


def state_day_zone(sd: StateDay) -> str | None:
    """The zone the state page's line is in, as `hub_zone` names it."""
    label = zone_label(sd.station.tz)
    return None if label == ZONE_UNKNOWN else re.sub(r" \([^()]*\)$", "", label)


# NOAA's region names with typos or case slips, written right
# (docs/DECISIONS.md 0020). The region's URL keeps NOAA's name.
REGION_FIXES = {
    "Hawaiin Islands": "Hawaiian Islands",
    "St. Johns Island": "St. John Island",
    "Chesapeake Bay, western shore": "Chesapeake Bay, Western Shore",
}
REGION_SUFFIXES = ("-cont.", ", etc.")


def region_label(region: str, state_name: str | None) -> str:
    """How a region's name reads on the site: NOAA's typos fixed, out of
    capitals ("MAINE and NEW HAMPSHIRE" -> "Maine and New Hampshire"),
    without NOAA's page-break "-cont." or ", etc.", and without a leading
    "STATE, " part on that state's own pages ("FLORIDA, East Coast" -> "East
    Coast"). The region's page and URL are NOAA's region, unchanged."""
    label = tidy_name(REGION_FIXES.get(region, region))
    for suffix in REGION_SUFFIXES:
        label = label.removesuffix(suffix)
    head, sep, rest = label.partition(",")
    if sep and state_name and head.strip().lower() == state_name.lower():
        rest = rest.strip()
        label = string.capwords(rest) if rest == rest.lower() else rest[:1].upper() + rest[1:]
    return label


def tell_apart(code: str, regions: list[Region]) -> None:
    """Give two regions of one state that `region_label` names alike their
    own labels (docs/DECISIONS.md 0023). NOAA splits a region across a page
    break ("MAINE, outer coast" and "MAINE, outer coast-cont."), so its own
    detail is only "continued"; the parts are told apart by where NOAA puts
    their stations, "(north)" and "(south)", as NOAA writes "(inside)" and
    "(outside)". That holds only when every station of one part is north of
    every station of the other; anything else stops the build."""
    by_label: dict[str, list[Region]] = defaultdict(list)
    for r in regions:
        by_label[r.name].append(r)
    for label, same in by_label.items():
        if len(same) == 1:
            continue
        if len(same) > 2:
            raise ValueError(f"{code}: {len(same)} regions are labeled {label!r}")
        south, north = sorted(same, key=lambda r: min(s.lat for s in r.stations))
        if max(s.lat for s in south.stations) >= min(s.lat for s in north.stations):
            raise ValueError(f"{code}: the two {label!r} regions overlap north to south")
        south.name, north.name = f"{label} (south)", f"{label} (north)"


@dataclass
class Config:
    base_url: str = DEFAULT_BASE_URL
    ga4_measurement_id: str = ""
    app_store_url: str = ""
    states: set[str] | None = None  # None builds every state
    # Amazon Associates tracking ID. Empty (the default) means off: no
    # affiliate link anywhere (docs/DECISIONS.md 0016).
    amazon_tag: str = ""
    # The Tide Hours shop on Etsy. Empty (the default) means off: no link
    # anywhere (docs/DECISIONS.md 0029).
    print_shop_url: str = ""
    # The list of printed booklets on sale. None (the default) reads the
    # committed list, copy/booklets.json; a test passes its own
    # (docs/DECISIONS.md 0030).
    booklets_file: Path | None = None
    # The list of printable calendars on sale in the Tide Hours shop on
    # Etsy. None (the default) reads the committed list, copy/calendars.json;
    # a test passes its own (docs/DECISIONS.md 0035).
    calendars_file: Path | None = None
    # The list of printable posters on sale there. None (the default) reads
    # the committed list, copy/posters.json; a test passes its own
    # (docs/DECISIONS.md 0037).
    posters_file: Path | None = None
    # The other Tide Hours products the tide gifts page lists. None (the
    # default) reads the committed list, copy/gifts.json; a test passes its
    # own (docs/DECISIONS.md 0041).
    gifts_file: Path | None = None
    # The made-to-order calendar station pages link to. None (the default)
    # reads the committed file, copy/custom_calendar.json; a test passes its
    # own (docs/DECISIONS.md 0077).
    custom_calendar_file: Path | None = None
    # The heading of the list of more places in a station's region. None
    # (the default) reads copy/more_places.json, which is not committed
    # until the owner approves its wording, so the list is off; a test
    # passes its own (docs/DECISIONS.md 0043).
    more_places_file: Path | None = None
    # The book the tide calendars page names under each state. None (the
    # default) reads the committed list, copy/state_books.json; a test
    # passes its own (docs/DECISIONS.md 0075).
    state_books_file: Path | None = None
    # The king-tide calendar feeds (kingfeeds.py). False (the default) means
    # off: no .ics file and no sentence on any page (docs/DECISIONS.md 0081).
    king_feeds: bool = False
    # Flood levels on station pages, and the live gauge reading, which
    # needs them. Both off by default (docs/DECISIONS.md 0079). `flood_file`
    # None reads the committed data/flood.json; a test passes its own.
    flood: bool = False
    live_water: bool = False
    flood_file: Path | None = None
    # The tide clock page, and each station page's tide clock section and
    # clock face. False (the default) means off: none of them, and no link
    # (docs/DECISIONS.md 0082). `tide_clock_file` None reads the committed
    # data/tideclock.json; a test passes its own.
    tide_clock: bool = False
    tide_clock_file: Path | None = None
    # Amazon searches for tide clocks on the tide clock page. False (the
    # default) means off: no link and no mention (docs/DECISIONS.md 0093).
    # Needs `tide_clock`.
    tide_clock_links: bool = False
    # A year page for each station whose page links to a book or calendar
    # for yearpage.YEAR, and the station page's link to it. False (the
    # default) means off: no page and no link (docs/DECISIONS.md 0087).
    year_pages: bool = False
    # A page per state for those year pages, at /states/<code>/<year>/, and
    # each year page's link to it. Needs year_pages. False (the default)
    # means off: no page and no link (docs/DECISIONS.md 0090).
    state_year_pages: bool = False
    # State and region pages name the coast books of the stations they
    # list, with Amazon's disclosure. False (the default) means off: no
    # sentence on either, and the privacy page as before
    # (docs/DECISIONS.md 0091).
    hub_books: bool = False


@dataclass
class Region:
    state: str
    name: str
    slug: str
    stations: list[Station] = field(default_factory=list)

    @property
    def path(self) -> str:
        return f"states/{self.state.lower()}/{self.slug}/"


@dataclass
class State:
    code: str
    name: str
    regions: list[Region]
    unregioned: list[Station]

    @property
    def path(self) -> str:
        return f"states/{self.code.lower()}/"

    @property
    def count(self) -> int:
        return sum(len(r.stations) for r in self.regions) + len(self.unregioned)


def group(stations: list[Station]) -> list[State]:
    by_state: dict[str, list[Station]] = defaultdict(list)
    for s in stations:
        by_state[s.state or OTHER].append(s)
    out: list[State] = []
    for code in sorted(by_state, key=lambda c: (c == OTHER, STATE_NAMES.get(c, c))):
        regions: dict[str, Region] = {}
        unregioned: list[Station] = []
        for s in sorted(by_state[code], key=lambda s: s.name.lower()):
            if s.region is None:
                unregioned.append(s)
                continue
            r = regions.get(s.region)
            if r is None:
                r = regions[s.region] = Region(code, region_label(s.region, STATE_NAMES.get(code)), slug(s.region))
            r.stations.append(s)
        tell_apart(code, list(regions.values()))
        slugs = [r.slug for r in regions.values()]
        if len(slugs) != len(set(slugs)):
            raise ValueError(f"{code}: two regions share a URL slug")
        name = OTHER_NAME if code == OTHER else STATE_NAMES.get(code)
        if name is None:
            raise ValueError(f"no name for state code {code!r}")
        out.append(State(code, name, sorted(regions.values(), key=lambda r: r.name.lower()), unregioned))
    return out


REGION_ORDER_FILE = Path(__file__).parent / "copy" / "region_order.json"


def region_order(path: Path = REGION_ORDER_FILE) -> dict[str, list[str]]:
    """State code -> its regions' URL slugs in coast order, from
    copy/region_order.json (docs/DECISIONS.md 0039). Refuses a state code
    the site does not name, the "other" group, a slug listed twice, and
    anything that is not a list of slugs."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if set(data) != {"about", "states"} or not isinstance(data["states"], dict):
        raise ValueError(f"{path.name}: expected exactly 'about' and 'states'")
    order: dict[str, list[str]] = {}
    for code, slugs in data["states"].items():
        if code not in STATE_NAMES or code == OTHER:
            raise ValueError(f"{path.name}: {code!r} is not a state on this site")
        if not isinstance(slugs, list) or not all(isinstance(x, str) and x == slug(x) for x in slugs):
            raise ValueError(f"{path.name}: {code}: expected a list of region URL slugs")
        if len(slugs) != len(set(slugs)):
            raise ValueError(f"{path.name}: {code}: a region is listed twice")
        order[code] = slugs
    return order


def coast_order(state: State, order: dict[str, list[str]]) -> list[Region]:
    """A state's regions in the order its state page lists them (0039): the
    order in copy/region_order.json when the state is listed there, which
    must name each of its regions exactly once; otherwise north to south by
    the average latitude of each region's stations, then by name. The
    "other" group keeps its alphabetical order."""
    if state.code == OTHER:
        return list(state.regions)
    listed = order.get(state.code)
    if listed is None:
        return sorted(state.regions, key=lambda r: (-sum(s.lat for s in r.stations) / len(r.stations), r.name.lower()))
    by_slug = {r.slug: r for r in state.regions}
    unknown = [x for x in listed if x not in by_slug]
    missing = [x for x in by_slug if x not in listed]
    if unknown or missing:
        raise ValueError(f"region_order.json: {state.code}: unknown regions {unknown}, regions not listed {missing}")
    return [by_slug[x] for x in listed]


def hub_day(region: Region, first_days: dict[str, Day]) -> dt.date | None:
    """The date a region page's times are for (0039): its stations' first
    day as built, which is the same date for every US station at 11:20 UTC
    (0002). None when the stations' dates differ, and then the page shows
    names only, as before."""
    dates = {first_days[s.id].date for s in region.stations}
    return dates.pop() if len(dates) == 1 else None


def hub_zone(region: Region) -> str | None:
    """The zone a region page's times are in, as the station pages name it
    without the abbreviation ("Pacific Time"), since the heading already
    sets it in parentheses; None when its stations span two zones or the
    zone has no name."""
    zones = {s.tz for s in region.stations}
    if len(zones) != 1:
        return None
    label = zone_label(zones.pop())
    return None if label == ZONE_UNKNOWN else re.sub(r" \([^()]*\)$", "", label)


# The home page's groups of states (docs/DECISIONS.md 0040), each in coast
# order. Florida has a coast in two groups and is listed in both.
COAST_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Pacific coast, north to south", ("WA", "OR", "CA")),
    ("Alaska", ("AK",)),
    ("Hawaii and the Pacific islands", ("HI", "GU", "MP", "AS", "UM")),
    (
        "Atlantic coast, north to south",
        ("ME", "NH", "MA", "RI", "CT", "NY", "NJ", "PA", "DE", "MD", "DC", "VA", "NC", "SC", "GA", "FL"),
    ),
    ("Gulf Coast, east to west", ("FL", "AL", "MS", "LA", "TX")),
    ("Caribbean", ("PR", "VI")),
    ("Other", (OTHER,)),
)


def coast_groups(states: list[State]) -> list[tuple[str, list[State]]]:
    """The home page's groups, each with the states of this build in the
    group's order; a group with none is left out. A state in no group stops
    the build, so none can fall off the home page."""
    by_code = {st.code: st for st in states}
    grouped = {code for _, codes in COAST_GROUPS for code in codes}
    lost = sorted(set(by_code) - grouped)
    if lost:
        raise ValueError(f"states in no home page group: {lost}")
    out = [(name, [by_code[c] for c in codes if c in by_code]) for name, codes in COAST_GROUPS]
    return [(name, sts) for name, sts in out if sts]


def coast_neighbors(state: State, groups: list[tuple[str, list[State]]]) -> list[tuple[str, list[State]]]:
    """The home page's coast groups (0040) that hold this state and at least
    one other, for the foot of its state page (0043): Maine's page lists the
    Atlantic coast, Florida's both of its coasts. Alaska and the stations
    without a state have no other state in their group, so none."""
    return [(name, sts) for name, sts in groups if len(sts) > 1 and any(s.code == state.code for s in sts)]


def sibling_regions(state: State, regions: list[Region]) -> list[Region]:
    """Every region of a region page's state, in its state page's coast
    order, for the foot of the region page (0043); none for a state of one
    region, or for the stations without a state, whose regions are in no
    order along a coast."""
    return regions if state.code != OTHER and len(regions) > 1 else []


# The list of more places in a station's region, under Nearby (0043). Its
# heading is new wording waiting for the owner's approval: the file is not
# committed, and without it no station page has the list.
MORE_PLACES_FILE = Path(__file__).parent / "copy" / "more_places.json"
MORE_PLACES_MAX = 6


def more_places_heading(path: Path | None = None) -> str | None:
    """The list's heading, with "{region}" for the region's name, or None
    when copy/more_places.json is absent."""
    f = path or MORE_PLACES_FILE
    if not f.is_file():
        return None
    heading = json.loads(f.read_text(encoding="utf-8"))["heading"]
    if not isinstance(heading, str) or "{region}" not in heading:
        raise ValueError(f"{f.name}: the heading must name {{region}}")
    return heading


def more_places(
    station: Station, region: Region | None, shown: list[tuple[Station, float]]
) -> list[tuple[Station, float]]:
    """The other stations in a station's region that its Nearby list does not
    already show, nearest first, at most MORE_PLACES_MAX."""
    if region is None:
        return []
    skip = {s.id for s, _ in shown} | {station.id}
    rest = sorted(
        ((s, distance_km(station, s)) for s in region.stations if s.id not in skip), key=lambda x: (x[1], x[0].id)
    )
    return rest[:MORE_PLACES_MAX]


def places_json(stations: list[Station], searched: dict[str, dict[str, str]]) -> str:
    """/places.json, the home page's find list (0040): one row per station
    page, [id, display name], with the searched-for name from
    copy/place_names.json as a third item when the station has one. Compact,
    in id order."""
    rows: list[list[str]] = []
    for s in sorted(stations, key=lambda s: s.id):
        name = place_name(s, searched)
        rows.append([s.id, s.display_name] + ([name] if name != s.display_name else []))
    return json.dumps(rows, ensure_ascii=False, separators=(",", ":"))


def both_days(cat: Catalog, stations: list[Station], now: dt.datetime) -> dict[str, list[Day]]:
    """Each station's date at build time and the next, computed once: the
    station pages show both, and the region pages each station's first day
    (0039). The page's script says which of them is "today" when it is
    read (0002)."""
    out: dict[str, list[Day]] = {}
    for s in stations:
        first = local_today(s, now)
        p = cat.predictor(s.id)
        out[s.id] = [station_day(s, p, first), station_day(s, p, first + dt.timedelta(days=1))]
    return out


def searched_names(state: State, searched: dict[str, dict[str, str]]) -> dict[str, str]:
    """Station id -> the searched-for name its page leads with (0032), for
    the stations of a state that have one: the state page's find box
    matches it too (0039)."""
    out: dict[str, str] = {}
    for s in [*(s for r in state.regions for s in r.stations), *state.unregioned]:
        name = place_name(s, searched)
        if name != s.display_name:
            out[s.id] = name
    return out


def distance_km(a: Station, b: Station) -> float:
    la1, la2 = math.radians(a.lat), math.radians(b.lat)
    dla, dlo = la2 - la1, math.radians(b.lon - a.lon)
    h = math.sin(dla / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin(dlo / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(min(1.0, h)))


def nearby(station: Station, pool: list[Station], n: int = 6) -> list[tuple[Station, float]]:
    near = sorted(((s, distance_km(station, s)) for s in pool if s.id != station.id), key=lambda x: (x[1], x[0].id))
    return near[:n]


class Nearby:
    """nearby() for every station at once, vectorized: the same haversine."""

    def __init__(self, pool: list[Station]) -> None:
        self.pool = pool
        self.lat = np.radians(np.array([s.lat for s in pool]))
        self.lon = np.radians(np.array([s.lon for s in pool]))
        self.ids = np.array([s.id for s in pool])

    def _km(self, station: Station) -> Any:
        la1, lo1 = math.radians(station.lat), math.radians(station.lon)
        h = np.sin((self.lat - la1) / 2) ** 2 + math.cos(la1) * np.cos(self.lat) * np.sin((self.lon - lo1) / 2) ** 2
        return 6371.0 * 2 * np.arcsin(np.sqrt(np.minimum(1.0, h)))

    def within(self, station: Station, radius_km: float) -> list[tuple[Station, float]]:
        """Every other station within radius_km, nearest first."""
        km = self._km(station)
        close = np.flatnonzero(km <= radius_km)
        order = close[np.lexsort((self.ids[close], km[close]))]
        return [(self.pool[i], float(km[i])) for i in order if self.pool[i].id != station.id]

    def __call__(self, station: Station, n: int = 6) -> list[tuple[Station, float]]:
        km = self._km(station)
        order = np.lexsort((np.array([s.id for s in self.pool]), km))
        out: list[tuple[Station, float]] = []
        for i in order:
            if self.pool[i].id != station.id:
                out.append((self.pool[i], float(km[i])))
            if len(out) == n:
                break
        return out


# A station page lists other stations in its own state within NEARBY_MILES,
# nearest first, at most NEARBY_MAX; a station with none lists nothing
# (0032).
NEARBY_MILES = 25
NEARBY_KM = NEARBY_MILES / 0.621371
NEARBY_MAX = 6


def neighbors(near: Nearby, station: Station) -> list[tuple[Station, float]]:
    return [(s, km) for s, km in near.within(station, NEARBY_KM) if s.state == station.state][:NEARBY_MAX]


def offset_phrase(minutes: float) -> str:
    """A subordinate station's published time correction, in words."""
    m = round(minutes)
    if m == 0:
        return "at the same time"
    h, rest = divmod(abs(m), 60)
    span = f"{h} h {rest} min" if h and rest else f"{h} h" if h else f"{rest} min"
    return f"{span} {'later' if m > 0 else 'earlier'}"


def env() -> Environment:
    e = Environment(
        loader=PackageLoader("tidehours", "templates"),
        autoescape=select_autoescape(["html", "xml", "jinja"]),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    e.filters["feet"] = feet
    e.filters["short_date"] = short_date
    e.filters["long_date"] = long_date
    e.filters["short_date_iso"] = lambda iso: short_date(dt.date.fromisoformat(iso))
    e.globals.update(
        minutes=offset_phrase,
        height_phrase=subordinate.height_phrase,
        station_title=station_title,
        state_title=state_title,
        region_title=region_title,
        region_description=region_description,
        region_place=region_place,
        station_description=station_description,
        fill=ktformat.fill,
        fmt_date=ktformat.fmt_date,
        fmt_long_date=ktformat.fmt_long_date,
        fmt_range=ktformat.fmt_range,
        fmt_time=ktformat.fmt_time,
        fmt_feet=ktformat.fmt_feet,
        fmt_months=ktformat.fmt_months,
        king_hub_head=king_hub_head,
        calendar_path=kingtides.calendar_path,
        zone_label=zone_label,
        zone_unknown=ZONE_UNKNOWN,
        jsonld_dumps=schema.dumps,
        day_list=yearpage.day_list,
    )
    return e


@dataclass
class Page:
    path: str  # "" for home, "stations/9414290/" etc.
    html: str
    index: bool = True  # False: served with noindex, not in the sitemap or lastmod.json


@dataclass(frozen=True)
class Derived:
    """A subordinate station predicted from the page's station."""

    station: Station
    offsets: Offsets
    km: float


def king_tide_context(cat: Catalog) -> dict[str, Any]:
    datums_raw = json.loads((DATA_DIR / "datums.json").read_text(encoding="utf-8"))
    datums = {k: float(v["mhhwAboveMllwFt"]) for k, v in datums_raw["datums"].items()}
    seasons = kingtides.season(cat, datums)
    # The state calendars' stations: the king-tide page's, then Maine's and
    # Massachusetts's, which have a calendar and are not on that page (0049).
    calendar_seasons = seasons + kingtides.season(cat, datums, stations=kingtides.EAST_STATIONS)
    first, last = kingtides.window()
    copy = json.loads((Path(__file__).parent / "copy" / "king_tides.json").read_text(encoding="utf-8"))
    return {
        "seasons": seasons,
        "calendar_seasons": calendar_seasons,
        "window_start": first,
        "window_end": last,
        "datums_retrieved": datums_raw["retrieved"],
        "datum_epochs": {k: str(v.get("epoch", "")) for k, v in datums_raw["datums"].items()},
        "copy": copy,
    }


@dataclass(frozen=True)
class KingSpan:
    """The runs coming up in one state (or all three): first and last day,
    and the first and last day a station peaks."""

    first: str
    last: str
    peak_first: str
    peak_last: str


def king_span(runs: list[kingtides.Upcoming]) -> KingSpan | None:
    if not runs:
        return None
    peaks = [u.peak.date for u in runs]
    return KingSpan(min(u.first for u in runs), max(u.last for u in runs), min(peaks), max(peaks))


def king_under_way(runs: list[kingtides.Upcoming], today: dt.date) -> list[kingtides.Upcoming]:
    """The king tides under way on `today`: each run that has begun, and each
    run that begins before those have ended (a run that starts a day later at
    another station is part of the same king tides). Empty when no run has
    begun. A station whose run has ended is coming up again with the next
    month's run, which this leaves out (docs/DECISIONS.md 0060)."""
    iso = today.isoformat()
    begun = [u for u in runs if u.first <= iso]
    if not begun:
        return []
    end = max(u.last for u in begun)
    while True:
        shown = [u for u in runs if u.first <= end]
        last = max(u.last for u in shown)
        if last == end:
            return shown
        end = last


def king_spans(runs: list[kingtides.Upcoming], today: dt.date) -> tuple[KingSpan | None, dict[str, KingSpan | None]]:
    """The West Coast span and each state's span that the summaries name: the
    king-tide page's heading, description and state lines, the home page's
    king-tide line and the WA, OR and CA state pages' (docs/DECISIONS.md
    0060). While king tides are under way, they use only those runs; a state
    with none under way keeps its next run's span. Otherwise every run coming
    up, as before. The station rows are not affected: they are every run
    coming up."""
    now = king_under_way(runs, today)
    states = {
        code: king_span([u for u in now if u.season.state == code])
        or king_span([u for u in runs if u.season.state == code])
        for code in ("WA", "OR", "CA")
    }
    return king_span(now or runs), states


@dataclass(frozen=True)
class KingLink:
    """A station page's link to the king-tide page while a run is coming up:
    the station's own run, or the nearest king-tide station's within
    kingtides.NEAR_KM (docs/DECISIONS.md 0015)."""

    up: kingtides.Upcoming
    km: float  # 0 for the station itself

    @property
    def own(self) -> bool:
        return self.km == 0


def king_links(
    stations: list[Station], seasons: list[kingtides.StationSeason], today: dt.date, cat: Catalog
) -> dict[str, KingLink]:
    """Station id -> its king-tide link, for WA, OR and CA stations: a
    king-tide station's own run, or for any other station the nearest
    king-tide station's within kingtides.NEAR_KM, while that run is coming
    up. Out of season, empty."""
    listed: list[tuple[Station, kingtides.StationSeason]] = []
    for k in seasons:
        st = cat.station(k.id)
        if st is None:
            raise ValueError(f"king tides: {k.id} is not in the catalog")
        listed.append((st, k))
    ids = {st.id for st, _ in listed}
    out: dict[str, KingLink] = {}
    for s in stations:
        if s.state not in ("WA", "OR", "CA"):
            continue
        if s.id in ids:
            season, km = next(k for st, k in listed if st.id == s.id), 0.0
        else:
            km, sid = min((distance_km(s, st), st.id) for st, _ in listed)
            if km > kingtides.NEAR_KM:
                continue
            season = next(k for st, k in listed if st.id == sid)
        up = kingtides.upcoming(season, today)
        if up is not None:
            out[s.id] = KingLink(up, km)
    return out


def king_calendar_pages(
    page: Callable[..., None], kt: dict[str, Any], states: list[State], king_common: dict[str, Any], now: dt.datetime
) -> None:
    """Each state's winter calendar page (docs/DECISIONS.md 0024; Maine and
    Massachusetts, 0049). A page's title and description are written for the
    date in its own state's zone, and its times are named in that zone."""
    state_paths = {st.code: st.path for st in states}
    kc: dict[str, Any] = kt["copy"]["en"]
    seasons: list[kingtides.StationSeason] = kt["calendar_seasons"]
    for code, (name, _) in kingtides.CALENDAR_STATES.items():
        hub = kingtides.on_hub(code)
        page(
            kingtides.calendar_path(code),
            "king_tides_state.html.jinja",
            state_code=code,
            state_name=name,
            state_path=state_paths.get(code),
            calendar=kingtides.calendar(seasons, code),
            kt_station_count=sum(1 for k in seasons if k.state == code),
            epochs=kingtides.epochs(seasons, kt["datum_epochs"], code),
            calendar_first=kingtides.CALENDAR_FIRST,
            calendar_last=kingtides.CALENDAR_LAST,
            # A page links the other calendars of its own coast: the West
            # Coast pages each other, as before, and Maine and Massachusetts
            # each other.
            calendar_states={c: pair for c, pair in kingtides.CALENDAR_STATES.items() if kingtides.on_hub(c) == hub},
            on_hub=hub,
            zone_words=kingtides.ZONE_WORDS[kingtides.STATE_ZONES[code]],
            search=kingtides.CALENDAR_SEARCH[code],
            head=king_calendar_head(code, kingtides.calendar(seasons, code), kingtides.today_in(now, code), kc),
            next_line=king_next_line(code, kingtides.calendar(seasons, code), kc),
            state_zone=kingtides.STATE_ZONES[code],
            **king_common,
        )


def king_next_line(code: str, months: list[kingtides.CalendarMonth], c: dict[str, Any]) -> dict[str, Any] | None:
    """What a state calendar's Next line needs (docs/DECISIONS.md 0055), or
    None for a calendar without one. The build writes no words for the line:
    it writes each stretch of the calendar's days (kingtides.stretches) as
    [first, last, its dates, the rest of the sentence], and the page's
    script picks the first stretch not yet over on the state's clock, and
    leads with "Next:" or "Under way:". So the dates are the tables' own, the
    page needs no rebuild to move on, and without the script there is no
    line."""
    if code not in kingtides.NEXT_LINE_STATES:
        return None
    words: dict[str, str] = c["nextLine"]
    rows: list[list[str]] = []
    for s in kingtides.stretches(months):
        if s.peak_first == s.peak_last:
            rest = words["peakOne"].format(date=ktformat.fmt_range_short(s.peak_first, s.peak_first, c))
        else:
            rest = words["peakRange"].format(range=ktformat.fmt_range_short(s.peak_first, s.peak_last, c))
        rows.append([s.first, s.last, ktformat.fmt_range(s.first, s.last, "en", c), rest])
    return {"next": words["next"], "during": words["during"], "stretches": rows}


def king_calendar_head(
    code: str, months: list[kingtides.CalendarMonth], today: dt.date, c: dict[str, Any]
) -> tuple[str, str]:
    """A state calendar page's title and description (docs/DECISIONS.md 0045).
    While a month's runs are in season (kingtides.calendar_now), both name
    that month's days, from its runs still ahead on `today` (search fix 4,
    0067): on Dec 17 Washington's Dec 8-16 runs are over, so "Dec 20-30".
    The title moves on to the next month's dates once the last run ends. It
    is the first of these that fits in TITLE_MAX characters: with the year,
    without it, without the places, the season's title. Oregon's leads with
    "Oregon coast king tides" (D4). Out of season, the season's title and
    description (0028).

    On the West Coast calendars the description names the state's next run
    and one place's highest tide in it (search fix 1 and its 11-19 tail,
    0067): "Washington's next king tides are Dec 20-30, 2026. Seattle's
    highest: Dec 26, 7:22 AM, 13.0 ft above MLLW. Times for 10 places, Puget
    Sound to Neah Bay." While one of the page's own stretches of king-tide
    days is under way on the state's clock (kingtides.stretch_now), it leads
    with "Washington king tides now:" and that stretch's days (D2). When the
    place has no run in the days named, and on Maine and Massachusetts, the
    0045 description, with "now" in the same way on the West Coast."""
    search = kingtides.CALENDAR_SEARCH[code]
    name = kingtides.CALENDAR_STATES[code][0]
    title_name = search.get("title_name", name)
    places: list[str] = search["places"]

    def named(n: int) -> str:
        return ", ".join(places[: n - 1]) + " and " + places[n - 1]

    month = kingtides.calendar_now(months, today)
    ahead = [u for u in month.runs if u.last >= today.isoformat()] if month is not None else []
    if not ahead:
        season = f"Predicted king tides {search['where']} by month, Nov 2026 to Feb 2027: {named(len(places))}"
        return (
            ktformat.first_fitting([f"{search['title']} | Tide Hours", search["title"]], TITLE_MAX),
            ktformat.first_fitting([f"{season}, with times and heights.", f"{season}."], DESCRIPTION_MAX),
        )
    first, last = min(u.first for u in ahead), max(u.last for u in ahead)
    peak_first, peak_last = min(u.peak.date for u in ahead), max(u.peak.date for u in ahead)
    dates = ktformat.fmt_range(first, last, "en", c)
    short = ktformat.fmt_range_short(first, last, c)
    title = ktformat.first_fitting(
        [
            f"{title_name} king tides {dates}: {search['tail']}",
            f"{title_name} king tides {short}: {search['tail']}",
            f"{title_name} king tides {dates}",
            search["title"],
        ],
        TITLE_MAX,
    )
    now = kingtides.stretch_now(months, today) if code in kingtides.NOW_DESCRIPTION_STATES else None
    shown = ahead
    if now is not None:
        first, last, peak_first, peak_last = now.first, now.last, now.peak_first, now.peak_last
        dates = ktformat.fmt_range(first, last, "en", c)
        shown = [u for m in months for u in m.runs if u.first <= now.last and u.last >= now.first]
    opening = f"{name} king tides now: {dates}" if now else f"{name}'s next king tides are {dates}"
    candidates: list[str] = []
    lead = next((u for u in shown if u.season.id == search.get("lead_station")), None)
    if lead is not None:
        p = lead.peak
        count = len({u.season.id for m in months for u in m.runs})
        candidates.append(
            f"{opening}. {search['lead_place']}'s highest: {ktformat.fmt_range_short(p.date, p.date, c)}, "
            f"{ktformat.fmt_time(p.time, 'en')}, {ktformat.fmt_feet(p.height, 'en', c)} above MLLW. "
            + search["lead_tail"].format(count=count)
        )
    peaks = ktformat.fmt_range_short(peak_first, peak_last, c)
    lead_0045 = f"{opening}, {'highest on' if peak_first == peak_last else 'highest'} {peaks}."
    candidates += [f"{lead_0045} Predicted times and heights for {named(n)}." for n in range(len(places), 1, -1)]
    candidates.append(f"{lead_0045} Predicted times and heights by month.")
    return title, ktformat.first_fitting(candidates, DESCRIPTION_MAX)


def king_hub_head(
    lang: str,
    c: dict[str, Any],
    up: list[kingtides.Upcoming],
    months: list[tuple[int, int]],
    span: KingSpan | None,
    today: str,
) -> tuple[str, str]:
    """The king-tide page's title and description: in season, the months of
    the runs coming up and their days (0015, 0025); out of season, the
    season's. In English the title is the first of the copy's titles that fits
    in TITLE_MAX characters, without " | Tide Hours" when it does not fit
    (0045), and the description gives each state's dates (king_hub_states,
    0067). `today` is the coast's date, ISO, as the template has it. The
    Spanish page is unchanged."""
    if not up or span is None:
        titles, description = [c["title"]], c["description"]
    else:
        names = ktformat.fmt_months(months, lang, c)
        tiers = [c["titleNext"], *c["titleNextShorter"]] if lang == "en" else [c["titleNext"]]
        titles = [ktformat.fill(t, months=names) for t in tiers]
        description = ktformat.fill(
            c["descriptionNext"], range=ktformat.fmt_range(span.first, span.last, lang, c), count=str(len(up))
        )
        if lang == "en":
            states = king_hub_states(c, up, dt.date.fromisoformat(today))
            description = ktformat.first_fitting([states, description], DESCRIPTION_MAX)
    if lang != "en":
        return f"{titles[0]} | Tide Hours", description
    return ktformat.first_fitting([f"{titles[0]} | Tide Hours", *titles], TITLE_MAX), description


def king_hub_states(c: dict[str, Any], up: list[kingtides.Upcoming], today: dt.date) -> str:
    """The English king-tide page's description, one date range per state
    (owner, 2026-11-22, D3; docs/DECISIONS.md 0067): "King tides now:
    Washington Dec 20-30, Oregon and California Dec 21-26, 2026. Day, time
    and height at 31 NOAA stations." While king tides are under way
    (king_under_way), "now" and only the states with runs under way, the same
    runs as the heading's "King tides now"; a state whose run has ended is
    left out, never named with "now" for next month's dates. Otherwise "Next
    king tides:" and each state's next run. States whose ranges are equal
    share one; the year is said once when every range is in the same year."""
    now = king_under_way(up, today)
    runs = now or up
    groups: list[tuple[list[str], KingSpan]] = []
    for code in ("WA", "OR", "CA"):
        k = king_span([u for u in runs if u.season.state == code])
        if k is None:
            continue
        name = kingtides.CALENDAR_STATES[code][0]
        same = next((g for g in groups if (g[1].first, g[1].last) == (k.first, k.last)), None)
        if same is not None:
            same[0].append(name)
        else:
            groups.append(([name], k))
    years = {d[:4] for _, k in groups for d in (k.first, k.last)}
    one_year = len(years) == 1

    def names(n: list[str]) -> str:
        return n[0] if len(n) == 1 else ", ".join(n[:-1]) + " and " + n[-1]

    ranges = ", ".join(
        f"{names(n)} "
        + (ktformat.fmt_range_short(k.first, k.last, c) if one_year else ktformat.fmt_range(k.first, k.last, "en", c))
        for n, k in groups
    )
    if one_year:
        ranges += f", {years.pop()}"
    return ktformat.fill(c["descriptionNow" if now else "descriptionSoon"], ranges=ranges, count=str(len(up)))


def king_calendar(season: kingtides.StationSeason | None, link: KingLink | None) -> tuple[str, str] | None:
    """The winter calendar page a station page links to, (path, state name):
    its own state's, for a king-tide station, or the nearby king-tide
    station's while that station's run is coming up."""
    state = season.state if season is not None else link.up.season.state if link is not None else None
    if state is None:
        return None
    return kingtides.calendar_path(state), kingtides.CALENDAR_STATES[state][0]


def derived_from(cat: Catalog, by_id: dict[str, Station]) -> dict[str, list[Derived]]:
    """Reference station id -> the built subordinate stations predicted from
    it, nearest first."""
    out: dict[str, list[Derived]] = defaultdict(list)
    for s in by_id.values():
        if s.reference_id is not None and s.reference_id in by_id:
            out[s.reference_id].append(Derived(s, cat.offsets(s.id), distance_km(by_id[s.reference_id], s)))
    for subs in out.values():
        subs.sort(key=lambda d: (d.km, d.station.id))
    return out


def region_king(region: Region, links: dict[str, KingLink], up: list[kingtides.Upcoming]) -> list[kingtides.Upcoming]:
    """The runs coming up that the region's station pages link to, in the
    king-tide page's order."""
    ids = {links[s.id].up.season.id for s in region.stations if s.id in links}
    return [u for u in up if u.season.id in ids]


def moved_regions(states: list[State]) -> dict[str, dict[str, list[Station]]]:
    """Old region path -> each new region path its stations went to, with
    those stations: MOVED_REGIONS, plus each region page whose stations are
    now filed under another state or region (DECISIONS 0018), from NOAA's own
    state and region for each station. An old region can split: NOAA's
    "Hawaiin Islands" is now Johnston Atoll and Midway Islands."""
    moves: dict[str, dict[str, list[Station]]] = defaultdict(lambda: defaultdict(list))
    for st in states:
        for r in st.regions:
            for s in r.stations:
                if s.noaa_region is None:
                    continue
                old = f"states/{(s.noaa_state or OTHER).lower()}/{slug(s.noaa_region)}/"
                if old != r.path:
                    moves[old][r.path].append(s)
    for old, new in MOVED_REGIONS.items():
        moves[old].setdefault(new, [])
    return {old: dict(sorted(news.items())) for old, news in sorted(moves.items())}


def moved_pages(template: Template, common: dict[str, Any], states: list[State]) -> list[Page]:
    """A noindex stub at each moved region page's old path, when this build
    has no page there. A region that moved whole sends visitors to its new
    page; one that split lists each new page and the stations it holds,
    instead of picking one of them."""
    regions = {r.path: (r, st) for st in states for r in st.regions}
    pages: list[Page] = []
    for old, news in moved_regions(states).items():
        built = [(regions[new][0], regions[new][1], stations) for new, stations in news.items() if new in regions]
        if old in regions or not built:
            continue
        if len(news) == 1:
            name = built[0][0].name
        else:
            first = next(s for ss in news.values() for s in ss)
            name = region_label(first.noaa_region or "", STATE_NAMES.get(first.noaa_state))
        ctx: dict[str, Any] = {"path": old, "noindex": True, "name": name, "destinations": built}
        if len(news) == 1:
            ctx["canonical_path"] = built[0][0].path
        pages.append(Page(old, template.render(**common, **ctx), False))
    return pages


def booklets_shown(
    cat: Catalog, stations: list[Station], cfg: Config, now: dt.datetime
) -> dict[str, tuple[booklets.Booklet, ...]]:
    """Station id -> the books its page links to in this build, in order:
    the listed books whose year is not over on the station's own date
    (docs/DECISIONS.md 0030). A station with none is left out. A listed
    station the catalog does not have stops the build."""
    listed = booklets.load(cfg.booklets_file)
    unknown = sorted(sid for sid in listed if cat.station(sid) is None)
    if unknown:
        raise ValueError(f"booklets: no station {', '.join(unknown)} in the catalog")
    out = {
        s.id: tuple(b for b in listed[s.id] if booklets.shown(b, local_today(s, now)))
        for s in stations
        if s.id in listed
    }
    return {sid: books for sid, books in out.items() if books}


def hub_book_blocks(
    states: list[State], booklet_of: dict[str, tuple[booklets.Booklet, ...]], cfg: Config
) -> dict[str, list[dict[str, Any]]]:
    """State or region page path -> its coast book sentences
    (docs/DECISIONS.md 0091): the coast books its listed stations show on
    their own pages in this build (`booklet_of`), in the page's order of
    stations. Pages with none are left out."""
    coast = booklets.coast_asins(booklets.load(cfg.booklets_file))
    order = region_order()
    out: dict[str, list[dict[str, Any]]] = {}
    for st in states:
        ids = [s.id for r in coast_order(st, order) for s in r.stations] + [s.id for s in st.unregioned]
        pages = [(st.path, ids)] + [(r.path, [s.id for s in r.stations]) for r in st.regions]
        for path, page_ids in pages:
            books = booklets.hub_books(page_ids, booklet_of, coast)
            if books:
                out[path] = booklets.hub_blocks(books)
    return out


def calendars_shown(
    cat: Catalog, stations: list[Station], cfg: Config, now: dt.datetime
) -> dict[str, calendars.Calendar]:
    """Station id -> the calendar its page links to in this build: a listed
    calendar whose year is not over on the station's own date
    (docs/DECISIONS.md 0035, as booklets_shown). A listed station the
    catalog does not have stops the build."""
    listed = calendars.load(cfg.calendars_file)
    unknown = sorted(sid for sid in listed if cat.station(sid) is None)
    if unknown:
        raise ValueError(f"calendars: no station {', '.join(unknown)} in the catalog")
    return {
        s.id: listed[s.id] for s in stations if s.id in listed and calendars.shown(listed[s.id], local_today(s, now))
    }


def custom_shown(
    stations: list[Station], cfg: Config, now: dt.datetime, calendar_of: dict[str, calendars.Calendar]
) -> dict[str, custom.Custom]:
    """Station id -> the made-to-order calendar its page links to in this
    build (docs/DECISIONS.md 0077): each station with harmonic constants of
    its own and no town calendar showing, while the made-to-order calendar's
    year is not over on the station's own date. Empty when the link is off."""
    made = custom.load(cfg.custom_calendar_file)
    if made is None:
        return {}
    return {
        s.id: made
        for s in stations
        if custom.shown(made, subordinate=s.is_subordinate, has_calendar=s.id in calendar_of, today=local_today(s, now))
    }


def posters_shown(cat: Catalog, stations: list[Station], cfg: Config, now: dt.datetime) -> dict[str, posters.Poster]:
    """Station id -> the poster its page links to in this build: a listed
    poster whose year is not over on the station's own date
    (docs/DECISIONS.md 0037, as calendars_shown). A listed station the
    catalog does not have stops the build, and so does a listing that is
    also in the calendar list."""
    listed = posters.load(cfg.posters_file)
    unknown = sorted(sid for sid in listed if cat.station(sid) is None)
    if unknown:
        raise ValueError(f"posters: no station {', '.join(unknown)} in the catalog")
    calendar_listings = {c.listing for c in calendars.load(cfg.calendars_file).values()}
    twice = sorted(p.listing for p in listed.values() if p.listing in calendar_listings)
    if twice:
        raise ValueError(f"posters: listing {', '.join(twice)} is in the calendar list too")
    return {s.id: listed[s.id] for s in stations if s.id in listed and posters.shown(listed[s.id], local_today(s, now))}


def rings_shown(cat: Catalog, stations: list[Station], cfg: Config, now: dt.datetime) -> dict[str, gifts.Gift]:
    """Station id -> the tide rings print its page links to in this build:
    a live tide rings entry of copy/gifts.json whose year is not over on
    the station's own date (docs/DECISIONS.md 0073, as posters_shown).
    gifts_shown refuses a station the catalog does not have."""
    listed = rings.load(cfg.gifts_file)
    return {s.id: r for s in stations if (r := rings.for_station(listed, s.id, local_today(s, now))) is not None}


def state_books_shown(cfg: Config, now: dt.datetime) -> dict[str, booklets.Booklet]:
    """State code -> the book the tide calendars page names under that
    state in this build: the listed books whose year is not over on the
    build's own date, UTC (docs/DECISIONS.md 0075)."""
    today = now.astimezone(dt.UTC).date()
    listed = booklets.load_states(cfg.state_books_file, cfg.booklets_file, tuple(STATE_NAMES))
    return {code: b for code, b in listed.items() if booklets.shown(b, today)}


def printables_page(
    page: Callable[..., None],
    calendar_of: dict[str, calendars.Calendar],
    poster_of: dict[str, posters.Poster],
    by_id: dict[str, Station],
    state_book_of: dict[str, booklets.Booklet] | None = None,
    made: custom.Custom | None = None,
) -> None:
    """The list of the calendars and posters this build's station pages
    link to, when there is one to list (docs/DECISIONS.md 0037), with a
    state's printed tide table under it (0075), and the made-to-order
    calendar's sentence (`made`, 0077) while a station page carries its own."""
    listing = printables.block(calendar_of, poster_of, by_id, state_book_of)
    if listing is not None:
        page(printables.PATH, "printables.html.jinja", listing=listing, custom_calendar=custom.page_block(made))


def gifts_shown(cat: Catalog, stations: list[Station], cfg: Config, now: dt.datetime) -> list[gifts.Gift]:
    """The entries of copy/gifts.json that show in this build: a year that
    is not over by the build's date (UTC), a day before its `until` (in
    gifts.UNTIL_ZONE) for an entry that has one, and for a town-bound entry, its
    station among the build's (docs/DECISIONS.md 0041). A station the
    catalog does not have stops the build, and so does a listing that is
    also in the calendar or poster list."""
    listed = gifts.load(cfg.gifts_file)
    named = {g.station for g in listed if g.station} | {sid for g in listed for _, sid in g.towns}
    unknown = sorted(sid for sid in named if cat.station(sid) is None)
    if unknown:
        raise ValueError(f"gifts: no station {', '.join(unknown)} in the catalog")
    elsewhere = {c.listing for c in calendars.load(cfg.calendars_file).values()}
    elsewhere |= {p.listing for p in posters.load(cfg.posters_file).values()}
    twice = sorted(g.ref for g in listed if g.ref in elsewhere)
    if twice:
        raise ValueError(f"gifts: listing {', '.join(twice)} is in the calendar or poster list too")
    built, today = now.astimezone(dt.UTC).date(), gifts.until_day(now)
    ids = {s.id for s in stations}
    return [g for g in listed if gifts.shown(g, built, today) and (g.station is None or g.station in ids)]


def gifts_listing(cat: Catalog, stations: list[Station], cfg: Config, now: dt.datetime) -> dict[str, Any] | None:
    """What the tide gifts page shows in this build, or None when it has
    nothing to list (docs/DECISIONS.md 0041)."""
    by_id = {s.id: s for s in stations}
    return gifts.block(
        calendars_shown(cat, stations, cfg, now),
        posters_shown(cat, stations, cfg, now),
        gifts_shown(cat, stations, cfg, now),
        by_id,
        printshop.block(cfg.print_shop_url),
    )


def gifts_page(page: Callable[..., None], listing: dict[str, Any] | None) -> None:
    """The tide gifts page, when the build has something to list
    (docs/DECISIONS.md 0041)."""
    if listing is not None:
        page(gifts.PATH, "gifts.html.jinja", gifts_page=listing)


def tide_clock_rows(table: tideclock.Table, states: list[State]) -> list[tideclock.StateRow]:
    """The tide clock page's line for each state with a measured station,
    by state name (docs/DECISIONS.md 0082)."""
    rows = []
    for st in states:
        ids = [s.id for r in st.regions for s in r.stations] + [s.id for s in st.unregioned]
        row = tideclock.state_row(table, st.code, st.name, st.path, ids)
        if row is not None:
            rows.append(row)
    return sorted(rows, key=lambda r: (r.code == OTHER, r.name))


def tide_clock_page(
    page: Callable[..., None],
    table: tideclock.Table | None,
    states: list[State],
    stations: list[Station],
    links: dict[str, Any] | None = None,
) -> None:
    """The tide clock page, when the switch is on (docs/DECISIONS.md 0082)."""
    if table is None:
        return
    page(
        tideclock.PATH,
        "tide_clock.html.jinja",
        clock_rows=tide_clock_rows(table, states),
        clock_year=table.year,
        clock_count=sum(1 for s in stations if s.id in table.by_id),
        verdicts=tideclock.VERDICTS,
        clock_links=links,
    )


def tide_clock_station(table: tideclock.Table | None, cat: Catalog, s: Station, first: dt.date) -> dict[str, Any]:
    """What a station page's tide clock section needs: the measurement it
    shows, the last tide before the page's first day for the clock face,
    and the year measured; all None with the switch off (0082)."""
    if table is None:
        return {"tide_clock": None, "clock_before": None, "clock_year": None}
    zone = ZoneInfo(s.tz)
    return {
        "tide_clock": tideclock.shown(table, s.id, s.reference_id),
        "clock_before": tideclock.before(cat.predictor(s.id), local_midnight(first, zone), zone),
        "clock_year": table.year,
    }


def year_page(
    cfg: Config, s: Station, books: tuple[booklets.Booklet, ...], calendar: calendars.Calendar | None
) -> int | None:
    """The year of the station's year page, or None for no page: with the
    switch on, an indexable station whose page links to a book or calendar
    for yearpage.YEAR (docs/DECISIONS.md 0087). The products leave the page
    when their year is over, and the year page with them."""
    if not cfg.year_pages or not indexable(s):
        return None
    years = {b.year for b in books} | ({calendar.year} if calendar else set())
    return yearpage.YEAR if yearpage.YEAR in years else None


def station_year_page(
    page: Callable[..., None],
    cat: Catalog,
    s: Station,
    place: str,
    st: State,
    region: Region | None,
    year: int | None,
    books: tuple[booklets.Booklet, ...],
    calendar_of: dict[str, calendars.Calendar],
    state_year_link: str | None = None,
) -> yearpage.Year | None:
    """A station's year page (docs/DECISIONS.md 0087), with its station
    page's book and calendar sentences, and its state's year page link
    (0090) when there is one; nothing when `year` is None. Returns the
    computed year."""
    if year is None:
        return None
    computed = yearpage.compute(s, cat.predictor(s.id), year)
    page(
        yearpage.path(s.id, year),
        "station_year.html.jinja",
        station=s,
        place=place,
        state=st,
        region=region,
        year=computed,
        year_title=yearpage.title(place, year),
        year_description=yearpage.description(place, computed),
        booklets=booklets.blocks(books),
        calendar=calendars.block(calendar_of.get(s.id)),
        state_year_link=state_year_link,
    )
    return computed


def state_years_due(
    cfg: Config, year_of: dict[str, int | None], region_of: dict[str, tuple[State, Region | None]]
) -> set[str]:
    """The state codes due a state year page in this build (0090): none
    unless both switches are on."""
    if not (cfg.year_pages and cfg.state_year_pages):
        return set()
    return stateyear.due(year_of, {sid: region_of[sid][0].code for sid in year_of})


def state_year_pages(
    page: Callable[..., None],
    states: list[State],
    order: dict[str, list[str]],
    towns: dict[str, stateyear.Town],
    due: set[str],
) -> None:
    """Each due state's year page (docs/DECISIONS.md 0090): its towns with
    a year page, in coast order."""
    for st in states:
        if st.code not in due:
            continue
        ordered = [s for r in coast_order(st, order) for s in r.stations] + st.unregioned
        rows = [towns[s.id] for s in ordered if s.id in towns]
        page(
            stateyear.path(st.code),
            "state_year.html.jinja",
            state=st,
            towns=rows,
            year_num=yearpage.YEAR,
            state_year_title=stateyear.title(st.name),
            state_year_description=stateyear.description(st.name, rows),
        )


def selected(cat: Catalog, cfg: Config) -> list[Station]:
    """The stations this build makes pages for."""
    return [s for s in cat.stations if cfg.states is None or (s.state or OTHER) in cfg.states]


def render_template(template: Any, args: dict[str, Any], ga4: bool) -> str:
    """A page's HTML. With GA4 on, a page that links to Etsy is rendered
    again with the shop_click handler (_ga4.html.jinja, docs/DECISIONS.md
    0057), so no other page changes."""
    html: str = template.render(**args)
    if ga4 and ETSY_LINK in html:
        html = template.render(**args, shop_click=True)
    return html


def render(cat: Catalog, cfg: Config, now: dt.datetime) -> list[Page]:
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    e = env()
    stations = selected(cat, cfg)
    if not stations:
        raise ValueError("no stations selected")
    states = group(stations)
    by_id = {s.id: s for s in stations}
    kt = king_tide_context(cat)
    kt_by_id = {s.id: s for s in kt["seasons"]}
    kt_today = kingtides.today_on_coast(now)
    kt_up = kingtides.coming_up(kt["seasons"], kt_today)
    kt_months = kingtides.months(kt_up, kt_today)
    kt_span, kt_states = king_spans(kt_up, kt_today)
    links = king_links(stations, kt["seasons"], kt_today, cat)
    booklet_of = booklets_shown(cat, stations, cfg, now)
    # State and region pages' coast books (0091), behind cfg.hub_books.
    hub_of = hub_book_blocks(states, booklet_of, cfg) if cfg.hub_books else {}
    calendar_of = calendars_shown(cat, stations, cfg, now)
    poster_of = posters_shown(cat, stations, cfg, now)
    printed = printables.kind(bool(calendar_of), bool(poster_of))
    state_book_of = state_books_shown(cfg, now)
    calendar_books = printed is not None and bool(
        printables.books(printables.states(calendar_of, poster_of, by_id), state_book_of)
    )
    shop = printshop.block(cfg.print_shop_url)
    gift_page = gifts_listing(cat, stations, cfg, now)
    rings_of = rings_shown(cat, stations, cfg, now)
    sister_links = sister.load()
    custom_of = custom_shown(stations, cfg, now, calendar_of)
    moon_page = moon.block(gifts_shown(cat, stations, cfg, now))
    gauges, flood_retrieved = flood.load(cfg.flood_file) if cfg.flood else ({}, "")
    flood_text = flood.copy() if cfg.flood else {}
    clock_table = tideclock.load(cfg.tide_clock_file) if cfg.tide_clock else None
    base = cfg.base_url if cfg.base_url.endswith("/") else cfg.base_url + "/"
    common: dict[str, Any] = {
        "ui": {lang: kt["copy"][lang]["chrome"] for lang in ("en", "es")},
        "base_url": base,
        "ga4_measurement_id": cfg.ga4_measurement_id,
        "ga4_denied_regions": GA4_DENIED_REGIONS,
        "app_store_url": cfg.app_store_url,
        "amazon_links": bool(cfg.amazon_tag),
        "print_shop": shop,
        "booklet_links": gifts.book_notice(
            booklets.notice(bool(booklet_of)),
            gifts.has_books(gift_page),
            printables.page_name(printed) if calendar_books else None,
            any(hub_of.values()),
        ),
        "shop_links": gifts.shop_notice(
            printed, shop, gifts.has_etsy(gift_page), moon_page["shop"] is not None, bool(rings_of), bool(custom_of)
        ),
        "printables": printables.link(printed),
        # The state king-tide calendars' Prints section (docs/DECISIONS.md 0051).
        "king_shop_pages": printshop.CALENDAR_PAGES,
        "king_shop_towns": printables.state_lines(calendar_of, poster_of, by_id),
        # The king-tide print sentences inside those Prints sections (0058).
        "king_prints": printshop.king_prints(shop, cat, kt["seasons"]),
        "king_feeds": kingfeeds.sentences(cfg.king_feeds, base),
        "gifts": gifts.link(gift_page),
        "moon_link": moon.link(),
        "tide_clock_link": tideclock.LINK if cfg.tide_clock else None,
        "clock_links_notice": clocklinks.notice(cfg.tide_clock and cfg.tide_clock_links),
        "retrieved": cat.retrieved,
        "built": now.astimezone(dt.UTC).date().isoformat(),
        "station_count": len(cat.stations),
        "date_modified": schema.DATE_MODIFIED,
        "live_water": flood.privacy(flood_text) if cfg.flood and cfg.live_water else None,
    }
    gear = affiliate.block(cfg.amazon_tag)
    region_of: dict[str, tuple[State, Region | None]] = {}
    for st in states:
        for r in st.regions:
            for s in r.stations:
                region_of[s.id] = (st, r)
        for s in st.unregioned:
            region_of[s.id] = (st, None)

    near = Nearby(stations)
    searched = place_names()
    pages: list[Page] = []

    def page(path: str, template: str, index: bool = True, **ctx: Any) -> None:
        # A page in the sitemap carries the sitemap's lastmod as its
        # dateModified; so does every station page, whose tides change each
        # day (docs/DECISIONS.md 0034). Other noindex pages carry none.
        ctx.setdefault("schema_nodes", [])
        dated = index or path.startswith("stations/")
        args = {**common, "path": path, "noindex": not index, "dated": dated, **ctx}
        html = render_template(e.get_template(template), args, bool(cfg.ga4_measurement_id))
        pages.append(Page(path, html, index))

    derived = derived_from(cat, by_id)

    king_common: dict[str, Any] = {
        "king_today": kt_today.isoformat(),
        "king_lead": kingtides.LEAD_DAYS,
        "king_up": kt_up,
        "king_months": kt_months,
        "king_span": kt_span,
        "king_states": kt_states,
        "kc": kt["copy"]["en"],
    }
    groups = coast_groups(states)
    page(
        "",
        "index.html.jinja",
        groups=groups,
        partial=cfg.states is not None,
        home_printables=printables.home(calendar_of),
        **king_common,
    )
    page(
        "about/",
        "about.html.jinja",
        fig_waves=aboutfigs.waves(cat),
        fig_day=aboutfigs.reading(cat),
        fig_moved=aboutfigs.moved(cat),
    )
    page("privacy/", "privacy.html.jinja")
    page("terms/", "terms.html.jinja")
    printables_page(page, calendar_of, poster_of, by_id, state_book_of, next(iter(custom_of.values()), None))
    gifts_page(page, gift_page)
    page(moon.PATH, "moon.html.jinja", moon_page=moon_page, schema_nodes=schema.moon_nodes(base, moon.PATH, moon_page))
    clock_links_on = cfg.tide_clock and cfg.tide_clock_links
    tide_clock_page(page, clock_table, states, stations, clocklinks.block(clock_links_on))
    for lang in ("en", "es"):
        page(
            "king-tides/" if lang == "en" else "es/king-tides/",
            "king_tides.html.jinja",
            lang=lang,
            c=kt["copy"][lang],
            east_calendars={
                code: pair[0] for code, pair in kingtides.CALENDAR_STATES.items() if not kingtides.on_hub(code)
            },
            affiliate=gear if lang == "en" else None,
            schema_nodes=schema.king_tide_nodes(
                base,
                "king-tides/" if lang == "en" else "es/king-tides/",
                kt["copy"][lang],
                kt["window_start"],
                kt["window_end"],
            ),
            **kt,
            **{k: v for k, v in king_common.items() if k != "kc"},
        )
    king_calendar_pages(page, kt, states, king_common, now)
    days_of = both_days(cat, stations, now)
    first_days = {sid: d[0] for sid, d in days_of.items()}
    order = region_order()
    more_heading = more_places_heading(cfg.more_places_file)
    day_entries = state_day_entries()
    town_entries = state_towns_entries()
    for st in states:
        in_order = coast_order(st, order)
        sd = state_day(st, day_entries, first_days)
        page(
            st.path,
            "state.html.jinja",
            state=st,
            state_day=sd,
            state_day_zone=state_day_zone(sd) if sd else None,
            state_description=state_description(st, sd),
            regions=in_order,
            coast=coast_neighbors(st, groups),
            akas=searched_names(st, searched),
            towns=state_towns(st, town_entries),
            king=kt_states.get(st.code),
            king_calendar=kingtides.calendar_path_for(st.code),
            hub_books=hub_of.get(st.path, []),
            hub_disclosure=booklets.DISCLOSURE,
            **king_common,
        )
        for r in st.regions:
            page(
                r.path,
                "region.html.jinja",
                index=region_indexable(r),
                state=st,
                region=r,
                siblings=sibling_regions(st, in_order),
                hub_date=hub_day(r, first_days),
                hub_zone=hub_zone(r),
                first_days=first_days,
                region_king=region_king(r, links, kt_up),
                hub_books=hub_of.get(r.path, []),
                hub_disclosure=booklets.DISCLOSURE,
                **king_common,
            )
    pages += moved_pages(e.get_template("moved.html.jinja"), common, states)
    year_of_station = {s.id: year_page(cfg, s, booklet_of.get(s.id, ()), calendar_of.get(s.id)) for s in stations}
    state_years = state_years_due(cfg, year_of_station, region_of)
    computed_years: dict[str, yearpage.Year | None] = {}
    for s in stations:
        days = days_of[s.id]
        today = days[0].date
        st, region = region_of[s.id]
        ref = cat.station(s.reference_id) if s.reference_id else None
        season = kt_by_id.get(s.id)
        # A twin's canonical is its reference station's page (DECISIONS 0033).
        twin: dict[str, Any] = {"canonical_path": f"stations/{s.twin_of}/"} if s.twin_of else {}
        close = neighbors(near, s)
        flood_levels, live = (
            flood.page_blocks(
                gauges.get(s.id),
                station_id=s.id,
                lat=s.lat,
                lon=s.lon,
                days=days,
                retrieved=flood_retrieved,
                text=flood_text,
                live=cfg.live_water,
            )
            if cfg.flood
            else (None, None)
        )
        year_of = year_of_station[s.id]
        computed_years[s.id] = station_year_page(
            page,
            cat,
            s,
            place_name(s, searched),
            st,
            region,
            year_of,
            booklet_of.get(s.id, ()),
            calendar_of,
            stateyear.path(st.code) if st.code in state_years else None,
        )
        page(
            f"stations/{s.id}/",
            "station.html.jinja",
            index=indexable(s),
            station=s,
            place=place_name(s, searched),
            state=st,
            region=region,
            days=days,
            reference=ref,
            reference_listed=ref is not None and ref.id in by_id,
            reference_km=distance_km(s, ref) if ref is not None else None,
            offsets=cat.offsets(s.id) if s.is_subordinate else None,
            nearby=close,
            nearby_miles=NEARBY_MILES,
            more=more_places(s, region, close) if more_heading else [],
            more_heading=more_heading.replace("{region}", region.name) if more_heading and region else "",
            derived=derived.get(s.id, []),
            tide_type=cat.tide_type(s.id),
            king_season=season,
            king_next=kingtides.next_run(season, today) if season else None,
            king_link=links.get(s.id),
            king_calendar=king_calendar(season, links.get(s.id)),
            kc=kt["copy"]["en"],
            booklets=booklets.blocks(booklet_of.get(s.id, ())),
            year_link=yearpage.path(s.id, year_of) if year_of is not None else None,
            year_of=year_of,
            schema_nodes=schema.station_nodes(
                s,
                state_code=st.code,
                state_name=st.name,
                base_url=base,
                path=f"stations/{s.id}/",
                first=days[0].date.isoformat(),
                last=days[1].date.isoformat(),
                built=common["built"],
            ),
            calendar=calendars.block(calendar_of.get(s.id)),
            custom_calendar=custom.block(custom_of.get(s.id)),
            poster=posters.block(poster_of.get(s.id)),
            rings=rings.block(rings_of.get(s.id)),
            sister=sister.block(sister_links, sister.for_station(sister_links, s)),
            flood=flood_levels,
            live=live,
            **tide_clock_station(clock_table, cat, s, days[0].date),
            **twin,
        )
    towns = {
        s.id: stateyear.Town(
            s,
            place_name(s, searched),
            reg.name if (reg := region_of[s.id][1]) else None,
            y,
            len(booklet_of.get(s.id, ())),
            s.id in calendar_of,
        )
        for s in stations
        if (y := computed_years[s.id]) is not None
    }
    state_year_pages(page, states, order, towns, state_years)
    return pages


def fingerprint(page: Page) -> str:
    return hashlib.sha256(page.html.encode("utf-8")).hexdigest()


_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def previous_lastmods(previous: Path | None, base: str, built: str) -> dict[str, tuple[str, str]]:
    """Page path ("" for home) -> (fingerprint, lastmod) from the live site's
    sitemap.xml and lastmod.json, saved into `previous` before the build
    (publish.yml). A page whose HTML is unchanged keeps the date it last
    changed instead of the build date (docs/DECISIONS.md 0028). Anything
    missing or unreadable gives {}: every page then gets the build date, as
    before, which is never earlier than the truth."""
    if previous is None:
        return {}
    try:
        mods = indexnow.parse_sitemap((previous / "sitemap.xml").read_text(encoding="utf-8"))
        pages = json.loads((previous / "lastmod.json").read_text(encoding="utf-8"))["pages"]
        out: dict[str, tuple[str, str]] = {}
        for path, entry in pages.items():
            mod = mods.get(base.rstrip("/") + path, "")
            if _ISO_DATE.fullmatch(mod) and mod <= built:
                out[path[1:]] = (str(entry["fingerprint"]), mod)
        return out
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def lastmod(p: Page, built: str, previous: dict[str, tuple[str, str]]) -> str:
    """The date a page last changed: the previous build's when its record
    says the HTML is unchanged, else the build date (docs/DECISIONS.md 0028).
    The sitemap's lastmod and the page's own dateModified (0034)."""
    have = previous.get(p.path)
    return have[1] if have and have[0] == fingerprint(p) else built


def dated_html(p: Page, built: str, previous: dict[str, tuple[str, str]]) -> str:
    """The page as written: schema.DATE_MODIFIED replaced by its lastmod. The
    fingerprint is the page's HTML before this, so a page that did not change
    keeps its fingerprint and its date (0034)."""
    return p.html.replace(schema.DATE_MODIFIED, lastmod(p, built, previous))


def sitemap(pages: list[Page], base: str, built: str, previous: dict[str, tuple[str, str]] | None = None) -> str:
    """Each indexable page with its lastmod: the date its HTML last changed
    when the previous build's record says it is unchanged, else the build
    date."""
    prev = previous or {}
    rows = [
        f"<url><loc>{escape(base + p.path)}</loc><lastmod>{lastmod(p, built, prev)}</lastmod></url>"
        for p in pages
        if p.path != "404" and p.index
    ]
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(rows) + "\n</urlset>\n"
    )


def write(cat: Catalog, cfg: Config, now: dt.datetime, out: Path, previous: Path | None = None) -> int:
    """Builds into `out` (replaced). Returns the number of HTML pages."""
    pages = render(cat, cfg, now)
    e = env()
    base = cfg.base_url if cfg.base_url.endswith("/") else cfg.base_url + "/"
    built = now.astimezone(dt.UTC).date().isoformat()
    prev = previous_lastmods(previous, base, built)
    stations = selected(cat, cfg)
    printed = printables.kind(
        bool(calendars_shown(cat, stations, cfg, now)), bool(posters_shown(cat, stations, cfg, now))
    )
    gift_page = gifts_listing(cat, stations, cfg, now)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for p in pages:
        target = out / p.path / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(dated_html(p, built, prev), encoding="utf-8")
    copy = json.loads((Path(__file__).parent / "copy" / "king_tides.json").read_text(encoding="utf-8"))
    common = {
        "ui": {lang: copy[lang]["chrome"] for lang in ("en", "es")},
        "base_url": base,
        "ga4_measurement_id": cfg.ga4_measurement_id,
        "ga4_denied_regions": GA4_DENIED_REGIONS,
        "app_store_url": cfg.app_store_url,
        "amazon_links": bool(cfg.amazon_tag),
        "print_shop": printshop.block(cfg.print_shop_url),
        "printables": printables.link(printed),
        "gifts": gifts.link(gift_page),
        "moon_link": moon.link(),
        "tide_clock_link": tideclock.LINK if cfg.tide_clock else None,
        "clock_links_notice": clocklinks.notice(cfg.tide_clock and cfg.tide_clock_links),
        "retrieved": cat.retrieved,
        "built": built,
        "station_count": len(cat.stations),
    }
    (out / "404.html").write_text(e.get_template("404.html.jinja").render(**common, path="404"), encoding="utf-8")
    (out / "sitemap.xml").write_text(sitemap(pages, base, built, prev), encoding="utf-8")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {base}sitemap.xml\n", encoding="utf-8")
    # /llms.txt (llms.py); deploy.sh uploads non-HTML files with the type the
    # extension gives, text/plain for .txt, as it does for robots.txt.
    llms_txt = llms.render(
        cat,
        base,
        app_store_url=cfg.app_store_url,
        printables_page=printed is not None,
        gifts_page=gift_page is not None,
        moon_page=True,
    )
    (out / "llms.txt").write_text(llms_txt, encoding="utf-8")
    shutil.copyfile(Path(__file__).parent / "templates" / "style.css", out / "style.css")
    shutil.copyfile(Path(__file__).parent / "templates" / "favicon.svg", out / "favicon.svg")
    # The share image, favicon.ico, the home-screen icons and their manifest
    # (0042), served from the root as they are committed.
    for f in STATIC_FILES:
        shutil.copyfile(STATIC_DIR / f, out / f)
    (out / "lastmod.json").write_text(page_manifest(pages), encoding="utf-8")
    if cfg.king_feeds:
        kingfeeds.write(out, cat, king_tide_context(cat), base)
    # The home page's find list (0040), fetched only when someone uses the box.
    (out / "places.json").write_text(places_json(stations, place_names()), encoding="utf-8")
    # The IndexNow ownership file (indexnow.py), served from the domain's
    # root. Public by design. Only a build for tidehours.com carries it,
    # because the key proves ownership of that one host; find_key reads the
    # templates directory, which holds exactly one such file.
    if urlsplit(base).hostname == urlsplit(DEFAULT_BASE_URL).hostname:
        indexnow.copy_key_file(Path(__file__).parent / "templates", out)
    return len(pages) + 1


def page_manifest(pages: list[Page]) -> str:
    """Each sitemap page's path and a SHA-256 of its HTML (schema 1, as read
    by indexnow.py's "manifest" kind). A rebuild of the same day is
    byte-identical, so the next build compares its manifest with the live one
    and announces only the pages whose HTML changed (docs/DECISIONS.md 0011),
    and keeps an unchanged page's sitemap lastmod (0028). Noindex pages are
    left out, as they are from the sitemap (0013, 0022, 0033)."""
    entries = {"/" + p.path: {"fingerprint": fingerprint(p)} for p in pages if p.path != "404" and p.index}
    return json.dumps({"schema": 1, "pages": entries}, sort_keys=True, separators=(",", ":")) + "\n"
