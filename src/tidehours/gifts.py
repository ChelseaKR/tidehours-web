"""The tide gifts page (docs/DECISIONS.md 0041), at `tide-gifts/`: every Tide
Hours product this build links to, by kind and, within a kind, by town.

Two kinds come from the lists the station pages already use: the printable
calendars (`copy/calendars.json`, 0035) and posters (`copy/posters.json`,
0037), exactly as the station pages of this build show them. The rest come
from `copy/gifts.json`: made-to-order custom prints (no town, no year),
the winter solstice print, year-of-daylight prints and sunrise and sunset
calendars (no town), tide rings art prints, tide blanket patterns and
cross-stitch patterns (one town each), year-of-tides poster sets of three
towns (no town of their own), moon phase calendars, night sky
prints and river year prints (no town; a river print, of a water year
already over, has no year), the prints of a record already made, which
have no town and no year either (the northern lights print, sea level
prints, sea temperature prints, land prints and Above and Below prints,
of the land and the lake floor or seafloor, and the land and data prints
of 0059: River in Profile, Water Line, Typical Year of Snow and Ice Edge
by Year, and the Temperature Stripes prints of 0070), the printed posters
and wall calendar of 0062 and 0070 (printed for each order and shipped,
no town; a dated one carries `until`), the made-to-order
typical year print (no town, no year) and printed tide tables on Amazon
(one or more towns). Every entry there carries `live`, the date its
listing was marked live; an entry without one stops the build, so a draft
cannot be linked. Every kind but the tide rings, the blanket patterns, the
moon phase calendars, the solstice print and the books also carries
`about`, the listing's own approved words for it, shown after its link.
The one-day custom tide chart print is the print shop's own
(0029): its sentence shows only when the shop address is set, and links to
the shop.

Every link to Etsy is plain, as on the station pages: exactly
`https://www.etsy.com/listing/ID`, `rel="noopener"`, no slug, query string,
tag or click event. A link to a book is the station pages' too: exactly
`https://www.amazon.com/dp/ASIN?tag=tidehours-20`, rel="sponsored nofollow
noopener", no click event, with Amazon's disclosure in the book section's
sentence, before the links (docs/DECISIONS.md 0076). No price,
image, rating or claim, and no JSON-LD: nothing on this site is marked up
as a product or an offer (0034). An entry leaves the page when its year is
over by the build's date (UTC), as the calendars leave theirs, or on its
`until` day; a made-to-order print has no year; a town-bound
entry shows only when its station has a page in the build. A build in which
no entry of copy/gifts.json shows has no page and no footer link: the
calendars, posters and custom print are listed elsewhere already.

The land and data prints' sections (FAMILIES) sit together, and a line
under the page's second paragraph links to each of them on the page (0059).

The privacy page's words about the Etsy and Amazon links are composed here
when the page links to them (`shop_notice`, `book_notice`).
"""

from __future__ import annotations

import datetime as dt
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, cast
from zoneinfo import ZoneInfo

from . import booklets, printables
from .booklets import CLAIMS, STATION_ID, valid_asin
from .booklets import TITLE_PATTERN as BOOK_TITLE
from .calendars import REL, Calendar, valid_listing
from .calendars import URL_PREFIX as ETSY_PREFIX
from .catalog import STATE_NAMES, Station
from .posters import Poster

