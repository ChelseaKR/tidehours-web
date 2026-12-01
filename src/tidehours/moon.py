"""The moon calendar page, moon-calendar/ (docs/DECISIONS.md 0069): one
year's full moons by name, its moon phases by month and its eclipses, by
date in the six US time zones from Eastern to Hawaii, and a labeled section
that links to the Tide Hours moon posters and calendars of copy/gifts.json.

The phases are computed with sky.py's moon (0019), the method the station
pages use, at build time and with no request. The dates are checked against
the U.S. Naval Observatory's 2027 moon phases (tests/test_moon.py), which
are a test oracle only. Only dates are shown: the engine's phase instants
are within 2 minutes of USNO's, so a time to the minute could differ from
USNO's by one, while every date agrees.

The eclipses are not computed: they are NASA's (Fred Espenak's eclipse
tables, instants of greatest eclipse), committed in copy/moon_page.json.
`eclipse_problems` checks them against this module's own moon: each one at
a new moon (the sun) or a full moon (the moon) within an hour, close
enough to a node of the moon's orbit for its kind, an annular one with the
moon's disk smaller than the sun's and a total one larger, and no other
full or new moon of the year close enough to a node to be one.

The year is fixed (`YEAR`), as the king-tide season is (0006): a new year
is an edit to the constant and the copy, never the clock.
"""

from __future__ import annotations

import datetime as dt
import json
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np

from . import sky
from .calendars import REL
from .gifts import Gift

YEAR = 2027
PATH = "moon-calendar/"
COPY = Path(__file__).parent / "copy" / "moon_page.json"
# The six US time zones, Eastern first: every date on the page is Eastern
# Time's, and a cell names any other zone whose date differs.
ZONES = (
    ("Eastern", "America/New_York"),
    ("Central", "America/Chicago"),
    ("Mountain", "America/Denver"),
    ("Pacific", "America/Los_Angeles"),
    ("Alaska", "America/Anchorage"),
    ("Hawaii", "Pacific/Honolulu"),
)
NEW, FIRST, FULL, LAST = range(4)
MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)  # fmt: skip
# The sun's semidiameter and horizontal parallax, degrees, at 1 au.
SUN_SEMI_AU = 0.26667
SUN_PARALLAX = 0.00244
# Eclipse limits are compared with this much slack, in degrees, for the
# error of sky.py's shortened lunar series; a full or new moon nearer the
# limit than that would be too close to call, and fails the check.
SLACK = 0.05
ECLIPSE_HOURS = 1.0
# The printed posters of copy/gifts.json that are moon posters (0062).
PRINTED_MOON = "Moon Phase "


@dataclass(frozen=True)
class Phase:
    kind: int  # NEW, FIRST, FULL or LAST
    at: float  # POSIX seconds

    def date_in(self, tz: str) -> dt.date:
        return dt.datetime.fromtimestamp(self.at, ZoneInfo(tz)).date()

    @property
    def dates(self) -> tuple[dt.date, ...]:
        """The local date in each of ZONES."""
        return tuple(self.date_in(tz) for _, tz in ZONES)


@lru_cache(maxsize=4)
def phases(year: int = YEAR) -> tuple[Phase, ...]:
    """Every primary phase whose date falls in `year` in any of ZONES, in
    time order. sky.py finds at most one in a day."""
    start = dt.datetime(year - 1, 12, 30, tzinfo=dt.UTC).timestamp()
    out: list[Phase] = []
    for n in range(370):
        a = start + n * 86400.0
        hit = sky._primary_between(a, a + 86400.0)
        if hit is None:
            continue
        p = Phase(hit[0], hit[1])
        if any(d.year == year for d in p.dates):
            out.append(p)
    return tuple(out)


def _copy() -> dict[str, Any]:
    text: dict[str, Any] = json.loads(COPY.read_text(encoding="utf-8"))
    return text


