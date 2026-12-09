"""A station page's link to that town's printable tide rings art print in
the Tide Hours shop on Etsy (docs/DECISIONS.md 0073, built as 0037 builds
the poster links).

The tide rings prints are entries of `copy/gifts.json` (kind "rings", 0041),
each with its town's station, and they stay on the tide gifts page too.
There is no second list: this module reads that one, with the checks
gifts.load makes (a listing id, a year, a title "YEAR Tide Rings: Place",
a station id and the date the listing was marked live).

A station's own page carries one sentence with one plain link,
`https://www.etsy.com/listing/ID` and nothing after it, with the same
attributes as the calendar's and poster's links and no click event. It
comes after the poster sentence, or the calendar sentence when the station
has no poster. The link shows under a gift's rules, read on the station's
own date: while that date is in the print's year or earlier and before its
`until`, if it has one, and only on a page the build has. Should one
station have two tide rings prints showing, the page links to the one of
the earlier year, then the one listed first.
"""

from __future__ import annotations

import datetime as dt
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from . import gifts
from .calendars import REL

KIND = "rings"
COPY = Path(__file__).parent / "copy" / "rings_link.json"


def load(path: Path | None = None) -> dict[str, tuple[gifts.Gift, ...]]:
    """Station id -> its tide rings prints, in list order, from the committed
    gift list (or `path`, for tests)."""
    out: dict[str, list[gifts.Gift]] = {}
    for g in gifts.load(path):
        if g.kind == KIND and g.station is not None:
            out.setdefault(g.station, []).append(g)
    return {sid: tuple(found) for sid, found in out.items()}


def shown(ring: gifts.Gift, today: dt.date) -> bool:
    """Whether the link shows on a page whose first day is `today` (the
    station's own date): a gift's rules (gifts.shown), read on that date."""
    return gifts.shown(ring, today, today)


def for_station(listed: Mapping[str, tuple[gifts.Gift, ...]], station_id: str, today: dt.date) -> gifts.Gift | None:
    """The tide rings print a station's page links to on `today`, or None."""
    showing = [r for r in listed.get(station_id, ()) if shown(r, today)]
    return min(showing, key=lambda r: r.year or 0) if showing else None


def block(ring: gifts.Gift | None) -> dict[str, Any] | None:
    """What the station template needs for the sentence, or None for a page
    with no tide rings print to show."""
    if ring is None:
        return None
    text: dict[str, str] = json.loads(COPY.read_text(encoding="utf-8"))
    return {
        "listing": ring.ref,
        "url": ring.url,
        "rel": REL,
        "title": ring.title,
        "before": text["before"].replace("{year}", str(ring.year)),
        "after": text["after"],
    }