PATH = "tide-gifts/"
LIST = Path(__file__).parent / "copy" / "gifts.json"
COPY = Path(__file__).parent / "copy" / "gifts_page.json"
# The order of the sections on the page.
ORDER = (
    "custom", "printed", "daylight", "sun", "sunrise", "rings", "posters", "sets", "calendars", "blanket", "stitch", "book", "moon",
    "sky", "aurora", "river", "sealevel", "seatemp", "land", "depth", "riverprofile", "waterline", "snow", "ice",
    "stripes", "normals",
)  # fmt: skip
# The land and data prints (0059): the sections the line under the page's
# second paragraph links to, in ORDER. Each one's copy carries `family`, the
# set's own name, as that line shows it.
FAMILIES = ("land", "depth", "riverprofile", "waterline", "snow", "ice", "stripes")
# The zone an entry's `until` date is read in: the shop's own.
UNTIL_ZONE = ZoneInfo("America/Los_Angeles")
# The kinds copy/gifts.json may list, with the keys an entry has and the
# shape of its title. A title cannot carry a price or a claim.
_PLACE = r"[A-Z][A-Za-z.' -]{0,38}[A-Za-z.]"
TITLES = {
    "rings": re.compile(rf"(20[0-9]{{2}}) Tide Rings: {_PLACE}"),
    "blanket": re.compile(rf"(20[0-9]{{2}}) Tide Blanket Pattern: {_PLACE}"),
    "moon": re.compile(r"(20[0-9]{2}) Moon Phase (?:Poster|Calendar): [A-Z][A-Za-z ]{0,38}[a-z]"),
    "book": BOOK_TITLE,
    "daylight": re.compile(r"(20[0-9]{2}) Winter Solstice Print: The Light Returns"),
    "stitch": re.compile(rf"(20[0-9]{{2}}) Tide Rings Cross Stitch Pattern: {_PLACE}"),
    # A year of daylight: one city, or "Any City" for the made-to-order one.
    "sun": re.compile(rf"(20[0-9]{{2}}) Year of Daylight Print: {_PLACE}"),
    "sunrise": re.compile(rf"(20[0-9]{{2}}) Sunrise and Sunset Calendar: {_PLACE}"),
    # A night sky print is of one city; a Sky Almanac (2026-11-29) is of one
    # US time zone, computed for a city in it.
    "sky": re.compile(rf"(20[0-9]{{2}}) (?:Night Sky Print|Sky Almanac): {_PLACE}"),
    # Three towns' year-of-tides posters sold together (2026-11-28): the
    # set's own name, not a town, so it has no station page to link.
    "sets": re.compile(rf"(20[0-9]{{2}}) Year of Tides Poster Set: {_PLACE}"),
    # A river's water year (October to September), which ends before the
    # print is sold: its year is in the title only, and no year ends it.
    "river": re.compile(rf"Water Year (20[0-9]{{2}}) Print: {_PLACE}"),
    # A made-to-order print has no year: its title is the listing's own name
    # for it, in title case.
    "custom": re.compile(r"[A-Z][A-Za-z' ]{2,48}[a-z]"),
    # Prints of a record already made, which no year ends, as a river print:
    # twelve months of geomagnetic storm days, a tide station's whole record
    # of monthly mean sea level, a year of water temperature at one station
    # (its year is in the title only), the land around one place, and the
    # land with the floor of its lake or bay ("Above and Below").
    "aurora": re.compile(
        r"Northern Lights Print: Geomagnetic Storm Days [A-Z][a-z]{2} 20[0-9]{2} to [A-Z][a-z]{2} 20[0-9]{2}"
    ),
    "sealevel": re.compile(rf"Sea Level Print: {_PLACE}"),
    "seatemp": re.compile(rf"(20[0-9]{{2}}) Sea Temperature Print: {_PLACE}"),
    "land": re.compile(rf"In Profile Print: {_PLACE}"),
    "depth": re.compile(rf"Above and Below Print: {_PLACE}"),
    # The land and data prints of 2026-11-21 (0059), each of a record
    # already made: a river's height along its main stem, a lake's surface
    # month by month, a site's median snow by day over 1991 to 2020, and a
    # glacier's mapped edge in the years printed on it.
    "riverprofile": re.compile(rf"River in Profile Print: {_PLACE}"),
    "waterline": re.compile(rf"Water Line Print: {_PLACE}"),
    "snow": re.compile(rf"Typical Year of Snow Print: {_PLACE}"),
    "ice": re.compile(rf"Ice Edge by Year Print: {_PLACE}"),
    # One town's temperature stripes (2026-11-29): a stripe for each year of
    # a NOAA station's record, already over, so no year.
    "stripes": re.compile(rf"Temperature Stripes Print: {_PLACE}"),
    # A made-to-order year of climate normals: no year, and its title is the
    # listing's own name for it, as a custom print's.
    "normals": re.compile(r"[A-Z][A-Za-z' ]{2,48}[a-z]"),
    # The printed posters (0062): printed for each order and shipped, not
    # downloads. A dated one leaves the page on its `until` day, not by a
    # year of its own, so the title's year is not read. A moon calendar may
    # be a framed poster, a canvas, a throw blanket or a jigsaw puzzle (0074).
    "printed": re.compile(
        rf"(?:Tide Poster 20[0-9]{{2}}|Moon Phase Calendar 20[0-9]{{2}} (?:Framed Poster|Poster|Canvas|Blanket|Puzzle)|Moon Phase Wall Calendar 20[0-9]{{2}}|"
        rf"Above and Below Poster|"
        rf"In Profile Poster): {_PLACE}"
    ),
}
KEYS = {
    "rings": {"kind", "listing", "year", "title", "station", "live"},
    "blanket": {"kind", "listing", "year", "title", "station", "live"},
    "moon": {"kind", "listing", "year", "title", "live"},
    "book": {"kind", "asin", "year", "title", "format", "towns", "live"},
    "daylight": {"kind", "listing", "year", "title", "live", "until"},
    "stitch": {"kind", "listing", "year", "title", "station", "about", "live"},
    "sun": {"kind", "listing", "year", "title", "about", "live"},
    "sunrise": {"kind", "listing", "year", "title", "about", "live"},
    "sky": {"kind", "listing", "year", "title", "about", "live"},
    "sets": {"kind", "listing", "year", "title", "about", "live"},
    "river": {"kind", "listing", "title", "about", "live"},
    "custom": {"kind", "listing", "title", "about", "live"},
    "aurora": {"kind", "listing", "title", "about", "live"},
    "sealevel": {"kind", "listing", "title", "about", "live"},
    "seatemp": {"kind", "listing", "title", "about", "live"},
    "land": {"kind", "listing", "title", "about", "live"},
    "depth": {"kind", "listing", "title", "about", "live"},
    "riverprofile": {"kind", "listing", "title", "about", "live"},
    "waterline": {"kind", "listing", "title", "about", "live"},
    "snow": {"kind", "listing", "title", "about", "live"},
    "ice": {"kind", "listing", "title", "about", "live"},
    "stripes": {"kind", "listing", "title", "about", "live"},
    "normals": {"kind", "listing", "title", "about", "live"},
    "printed": {"kind", "listing", "title", "about", "live"},
}
# The kinds bound to one town's station, and the kinds whose line carries
# `about`: one or two sentences of the listing's own approved description.
TOWN_KINDS = ("rings", "blanket", "stitch")
# The kinds with no town, one line each, in list order.
NO_TOWN = (
    "moon", "daylight", "sun", "sunrise", "sky", "sets", "river", "custom", "aurora", "sealevel", "seatemp", "land", "depth",
    "riverprofile", "waterline", "snow", "ice", "stripes", "normals", "printed",
)  # fmt: skip
ABOUT = re.compile(r"[A-Z][^<>{}$%\u2605]{19,398}[.]")
# Phrases in a listing's own words that hold a claim word but name a thing,
# not a claim: "first home" is the home, not the print, and "the first
# peaks of the Olympic Mountains" (Puget Sound, 0059) are the land, and
# "first quarter" (the printed moon calendar, 0062) is a phase of the moon,
# and "at the top" (the printed moon wall calendar, 0070) is where it is bound.
# Only these are taken out before `about` is checked for a claim.
NOT_CLAIMS = re.compile(
    r"\bfirst home\b|\bthe first peaks of the Olympic Mountains\b|\bfirst quarter\b|\bwire-bound at the top\b"
)
# Every kind may carry `until`: the first day, in UNTIL_ZONE, on which the
# entry no longer shows. A made-to-order seasonal print must carry one.
OPTIONAL = {"until"}
FORMATS = ("hardcover", "paperback")
TOWN_NAME = re.compile(_PLACE)
# The kinds that are art prints: with one on the page, its title says so.
ART = (
    "custom",
    "daylight",
    "sun",
    "rings",
    "posters",
    "sets",
    "sky",
    "river",
    "aurora",
    "sealevel",
    "seatemp",
    "land",
    "depth",
    "riverprofile",
    "waterline",
    "snow",
    "ice",
    "stripes",
    "normals",
    "printed",
)
LIVE = re.compile(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}")
COUNTS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")


