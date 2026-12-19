"""A station's year at a glance: the highest high and the lowest low of each
month, with the month's full and new moons (docs/DECISIONS.md 0087).

Only a station whose own page links to a printed tide table or a printable
tide calendar for `YEAR` gets one, at /stations/<id>/<YEAR>/, and only with
the switch on (`--year-pages`). The page shows two tides a month, never a
day's or a week's table: every day of the year is what the book and the
calendar it links to are for, and the 7-day table is the app's (0001).

The tides are the station page's own: one call to the station's predictor
over the station's local year, stands removed as on every page (0004), so a
month's highest high is the one the station page shows on that date. The
year is fixed, as the moon page's and the tide clock's are (0069, 0082): a
new year is an edit to the constant, never the clock. A month with no high
or no low says so; it never borrows a neighbor's.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from . import moon
from .catalog import Station
from .days import Event, _event, feet, local_midnight
from .engine import Predictor

YEAR = 2027
MONTHS = moon.MONTHS
TITLE_TIERS = (
    "{} tides {}: highest and lowest each month",
    "{} tides {}: highest and lowest",
    "{} tide chart {}",
    "{} tides {}",
)
DESCRIPTION_MAX = 155
TITLE_MAX = 60


def path(station_id: str, year: int = YEAR) -> str:
    return f"stations/{station_id}/{year}/"


@dataclass(frozen=True)
class Extreme:
    """One tide named in a month's row: its local date and the event."""

    date: dt.date
    event: Event

    @property
    def when(self) -> str:
        """ "Jan 21, 9:39 AM"."""
        return f"{self.date.strftime('%b')} {self.date.day}, {self.event.time}"

    @property
    def on(self) -> str:
        """ "Jan 21 at 9:39 AM", for a sentence."""
        return f"{self.date.strftime('%b')} {self.date.day} at {self.event.time}"


@dataclass(frozen=True)
class Month:
    number: int
    high: Extreme | None  # None: no high tide predicted in the month
    low: Extreme | None
    full: tuple[dt.date, ...]
    new: tuple[dt.date, ...]

    @property
    def name(self) -> str:
        return MONTHS[self.number - 1]

    @property
    def range_ft(self) -> str | None:
        """The month's span from its lowest low to its highest high, or None
        when either is missing."""
        if self.high is None or self.low is None:
            return None
        return feet(self.high.event.raw_height - self.low.event.raw_height)


@dataclass(frozen=True)
class Year:
    year: int
    months: tuple[Month, ...]

    @property
    def highest(self) -> Extreme | None:
        found = [m.high for m in self.months if m.high is not None]
        return max(found, key=lambda x: x.event.raw_height) if found else None

    @property
    def lowest(self) -> Extreme | None:
        found = [m.low for m in self.months if m.low is not None]
        return min(found, key=lambda x: x.event.raw_height) if found else None


def _pick(events: Sequence[tuple[dt.date, Event]], kind: str, top: bool) -> Extreme | None:
    """The month's highest high (top) or lowest low; the first of a tie."""
    best: Extreme | None = None
    for d, e in events:
        if e.kind != kind:
            continue
        if best is None or (e.raw_height > best.event.raw_height if top else e.raw_height < best.event.raw_height):
            best = Extreme(d, e)
    return best


def phase_dates(tz: str, year: int, kind: int) -> dict[int, tuple[dt.date, ...]]:
    """Month number -> the local dates of that phase in the station's zone.
    The phases of the years on either side are read too, so a phase near
    New Year in a zone far from the mainland's is not lost."""
    out: dict[int, list[dt.date]] = {}
    for y in (year - 1, year, year + 1):
        for p in moon.phases(y):
            d = p.date_in(tz)
            if p.kind == kind and d.year == year and d not in out.get(d.month, []):
                out.setdefault(d.month, []).append(d)
    return {m: tuple(sorted(ds)) for m, ds in out.items()}


def compute(station: Station, predictor: Predictor, year: int = YEAR) -> Year:
    zone = ZoneInfo(station.tz)
    start = local_midnight(dt.date(year, 1, 1), zone)
    end = local_midnight(dt.date(year + 1, 1, 1), zone)
    by_month: dict[int, list[tuple[dt.date, Event]]] = {m: [] for m in range(1, 13)}
    for raw in predictor.events(start, end):
        e = _event(raw, zone)
        d = dt.date.fromisoformat(e.iso[:10])
        by_month[d.month].append((d, e))
    full = phase_dates(station.tz, year, moon.FULL)
    new = phase_dates(station.tz, year, moon.NEW)
    months = tuple(
        Month(m, _pick(by_month[m], "High", True), _pick(by_month[m], "Low", False), full.get(m, ()), new.get(m, ()))
        for m in range(1, 13)
    )
    return Year(year, months)


def title(place: str, year: int = YEAR) -> str:
    """The longest of TITLE_TIERS that fits in TITLE_MAX characters, else
    the shortest, as a station page's title is fitted (0020)."""
    titles = [t.format(place, year) for t in TITLE_TIERS]
    return next((t for t in titles if len(t) <= TITLE_MAX), titles[-1])


def description(place: str, y: Year) -> str:
    hi, lo = y.highest, y.lowest
    head = f"{place} tides in {y.year}: the highest and lowest tide of each month."
    if hi is None or lo is None:
        return head
    tiers = (
        f"{head} Highest {hi.event.height_ft} on {hi.on}; lowest {lo.event.height_ft} on {lo.on}.",
        f"{head} Highest {hi.event.height_ft}, lowest {lo.event.height_ft}.",
        head,
    )
    return next((t for t in tiers if len(t) <= DESCRIPTION_MAX), tiers[-1])


def day_list(dates: tuple[dt.date, ...]) -> str:
    """ "Jan 7" or "Jan 1 and 30"; "none" for a month without one (a full
    moon skips a February about once in 19 years)."""
    if not dates:
        return "none"
    first = f"{dates[0].strftime('%b')} {dates[0].day}"
    return first + "".join(f" and {d.day}" for d in dates[1:])
