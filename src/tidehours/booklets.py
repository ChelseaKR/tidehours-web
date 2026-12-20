"""A station page's link to that station's printed tide-table booklet on
Amazon (docs/DECISIONS.md 0030).

The books are Tide Hours' own, published through Amazon KDP: a booklet
for one station, or a hardcover for several. `copy/booklets.json` lists the
ones that are on sale: a station id, and its book (or a list of its books),
each with its ASIN, its year, and its title as printed on the cover. A book
for several stations is listed under each of them, with the same ASIN, year
and title. An empty list leaves no trace in the build. An entry is added by
a pull request when a book goes live; there is no repository variable.

A listed station's own page carries one sentence per book, each with one
link, a station's own booklet before a book that covers several stations,
then Amazon's disclosure once. Each link is
`https://www.amazon.com/dp/ASIN?tag=tidehours-20` and nothing else: the
book's own page with Tide Hours' Associates tag (docs/DECISIONS.md 0076,
reversing 0030's untagged link), whether or not the affiliate switch (0016)
is on, rel="sponsored nofollow noopener", no other query parameter and no
click event. A link shows while
the page's first day is in its book's year or earlier, so a 2027 book
leaves the page on January 1, 2028 without anyone editing a file.

The tide calendars page (docs/DECISIONS.md 0075) names one book under
each state that has one: `copy/state_books.json` maps a state code to a
book, checked as above, and `load_states` refuses a book whose ASIN the
station list gives another year or title. The sentence and its link are
the station pages' in shape, with "this coast" for "this station".

State and region pages (docs/DECISIONS.md 0091, behind the hub-books
switch) name the coast books of the stations they list: a book listed under
two or more stations (`coast_asins`), shown on one of the listed stations'
own pages in this build, in the order the page lists the stations. The
sentence is the tide calendars page's, and Amazon's disclosure follows the
last one, once. A town's own booklet is left to its station page.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import affiliate

LIST = Path(__file__).parent / "copy" / "booklets.json"
STATE_LIST = Path(__file__).parent / "copy" / "state_books.json"
COPY = Path(__file__).parent / "copy" / "booklet_link.json"
# A paperback's ASIN: "B0" and eight capitals or digits, or the book's
# ISBN-10 (checked with its check digit). fullmatch, so a lowercase letter,
# a space, a newline or a whole address is refused.
ASIN_PATTERN = re.compile(r"B0[A-Z0-9]{8}|[0-9]{9}[0-9X]")
URL_PREFIX = "https://www.amazon.com/dp/"
# Tide Hours' Amazon Associates tracking ID, on every book link
# (docs/DECISIONS.md 0076). Committed, like the ASINs, so a change to it is
# reviewed like code; it does not follow the affiliate switch (0016).
ASSOCIATE_TAG = "tidehours-20"
REL = affiliate.REL
DISCLOSURE = affiliate.DISCLOSURE
# The pages that may name Amazon in words, without a link, while a booklet
# link shows somewhere in the build.
MENTION_PAGES = ("privacy/", "terms/")
STATION_ID = re.compile(r"[0-9A-Z]{7}")
STATE_CODE = re.compile(r"[A-Z]{2}")
# The title on the cover, which every booklet shares: the year, "Tide
# Tables:", and the place. Nothing else fits, so the link text cannot carry
# a price or a claim.
TITLE_PATTERN = re.compile(r"(20[0-9]{2}) Tide Tables: [A-Z][A-Za-z.', -]{0,38}[A-Za-z.]")
CLAIMS = re.compile(r"\b(best|top|only|first|cheap|deals?|rated|official)\b", re.I)
KEYS = {"asin", "year", "title"}


def valid_asin(asin: str) -> bool:
    if ASIN_PATTERN.fullmatch(asin) is None:
        return False
    if asin.startswith("B0"):
        return True
    digits = [10 if c == "X" else int(c) for c in asin]
    return sum((10 - i) * d for i, d in enumerate(digits)) % 11 == 0


@dataclass(frozen=True)
class Booklet:
    asin: str
    year: int
    title: str

    @property
    def url(self) -> str:
        """The booklet's own page on Amazon, with the Associates tag."""
        return book_url(self.asin)


def book_url(asin: str) -> str:
    """A book's own page on Amazon with Tide Hours' Associates tag and
    nothing else (docs/DECISIONS.md 0076)."""
    if not valid_asin(asin):
        raise ValueError(f"not an ASIN: {asin!r}")
    return f"{URL_PREFIX}{asin}?tag={ASSOCIATE_TAG}"


def _booklet(station_id: str, entry: Any) -> Booklet:
    if STATION_ID.fullmatch(station_id) is None:
        raise ValueError(f"{station_id!r} is not a station id")
    return _entry(f"station {station_id}", entry)


def _entry(where: str, entry: Any) -> Booklet:
    if not isinstance(entry, dict) or set(entry) != KEYS:
        raise ValueError(f"{where}: an entry has exactly asin, year and title")
    asin, year, title = entry["asin"], entry["year"], entry["title"]
    if not isinstance(asin, str) or not valid_asin(asin):
        raise ValueError(f"{where}: {asin!r} is not an ASIN")
    if type(year) is not int or not 2000 <= year <= 2099:
        raise ValueError(f"{where}: {year!r} is not a year")
    named = TITLE_PATTERN.fullmatch(title) if isinstance(title, str) else None
    if named is None or named.group(1) != str(year) or CLAIMS.search(title):
        raise ValueError(f"{where}: {title!r} is not a title like '{year} Tide Tables: Place'")
    return Booklet(asin, year, title)