@dataclass(frozen=True)
class Gift:
    """One entry of copy/gifts.json."""

    kind: str
    ref: str  # the Etsy listing id, or the book's ASIN
    year: int | None  # None for a made-to-order print or a print of a record already made, which no year ends
    title: str
    live: dt.date  # the day its listing was marked live
    station: str | None = None  # rings and blanket: the town's station
    towns: tuple[tuple[str, str], ...] = ()  # book: (name, station id), in the book's order
    format: str | None = None  # book: hardcover or paperback
    until: dt.date | None = None  # the first day (UNTIL_ZONE) it no longer shows
    about: str = ""  # every kind with `about` in KEYS: the listing's own words for it

    @property
    def url(self) -> str:
        """The listing's own page, with nothing after the id, or the book's
        own page with the Associates tag (docs/DECISIONS.md 0076)."""
        return booklets.book_url(self.ref) if self.kind == "book" else ETSY_PREFIX + self.ref

    @property
    def store(self) -> str:
        return "Amazon" if self.kind == "book" else "Etsy"


def _gift(n: int, entry: Any) -> Gift:
    where = f"entry {n + 1}"
    if not isinstance(entry, dict) or entry.get("kind") not in KEYS:
        raise ValueError(f"{where}: kind is one of {', '.join(sorted(KEYS))}")
    kind = entry["kind"]
    if not KEYS[kind] <= set(entry) <= KEYS[kind] | OPTIONAL:
        raise ValueError(f"{where}: a {kind} entry has exactly {', '.join(sorted(KEYS[kind]))}")
    live_on = _date(where, "live", entry["live"])
    until = _date(where, "until", entry["until"]) if "until" in entry else None
    if until is not None and until <= live_on:
        raise ValueError(f"{where}: until {until} is not after live {live_on}")
    year, title = entry.get("year"), entry["title"]
    if "year" in KEYS[kind] and (type(year) is not int or not 2000 <= year <= 2099):
        raise ValueError(f"{where}: {year!r} is not a year")
    named = TITLES[kind].fullmatch(title) if isinstance(title, str) else None
    dated = named is not None and (year is None or named.group(1) == str(year))
    if named is None or not dated or CLAIMS.search(title):
        raise ValueError(f"{where}: {title!r} is not a {kind} title for {year}")
    about = entry.get("about", "")
    if "about" in KEYS[kind] and (
        not isinstance(about, str) or ABOUT.fullmatch(about) is None or CLAIMS.search(NOT_CLAIMS.sub("", about))
    ):
        raise ValueError(f"{where}: about is one or two plain sentences, with no price or claim, not {about!r}")
    if kind == "book":
        return _book(where, entry, cast(int, year), title, live_on, until)
    listing = entry["listing"]
    if not isinstance(listing, str) or not valid_listing(listing):
        raise ValueError(f"{where}: {listing!r} is not an Etsy listing id")
    station = entry.get("station")
    if kind in TOWN_KINDS and (not isinstance(station, str) or STATION_ID.fullmatch(station) is None):
        raise ValueError(f"{where}: {station!r} is not a station id")
    return Gift(kind, listing, year, title, live_on, station, until=until, about=about)