def _year(text: str, year: int) -> str:
    return text.replace("{year}", str(year))


def month_day(d: dt.date) -> str:
    return f"{MONTHS[d.month - 1]} {d.day}"


def date_text(dates: tuple[dt.date, ...], day_only: bool = False) -> str:
    """Eastern Time's date, then any other zone's that differs: "August 17
    (August 16 in Alaska and Hawaii)". With `day_only`, a date in Eastern's
    month is its day alone ("14 (13 in Pacific, Alaska and Hawaii)"), as in a
    table whose rows are months."""
    first = dates[0]

    def show(d: dt.date) -> str:
        return str(d.day) if day_only and d.month == first.month and d.year == first.year else month_day(d)

    others: dict[dt.date, list[str]] = {}
    for (name, _), d in zip(ZONES[1:], dates[1:], strict=True):
        if d != first:
            others.setdefault(d, []).append(name)
    parts = [f"{show(d)} in {_join(names)}" for d, names in sorted(others.items())]
    return show(first) + (f" ({'; '.join(parts)})" if parts else "")


def _join(parts: list[str]) -> str:
    if len(parts) <= 2:
        return " and ".join(parts)
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def _ecliptic(ts: float) -> tuple[float, float]:
    """The moon's ecliptic latitude (degrees) and distance (km) at ts."""
    _, lat, dist = sky._moon_sun(ts)
    return lat, dist


def parallax(dist_km: float) -> float:
    """The moon's horizontal parallax, degrees."""
    return math.degrees(math.asin(sky.EARTH_RADIUS_KM / dist_km))


def closest_full(year: int = YEAR) -> Phase:
    """The full moon of `year` (by Eastern date) nearest the Earth."""
    fulls = [p for p in phases(year) if p.kind == FULL and p.dates[0].year == year]
    return min(fulls, key=lambda p: _ecliptic(p.at)[1])


def equinox(year: int) -> float:
    """The September equinox: the sun's apparent longitude at 180 degrees."""
    lo = dt.datetime(year, 9, 15, tzinfo=dt.UTC).timestamp()
    hi = dt.datetime(year, 9, 30, tzinfo=dt.UTC).timestamp()

    def lon(ts: float) -> float:
        t = np.array([(float(sky.julian_day(ts)) - sky.J2000) / 36525.0])
        return float(sky._sun_terms(t)[2][0]) % 360.0

    for _ in range(50):
        mid = (lo + hi) / 2
        if lon(mid) < 180.0:
            lo = mid
        else:
            hi = mid
    return hi


@dataclass(frozen=True)
class FullMoon:
    name: str
    dates: tuple[dt.date, ...]
    also: tuple[str, ...]  # the closest full moon, an eclipse


def full_moons(year: int = YEAR) -> list[FullMoon]:
    """The year's full moons by name. Each month must hold exactly one in
    every zone, and the one nearest the September equinox must be
    September's, so that the names fall as the copy has them; a year with a
    second full moon in a month, or an October Harvest Moon, stops the build
    until its names are edited."""
    copy = _copy()
    fulls = [p for p in phases(year) if p.kind == FULL]
    for zone in range(len(ZONES)):
        months = [p.dates[zone].month for p in fulls if p.dates[zone].year == year]
        if months != list(range(1, 13)):
            raise ValueError(f"moon: {year} does not have one full moon a month in {ZONES[zone][0]} Time")
    harvest = min(fulls, key=lambda p: abs(p.at - equinox(year)))
    if harvest.dates[0].month != 9:
        raise ValueError(f"moon: the {year} Harvest Moon is not in September; edit the names")
    closest = closest_full(year)
    lunar = [e for e in eclipses() if e.kind == "penumbral"]
    out = []
    for p in fulls:
        if p.dates[0].year != year:
            continue
        also: list[str] = []
        if p == closest:
            also.append(_year(copy["full"]["closest"], year))
        if any(abs(e.at - p.at) <= ECLIPSE_HOURS * 3600 for e in lunar):
            also.append(copy["full"]["eclipse"])
        out.append(FullMoon(copy["names"][p.dates[0].month - 1], p.dates, tuple(also)))
    return out


