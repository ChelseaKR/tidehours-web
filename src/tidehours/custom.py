"""A station page's link to the made-to-order tide calendar in the Tide
Hours shop on Etsy (docs/DECISIONS.md 0077, built as 0035 builds the town
calendar links).

The shop sells one calendar that is made for any U.S. coast town a buyer
names. `copy/custom_calendar.json` names that one listing: its Etsy listing
id, the calendar's year, the link text, and the sentence around the link.
An empty listing id turns the link off, and then no page changes.

The sentence shows on the page of a station that has harmonic constants of
its own (not a subordinate station, whose tides are estimated from another
station's) and no town calendar of its own showing (0035), while the page's
first day is in the calendar's year or earlier. It sits where the town
calendar's sentence would: after the booklet sentences, before the poster
and tide rings sentences. One sentence, one plain link,
`https://www.etsy.com/listing/ID` and nothing after it: no slug, no query
string, no price, no claim, no image and no click event of its own.

The tide calendars page (0037), which lists the town calendars, carries a
sentence of its own with the same link, after its two opening paragraphs,
while any station page of the build carries the station sentence.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .booklets import CLAIMS
from .calendars import REL, URL_PREFIX, valid_listing

LIST = Path(__file__).parent / "copy" / "custom_calendar.json"
KEYS = {"listing", "year", "title", "before", "after", "pageBefore", "pageAfter"}
# The link text: "Custom Tide Calendar" and the year. Nothing else fits, so
# it cannot carry a price or a claim.
TITLE_PATTERN = re.compile(r"Custom Tide Calendar (20[0-9]{2})")


@dataclass(frozen=True)
class Custom:
    listing: str
    year: int
    title: str
    before: str
    after: str
    page_before: str
    page_after: str

    @property
    def url(self) -> str:
        """The listing's own page on Etsy, with nothing after the id."""
        return URL_PREFIX + self.listing


def load(path: Path | None = None) -> Custom | None:
    """The made-to-order calendar, from the committed file (or `path`, for
    tests), or None when its listing id is empty (the link is off).
    Anything that is not exactly a listing id, a year, a title and the two
    halves of the sentence is refused."""
    source = path or LIST
    raw = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or set(raw) != KEYS:
        raise ValueError(
            f"{source.name}: expected exactly listing, year, title, before, after, pageBefore and pageAfter"
        )
    listing, year, title, before, after = (raw[k] for k in ("listing", "year", "title", "before", "after"))
    if listing == "":
        return None
    if not isinstance(listing, str) or not valid_listing(listing):
        raise ValueError(f"{source.name}: {listing!r} is not an Etsy listing id")
    if type(year) is not int or not 2000 <= year <= 2099:
        raise ValueError(f"{source.name}: {year!r} is not a year")
    named = TITLE_PATTERN.fullmatch(title) if isinstance(title, str) else None
    if named is None or named.group(1) != str(year):
        raise ValueError(f"{source.name}: {title!r} is not the title 'Custom Tide Calendar {year}'")
    page_before, page_after = raw["pageBefore"], raw["pageAfter"]
    for words in (before, after, page_before, page_after):
        if not isinstance(words, str) or "http" in words or "<" in words or CLAIMS.search(words):
            raise ValueError(f"{source.name}: {words!r} is not plain words without a claim")
    if not before.strip() or not page_before.strip():
        raise ValueError(f"{source.name}: a sentence has no words before the link")
    return Custom(listing, year, title, before, after, page_before, page_after)


def shown(custom: Custom | None, *, subordinate: bool, has_calendar: bool, today: dt.date) -> bool:
    """Whether the sentence shows on a station's page whose first day is
    `today` (the station's own date)."""
    return custom is not None and not subordinate and not has_calendar and custom.year >= today.year


def block(custom: Custom | None) -> dict[str, Any] | None:
    """What the station template needs for the sentence, or None for a page
    without it."""
    if custom is None:
        return None
    return {
        "listing": custom.listing,
        "url": custom.url,
        "rel": REL,
        "title": custom.title,
        "before": custom.before.replace("{year}", str(custom.year)),
        "after": custom.after,
    }


def page_block(custom: Custom | None) -> dict[str, Any] | None:
    """What the tide calendars page's template needs for its sentence, or
    None for a page without it. The page carries it while a station page of
    the build does (site.printables_page)."""
    if custom is None:
        return None
    return {
        "listing": custom.listing,
        "url": custom.url,
        "rel": REL,
        "title": custom.title,
        "before": custom.page_before.replace("{year}", str(custom.year)),
        "after": custom.page_after,
    }