def _date(where: str, key: str, value: Any) -> dt.date:
    """`live`, the date the listing was marked live, or `until`: a date
    written YYYY-MM-DD and nothing else."""
    if not isinstance(value, str) or LIVE.fullmatch(value) is None:
        raise ValueError(f"{where}: {key} is a date like 2026-11-14, not {value!r}")
    try:
        return dt.date.fromisoformat(value)
    except ValueError as err:
        raise ValueError(f"{where}: {key} is not a date: {value!r}") from err


def _book(where: str, entry: dict[str, Any], year: int, title: str, live: dt.date, until: dt.date | None) -> Gift:
    asin, fmt, towns = entry["asin"], entry["format"], entry["towns"]
    if not isinstance(asin, str) or not valid_asin(asin):
        raise ValueError(f"{where}: {asin!r} is not an ASIN")
    if fmt not in FORMATS:
        raise ValueError(f"{where}: format is {' or '.join(FORMATS)}, not {fmt!r}")
    ok = isinstance(towns, list) and 1 <= len(towns) <= len(COUNTS)
    pairs: list[tuple[str, str]] = []
    for town in towns if ok else []:
        if not (isinstance(town, list) and len(town) == 2 and all(isinstance(x, str) for x in town)):
            ok = False
            break
        name, station = town
        if TOWN_NAME.fullmatch(name) is None or STATION_ID.fullmatch(station) is None:
            ok = False
            break
        pairs.append((name, station))
    if not ok or len({s for _, s in pairs}) != len(pairs):
        raise ValueError(f"{where}: towns is a list of one to twelve [name, station id] pairs, each station once")
    return Gift("book", asin, year, title, live, None, tuple(pairs), fmt, until)