@dataclass(frozen=True)
class MonthRow:
    month: str
    cells: tuple[str, ...]  # new moon, first quarter, full moon, last quarter: "" for none


def phase_rows(year: int = YEAR) -> list[MonthRow]:
    """One row a month: the dates of each kind of phase whose Eastern date
    is in that month, in order, joined with commas."""
    rows = []
    for m in range(1, 13):
        cells = []
        for kind in (NEW, FIRST, FULL, LAST):
            hits = [p for p in phases(year) if p.kind == kind and (p.dates[0].year, p.dates[0].month) == (year, m)]
            cells.append(", ".join(date_text(p.dates, day_only=True) for p in hits))
        rows.append(MonthRow(MONTHS[m - 1], tuple(cells)))
    return rows


@dataclass(frozen=True)
class Eclipse:
    kind: str  # penumbral, annular or total
    at: float  # greatest eclipse, POSIX seconds

    @property
    def dates(self) -> tuple[dt.date, ...]:
        return tuple(dt.datetime.fromtimestamp(self.at, ZoneInfo(tz)).date() for _, tz in ZONES)


def eclipses() -> list[Eclipse]:
    out = []
    for e in _copy()["eclipseList"]:
        at = dt.datetime.strptime(e["greatest"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=dt.UTC)
        out.append(Eclipse(e["kind"], at.timestamp()))
    return out


def _limits(p: Phase) -> tuple[float, float, float, float]:
    """(the moon's distance from the ecliptic seen from the Earth's center,
    in degrees, near the shortest; the eclipse limit for this full or new
    moon; the moon's semidiameter; the sun's semidiameter). A lunar eclipse
    happens when the moon touches the penumbra; a solar one when the
    penumbral cone touches the Earth."""
    lat, dist = _ecliptic(p.at)
    pi_m = parallax(dist)
    s_m = 0.2725 * pi_m
    s_s = SUN_SEMI_AU  # within 1.7% all year; the slack covers it
    # At least, the distance is |lat| cos(5.145 deg), the inclination.
    gap = abs(lat) * math.cos(math.radians(5.145))
    # The penumbra's radius (Danjon's 2% for the atmosphere) plus the moon's,
    # or the penumbral cone at the Earth's distance.
    lunar = 1.02 * (pi_m + SUN_PARALLAX + s_s) + s_m
    limit = lunar if p.kind == FULL else pi_m - SUN_PARALLAX + s_s + s_m
    return gap, limit, s_m, s_s


def eclipse_problems(year: int = YEAR) -> list[str]:
    """What is wrong with the committed eclipse list for `year`, by this
    module's own moon: an eclipse with no full or new moon of its kind
    within ECLIPSE_HOURS, one too far from a node, an annular or total
    eclipse whose disks do not say so, or a full or new moon near enough to a
    node to be an eclipse that the list leaves out."""
    problems: list[str] = []
    listed = eclipses()
    near: set[Phase] = set()
    for e in listed:
        kind = FULL if e.kind == "penumbral" else NEW
        hits = [p for p in phases(year) if p.kind == kind and abs(p.at - e.at) <= ECLIPSE_HOURS * 3600]
        if len(hits) != 1:
            problems.append(f"eclipse {e.kind} at {e.at}: no {'full' if kind == FULL else 'new'} moon within an hour")
            continue
        near.add(hits[0])
        gap, limit, s_m, s_s = _limits(hits[0])
        if gap > limit + SLACK:
            problems.append(
                f"eclipse {e.kind} at {e.at}: the moon is {gap:.2f} deg off the ecliptic, limit {limit:.2f}"
            )
        if e.kind == "annular" and s_m >= s_s * 0.99:
            problems.append(f"eclipse at {e.at}: the moon's disk is not smaller than the sun's")
        if e.kind == "total" and s_m <= s_s * 0.97:
            problems.append(f"eclipse at {e.at}: the moon's disk is not larger than the sun's")
    for p in phases(year):
        if p.kind in (NEW, FULL) and p not in near and p.dates[0].year == year:
            gap, limit, _, _ = _limits(p)
            if gap < limit + SLACK:
                problems.append(f"{month_day(p.dates[0])}: a {'full' if p.kind == FULL else 'new'} moon near a node")
    return problems


@dataclass(frozen=True)
class ShopLine:
    key: str  # the listing id
    title: str
    url: str


def is_moon_gift(g: Gift) -> bool:
    return g.kind == "moon" or (g.kind == "printed" and g.title.startswith(PRINTED_MOON))


def shop(gifts_shown: list[Gift]) -> dict[str, Any] | None:
    """The page's shop section: the moon entries of copy/gifts.json that
    show in this build, printed ones first, each as the tide gifts page
    names it; None when none shows."""
    moon = [g for g in gifts_shown if is_moon_gift(g)]
    if not moon:
        return None
    copy = _copy()["shop"]
    printed = [ShopLine(g.ref, g.title, g.url) for g in moon if g.kind == "printed"]
    digital = [ShopLine(g.ref, g.title, g.url) for g in moon if g.kind == "moon"]
    years = {g.year for g in moon if g.year is not None} or {YEAR}
    groups = [(copy[k], lines) for k, lines in (("printed", printed), ("digital", digital)) if lines]
    return {
        "heading": copy["heading"],
        "text": _year(copy["text"], max(years)),
        "groups": groups,
    }


def block(gifts_shown: list[Gift], year: int = YEAR) -> dict[str, Any]:
    """What moon.html.jinja needs."""
    problems = eclipse_problems(year)
    if problems:
        raise ValueError("moon: " + "; ".join(problems))
    copy = _copy()
    fulls = full_moons(year)
    shown = [e for e in eclipses() if any(d.year == year for d in e.dates)]
    kinds = copy["eclipses"]["kinds"]
    words = {
        "{year}": str(year),
        "{fullCount}": str(len(fulls)),
        "{eclipseCount}": ["no", "one", "two", "three", "four", "five", "six", "seven"][len(shown)],
        "{firstName}": fulls[0].name,
        "{firstDate}": date_text(fulls[0].dates),
        "{lastName}": fulls[-1].name,
        "{lastDate}": date_text(fulls[-1].dates),
    }

    def fill(text: str) -> str:
        for k, v in words.items():
            text = text.replace(k, v)
        return text

    return {
        "year": year,
        "title": fill(copy["title"]),
        "heading": fill(copy["heading"]),
        "description": fill(copy["description"]),
        "lead": fill(copy["lead"]),
        "zones": copy["zones"],
        "full": {
            **copy["full"],
            "heading": fill(copy["full"]["heading"]),
            "rows": [(r.name, date_text(r.dates), "; ".join(r.also)) for r in fulls],
        },
        "phases": {**copy["phases"], "heading": fill(copy["phases"]["heading"]), "rows": phase_rows(year)},
        "eclipses": {
            **copy["eclipses"],
            "heading": fill(copy["eclipses"]["heading"]),
            "rows": [(date_text(e.dates), kinds[e.kind]) for e in shown],
        },
        "method": {
            "heading": copy["method"]["heading"],
            "text": fill(copy["method"]["text"]),
            "zones": copy["method"]["zones"],
            "stations": copy["method"]["stations"],
        },
        "shop": shop(gifts_shown),
        "rel": REL,
    }


def link(year: int = YEAR) -> dict[str, str]:
    """The footer's link to the page."""
    return {"path": PATH, "label": _year(_copy()["footer"], year)}