def _books(station_id: str, value: Any) -> list[Booklet]:
    """A station's entry: one book, or a non-empty list of books."""
    entries = value if isinstance(value, list) else [value]
    if not entries:
        raise ValueError(f"station {station_id}: an empty list of books")
    return [_booklet(station_id, entry) for entry in entries]


def load(path: Path | None = None) -> dict[str, tuple[Booklet, ...]]:
    """Station id -> its books, from the committed list (or `path`, for
    tests), each station's own booklet first: the books are in order of how
    many stations each covers, then as listed. Anything that is not exactly
    a station id with books of an ASIN, a year and a title is refused, and
    so is one ASIN listed twice for a station, or with two years or titles."""
    source = path or LIST
    raw = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or set(raw) != {"booklets"} or not isinstance(raw["booklets"], dict):
        raise ValueError(f'{source.name}: expected {{"booklets": {{...}}}}')
    listed = {station_id: _books(station_id, value) for station_id, value in raw["booklets"].items()}
    book_of: dict[str, Booklet] = {}
    covers: dict[str, int] = {}
    for station_id, books in listed.items():
        if len({b.asin for b in books}) != len(books):
            raise ValueError(f"{source.name}: station {station_id} lists one ASIN twice")
        for b in books:
            if book_of.setdefault(b.asin, b) != b:
                raise ValueError(f"{source.name}: ASIN {b.asin} is listed with two years or titles")
            covers[b.asin] = covers.get(b.asin, 0) + 1
    return {station_id: tuple(sorted(books, key=lambda b: covers[b.asin])) for station_id, books in listed.items()}


def load_states(
    path: Path | None = None, station_list: Path | None = None, states: Sequence[str] = ()
) -> dict[str, Booklet]:
    """State code -> the book the tide calendars page names under that
    state (docs/DECISIONS.md 0075), from the committed list (or `path`, for
    tests). Refused: anything but {"books": {CODE: entry}}, a code that is
    not two capitals or, when `states` is given, not one of them, a bad
    entry (as `load`), one ASIN with two years or titles, here or against
    the station list (`station_list`, the committed one by default)."""
    source = path or STATE_LIST
    raw = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or set(raw) != {"books"} or not isinstance(raw["books"], dict):
        raise ValueError(f'{source.name}: expected {{"books": {{...}}}}')
    out: dict[str, Booklet] = {}
    for code, entry in raw["books"].items():
        if STATE_CODE.fullmatch(code) is None or (states and code not in states):
            raise ValueError(f"{source.name}: {code!r} is not a state code")
        out[code] = _entry(f"state {code}", entry)
    book_of = {b.asin: b for books in load(station_list).values() for b in books}
    for b in out.values():
        if book_of.setdefault(b.asin, b) != b:
            raise ValueError(f"{source.name}: ASIN {b.asin} is listed with two years or titles")
    return out


def state_block(booklet: Booklet) -> dict[str, Any]:
    """What the tide calendars page needs for one state's book sentence."""
    text: dict[str, str] = json.loads(COPY.read_text(encoding="utf-8"))
    return {
        "asin": booklet.asin,
        "url": booklet.url,
        "rel": REL,
        "title": booklet.title,
        "before": text["stateBefore"].replace("{year}", str(booklet.year)),
        "after": text["after"],
    }


def coast_asins(listed: Mapping[str, Sequence[Booklet]]) -> frozenset[str]:
    """The ASINs of the books listed under two or more stations: the coast
    books, which a state or region page may name (docs/DECISIONS.md 0091)."""
    covers: dict[str, int] = {}
    for books in listed.values():
        for b in books:
            covers[b.asin] = covers.get(b.asin, 0) + 1
    return frozenset(asin for asin, n in covers.items() if n >= 2)


def hub_books(
    station_ids: Iterable[str], shown_of: Mapping[str, Sequence[Booklet]], coast: frozenset[str]
) -> tuple[Booklet, ...]:
    """The coast books a state or region page names (docs/DECISIONS.md
    0091): each coast book that one of the page's stations, in the page's
    order, shows on its own page in this build (`shown_of`, station id ->
    its shown books), once, in the order first met."""
    out: dict[str, Booklet] = {}
    for sid in station_ids:
        for b in shown_of.get(sid, ()):
            if b.asin in coast:
                out.setdefault(b.asin, b)
    return tuple(out.values())


def hub_blocks(books: Sequence[Booklet]) -> list[dict[str, Any]]:
    """What a state or region page needs for each coast book's sentence:
    the tide calendars page's sentence (`state_block`), in order; none for
    a page with no book (docs/DECISIONS.md 0091)."""
    return [state_block(b) for b in books]


def shown(booklet: Booklet, today: dt.date) -> bool:
    """Whether the link shows on a page whose first day is `today` (the
    station's own date): until the booklet's year is over."""
    return booklet.year >= today.year


def blocks(books: Sequence[Booklet]) -> list[dict[str, Any]]:
    """What the station template needs for each book's sentence, in order;
    none for a page with no book to show."""
    if not books:
        return []
    text: dict[str, str] = json.loads(COPY.read_text(encoding="utf-8"))
    return [
        {
            "asin": booklet.asin,
            "url": booklet.url,
            "rel": REL,
            "title": booklet.title,
            "before": text["before"].replace("{year}", str(booklet.year)),
            "after": text["after"],
            "disclosure": DISCLOSURE,
        }
        for booklet in books
    ]


def notice(any_shown: bool) -> dict[str, str] | None:
    """The privacy page's words about the links, or None when no page in the
    build shows one."""
    if not any_shown:
        return None
    text: dict[str, str] = json.loads(COPY.read_text(encoding="utf-8"))
    return {"heading": text["privacyHeading"], "body": text["privacy"]}