def load(path: Path | None = None) -> list[Gift]:
    """The entries of the committed list (or `path`, for tests). An entry
    that is not exactly one of the kinds above, with its listing id or
    ASIN, year, title and the date it was marked live, is refused, and so
    is one listing or ASIN listed twice."""
    source = path or LIST
    raw = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or set(raw) != {"gifts"} or not isinstance(raw["gifts"], list):
        raise ValueError(f'{source.name}: expected {{"gifts": [...]}}')
    out = [_gift(n, entry) for n, entry in enumerate(raw["gifts"])]
    refs = [g.ref for g in out]
    if len(refs) != len(set(refs)):
        raise ValueError(f"{source.name}: one listing is listed twice")
    if sum(g.kind == "daylight" for g in out) > 1:
        raise ValueError(f"{source.name}: at most one solstice print, whose dates the section names")
    return out


def until_day(now: dt.datetime) -> dt.date:
    """The day an entry's `until` is compared with: the build's date in
    UNTIL_ZONE."""
    return now.astimezone(UNTIL_ZONE).date()


def shown(gift: Gift, built: dt.date, today: dt.date | None = None) -> bool:
    """Whether the entry shows in a build of `built` (UTC): until its year
    is over, and, for an entry with `until`, while `today` (the build's
    date in UNTIL_ZONE; `built` when not given) is before it. A
    made-to-order print has no year, so only `until` ends it."""
    if gift.year is not None and gift.year < built.year:
        return False
    return gift.until is None or (today or built) < gift.until


@dataclass(frozen=True)
class Entry:
    """One line of a section: an optional town (its name, its station
    page and its state), the link to the gift, and, for a book, the towns
    it covers."""

    key: str  # data-gift: the listing id or ASIN
    title: str
    url: str
    town: str | None = None
    town_path: str | None = None
    state: str | None = None
    tail: str = ""
    towns: tuple[tuple[str, str | None, str], ...] = ()  # (name, station page or None, text after it)
    about: str = ""  # after the link: the listing's own words for it
    rel: str = ""  # the link's rel when not the page's (a book's, 0076)


@dataclass(frozen=True)
class Section:
    key: str
    heading: str
    text: str
    entries: tuple[Entry, ...] = ()
    link: dict[str, str] | None = None  # the custom print's shop link


def line_text(entry: Entry) -> str:
    """An entry's line as plain text, as the page shows it."""
    town = f"{entry.town}{', ' + entry.state if entry.state else ''}: " if entry.town else ""
    towns = "".join(name + after for name, _, after in entry.towns)
    about = f". {entry.about}" if entry.about else ""
    return f"{town}{entry.title}{entry.tail}{towns}{about}"


def links_of(entry: Entry) -> list[tuple[str, str]]:
    """Every link of an entry's line, in order, as (address, text)."""
    out = [(f"/{entry.town_path}", entry.town)] if entry.town and entry.town_path else []
    out.append((entry.url, entry.title))
    out += [(f"/{path}", name) for name, path, _ in entry.towns if path]
    return out


def _copy() -> dict[str, Any]:
    text: dict[str, Any] = json.loads(COPY.read_text(encoding="utf-8"))
    return text


