"""One sentence on the English king-tide page naming its places that have a
printable calendar or poster (docs/DECISIONS.md 0052).

The sentence links each place to its own tide page on this site, where the
calendar or poster is listed (0035, 0037). It never links to a shop, and it
names a place only while that place's station page shows a calendar or a
poster in this build, so it leaves with them. Only the hub carries it,
naming the places of every state; the state calendars name their towns in
their Prints section instead (0051). The order of the places is
the owner's (copy/king_printables.json); a place not in that order comes
after the ones that are, in the king-tide list's order.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .calendars import Calendar
from .kingtides import StationSeason
from .posters import Poster

COPY = Path(__file__).parent / "copy" / "king_printables.json"


def town(title: str) -> str:
    """The place a calendar's or poster's title names: what follows the
    colon in "2027 Tide Calendar: Half Moon Bay"."""
    return title.split(": ", 1)[1]


def sentence(
    seasons: list[StationSeason],
    calendar_of: Mapping[str, Calendar],
    poster_of: Mapping[str, Poster],
) -> dict[str, Any] | None:
    """What the template needs: the places as (name, station page path,
    what follows the name) and the rest of the sentence. None when no
    king-tide place on the page has a calendar or poster in this build, or
    when they are not all of one year."""
    copy: dict[str, Any] = json.loads(COPY.read_text(encoding="utf-8"))
    ids = [k.id for k in seasons]
    have = [sid for sid in ids if sid in calendar_of or sid in poster_of]
    order: list[str] = copy["order"]
    have.sort(key=lambda sid: (order.index(sid) if sid in order else len(order), ids.index(sid)))
    years = {calendar_of[sid].year for sid in have if sid in calendar_of}
    years |= {poster_of[sid].year for sid in have if sid in poster_of}
    if not have or len(years) != 1:
        return None
    calendars = any(sid in calendar_of for sid in have)
    posters = any(sid in poster_of for sid in have)
    kind = copy["kinds"]["both" if calendars and posters else "calendars" if calendars else "posters"]
    text: str = copy["one" if len(have) == 1 else "many"]
    tail = text.split("{towns}", 1)[1].replace("{year}", str(years.pop())).replace("{kind}", kind)
    towns = []
    for i, sid in enumerate(have):
        name = town((calendar_of[sid] if sid in calendar_of else poster_of[sid]).title)
        after = "" if i == len(have) - 1 else " and " if i == len(have) - 2 else ", "
        towns.append((name, f"stations/{sid}/", after))
    return {"towns": towns, "tail": tail}


def text_of(block: dict[str, Any]) -> str:
    """The sentence as a reader sees it."""
    tail: str = block["tail"]
    return "".join(name + after for name, _, after in block["towns"]) + tail