def _one_year(years: set[int], text: str) -> str:
    """The copy with its year, or no year when the entries are of more than
    one year."""
    return text.replace("{year} ", f"{years.pop()} " if len(years) == 1 else "")


def _join(parts: list[str]) -> str:
    if len(parts) <= 2:
        return " and ".join(parts)
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def _town_entry(key: str, title: str, url: str, station: Station) -> Entry:
    return Entry(
        key,
        title,
        url,
        printables.place(title),
        f"stations/{station.id}/",
        STATE_NAMES.get(station.state) if station.state else None,
    )


def _by_town(entries: list[Entry]) -> tuple[Entry, ...]:
    return tuple(sorted(entries, key=lambda e: ((e.town or "").lower(), e.key)))


def _book_entry(gift: Gift, stations: Mapping[str, Station], copy: dict[str, str]) -> Entry:
    item = copy["item" if len(gift.towns) > 1 else "itemOne"]
    names = [name for name, _ in gift.towns]
    towns: list[tuple[str, str | None, str]] = []
    for n, (name, station) in enumerate(gift.towns):
        after = "." if n == len(names) - 1 else " and " if n == len(names) - 2 else ", "
        towns.append((name, f"stations/{station}/" if station in stations else None, after))
    tail = (
        item.replace("{format}", gift.format or "")
        .replace("{year}", str(gift.year))
        .replace("{count}", COUNTS[len(names) - 1])
    )
    return Entry(gift.ref, gift.title, gift.url, tail=tail, towns=tuple(towns), rel=booklets.REL)


def _daylight_years(text: str, years: set[int]) -> str:
    """The solstice print's sentence with its solstice's year and the next
    (load refuses a second solstice print, so there is one year)."""
    year = min(years)
    return text.replace("{year}", str(year)).replace("{next}", str(year + 1))


def _section_text(key: str, text: str, years: set[int]) -> str:
    """A section's sentence: the solstice print's with its years, and the
    books' with Amazon's disclosure after it, before the tagged links
    (docs/DECISIONS.md 0076)."""
    if key == "daylight":
        return _daylight_years(text, years)
    if key == "book":
        return f"{text} {booklets.DISCLOSURE}"
    return text


def sections(
    calendar_of: Mapping[str, Calendar],
    poster_of: Mapping[str, Poster],
    listed: list[Gift],
    stations: Mapping[str, Station],
    print_shop: dict[str, Any] | None,
) -> list[Section]:
    """The page's sections, in ORDER, each with at least one entry.
    `calendar_of` and `poster_of` are the links this build's station pages
    show (station id -> calendar or poster); `listed` is the entries of
    copy/gifts.json that show in this build (`shown`, and a town-bound one
    only with its station in `stations`, the build's stations by id)."""
    text = _copy()["sections"]
    found: dict[str, tuple[set[int], list[Entry]]] = {}

    def add(kind: str, year: int | None, entry: Entry) -> None:
        years, entries = found.setdefault(kind, (set(), []))
        if year is not None:
            years.add(year)
        entries.append(entry)

    for sid, c in calendar_of.items():
        add("calendars", c.year, _town_entry(c.listing, c.title, c.url, stations[sid]))
    for sid, p in poster_of.items():
        add("posters", p.year, _town_entry(p.listing, p.title, p.url, stations[sid]))
    for g in listed:
        if g.kind == "book":
            add("book", g.year, _book_entry(g, stations, text["book"]))
        elif g.kind in NO_TOWN:
            add(g.kind, g.year, Entry(g.ref, g.title, g.url, about=g.about))
        elif g.station is not None and g.station in stations:
            entry = _town_entry(g.ref, g.title, g.url, stations[g.station])
            add(g.kind, g.year, replace(entry, about=g.about))
    out: list[Section] = []
    for key in ORDER:
        copy = text[key]
        if key == "custom":
            custom = _custom_section(copy, print_shop, found.get(key, (set(), []))[1])
            out += [custom] if custom else []
        elif key in found:
            years, entries = found[key]
            ordered = tuple(entries) if key in NO_TOWN or key == "book" else _by_town(entries)
            text_ = _section_text(key, copy["text"], years)
            out.append(Section(key, _one_year(set(years), copy["heading"]), _one_year(set(years), text_), ordered))
    return out


def _custom_section(copy: dict[str, str], print_shop: dict[str, Any] | None, entries: list[Entry]) -> Section | None:
    """The custom prints: the print shop's own made-to-order print, with its
    sentence and the shop link, when that link is on (0029), then the
    made-to-order prints of copy/gifts.json, in list order. None when there
    is neither."""
    link = None
    if print_shop is not None:
        link = {"url": print_shop["url"], "rel": print_shop["rel"], "text": copy["link"], "after": copy["after"]}
    if link is None and not entries:
        return None
    return Section("custom", copy["heading"], copy["text"] if link else "", tuple(entries), link)


def stores(secs: list[Section]) -> list[str]:
    """The stores the page links to: Etsy, Amazon, or both."""
    keys = {s.key for s in secs}
    return [name for name, has in (("Etsy", bool(keys - {"book"})), ("Amazon", "book" in keys)) if has]


def block(
    calendar_of: Mapping[str, Calendar],
    poster_of: Mapping[str, Poster],
    listed: list[Gift],
    stations: Mapping[str, Station],
    print_shop: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """What the page's template needs, or None when no entry of
    copy/gifts.json shows in this build. The calendars, posters and custom
    print alone do not make a page: tide-calendars/ (0037) and the print
    shop's own link (0029) already list them."""
    secs = sections(calendar_of, poster_of, listed, stations, print_shop)
    if not any(s.key in {g.kind for g in listed} for s in secs):
        return None
    text = _copy()
    years: set[int] = {c.year for c in calendar_of.values()}
    kinds = [_one_year(set(years), text["sections"][s.key]["short"]) for s in secs]
    art = any(s.key in ART for s in secs)
    heading = text["titleArt" if art else "title"]
    # With the custom print on the page, the title a search shows leads
    # with it; the heading stays (docs/DECISIONS.md 0053).
    custom = any(s.key == "custom" for s in secs)
    return {
        "rel": REL,
        "sections": secs,
        "title": text["searchTitleCustom"] if custom else heading,
        "heading": heading,
        "description": text["description"].replace("{kinds}", _join(kinds)),
        "intro": text["intro"],
        "how": text["how"].replace("{stores}", " or ".join(stores(secs))),
        "families": families(secs),
    }


@dataclass(frozen=True)
class Families:
    """The line under the page's second paragraph that names the land and
    data prints (0059): its words before the names, and each name with the
    section it links to and the words after it."""

    text: str
    names: tuple[tuple[str, str, str], ...]  # (the set's name, its section's id, text after it)


def families(secs: list[Section]) -> Families | None:
    """The land and data prints this page lists, in ORDER, each linked to
    its own section; None when it lists none."""
    copy = _copy()
    keys = [s.key for s in secs if s.key in FAMILIES]
    if not keys:
        return None
    names = []
    for n, key in enumerate(keys):
        after = "." if n == len(keys) - 1 else " and " if n == len(keys) - 2 else ", "
        names.append((copy["sections"][key]["family"], f"g-{key}", after))
    return Families(copy["families"], tuple(names))


def families_text(line: Families) -> str:
    """The families line as plain text, as the page shows it."""
    return f"{line.text} " + "".join(name + after for name, _, after in line.names)


def link(listing: dict[str, Any] | None) -> dict[str, str] | None:
    """The footer's link to the page, or None when the build has no page."""
    if listing is None:
        return None
    return {"path": PATH, "label": _copy()["footer"]}


def has_etsy(listing: dict[str, Any] | None) -> bool:
    return listing is not None and "Etsy" in stores(listing["sections"])


def has_books(listing: dict[str, Any] | None) -> bool:
    return listing is not None and "Amazon" in stores(listing["sections"])


def shop_notice(
    which: str | None,
    print_shop: dict[str, Any] | None,
    gift_etsy: bool,
    moon_etsy: bool = False,
    rings_etsy: bool = False,
    custom_etsy: bool = False,
) -> dict[str, str] | None:
    """The privacy page's words about the links to Etsy. Without an Etsy
    link on this page or a tide rings link on a station page,
    printables.notice's, unchanged (0029, 0035, 0037); with one, a sentence
    that names this page, while it links to Etsy, among the pages that link
    to Etsy, the moon calendar page while it links to a moon poster or
    calendar (0069), and the station pages of towns with a printable
    calendar, poster or tide rings art print, by what they link to (0073).
    `which` is printables.kind's value; `rings_etsy` is whether a station
    page of this build links to a tide rings print. With `custom_etsy`, a
    station page of this build links to the made-to-order calendar (0077):
    far more station pages than the towns with a product of their own link
    to Etsy then, so the sentence names "many station pages" in place of
    those towns' pages."""
    if not gift_etsy and not rings_etsy and not custom_etsy:
        return printables.notice(which, print_shop)
    text = _copy()
    plural = ""
    nouns: list[str] = []
    if which is not None:
        plural = json.loads(printables.COPY.read_text(encoding="utf-8"))["kinds"][which]["plural"]
        nouns = {"both": ["calendar", "poster"], "calendars": ["calendar"], "posters": ["poster"]}[which]
    if rings_etsy:
        nouns.append("tide rings art print")
    one = nouns[0] if len(nouns) == 1 else ", ".join(nouns[:-1]) + " or " + nouns[-1] if nouns else ""
    places = [
        *(["the home, About and king tides pages"] if print_shop else []),
        *([f"the tide {plural} page"] if which else []),
        *(["the tide gifts page"] if gift_etsy else []),
        *(["the moon calendar page"] if moon_etsy else []),
        *(
            ["many station pages"]
            if custom_etsy
            else [f"the station pages of towns with a printable {one}"]
            if one
            else []
        ),
    ]
    joined = places[0] if len(places) == 1 else _join(places) if len(places) == 2 else ", ".join(places[:-1])
    if len(places) > 2:
        joined += ", and " + places[-1] + ","
    body = (
        text["privacyShop"]
        .replace("{places}", joined[0].upper() + joined[1:])
        # One page links to; the station pages, like two or more places, link to.
        .replace("{verb}", "links to" if len(places) == 1 and " pages" not in places[0] else "link to")
        .replace("{target}", "the Tide Hours shop on Etsy" if print_shop else "listings in the Tide Hours shop on Etsy")
    )
    heading = json.loads(printables.COPY.read_text(encoding="utf-8"))["privacyHeading"]
    return {"heading": heading, "body": body}


def book_notice(
    booklet_links: dict[str, str] | None,
    gift_books: bool,
    calendar_page: str | None = None,
    hub_pages: bool = False,
) -> dict[str, str] | None:
    """The privacy page's words about the links to Amazon books: the
    booklet sentence (0030) unchanged when only station pages link to one;
    otherwise one that names this page. `calendar_page` names the tide
    calendars page while it links to a book (docs/DECISIONS.md 0075); with
    it, one sentence names every kind of page that links to a book, and
    without it, the words are as before. `hub_pages` adds the state and
    region pages while one names a coast book (docs/DECISIONS.md 0091),
    in the same sentence."""
    text = _copy()
    if calendar_page is not None or hub_pages:
        places = [
            *(["some station pages"] if booklet_links else []),
            *(["some state and region pages"] if hub_pages else []),
            *([calendar_page] if calendar_page is not None else []),
            *(["the tide gifts page"] if gift_books else []),
        ]
        joined = places[0] if len(places) == 1 else ", ".join(places[:-1]) + ", and " + places[-1] + ","
        frame = json.loads((Path(__file__).parent / "copy" / "booklet_link.json").read_text(encoding="utf-8"))
        body = (
            frame["privacyPages"]
            .replace("{places}", joined[0].upper() + joined[1:])
            .replace("{verb}", "links to" if len(places) == 1 else "link to")
        )
        return {"heading": text["privacyBooksHeading"], "body": body}
    if not gift_books:
        return booklet_links
    body = text["privacyBooksAndBooklets" if booklet_links else "privacyBooks"]
    return {"heading": text["privacyBooksHeading"], "body": body}
