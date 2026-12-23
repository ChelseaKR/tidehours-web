"""The drawings on the About page (docs/DECISIONS.md 0083).

Three pictures of the method, each computed from the committed NOAA data
with the site's own engine, for fixed days so the page does not change from
build to build:

- `waves`: a tide as a sum of waves. San Francisco's four largest
  constituents, each drawn alone, and the sum of all of the station's
  constituents, over two days.
- `reading`: the chart a station page shows for one of those days, to
  explain beside a key.
- `moved`: a subordinate station. San Francisco's highs and lows, and the
  same ones at Napa after NOAA's published corrections.

No drawing has text in it: the words are HTML beside it (a key and a
caption), as on the station charts.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from zoneinfo import ZoneInfo

import numpy as np

from .catalog import Catalog
from .days import Day, clock, feet, local_midnight, station_day
from .engine import HarmonicPredictor, Offsets, TideEvent, utc_year

REFERENCE = "9414290"  # San Francisco (Golden Gate), CA
SUBORDINATE = "9415623"  # Napa, Napa River, CA
FIRST = dt.date(2026, 11, 10)  # an ordinary 24-hour day
SHOWN = 4  # constituents drawn alone
W, H = 640.0, 240.0
PAD = 10.0
STEP = 600.0


@dataclass(frozen=True)
class Wave:
    name: str
    amplitude_ft: float  # NOAA's amplitude times the year's node factor
    period_hours: float
    css: str


@dataclass(frozen=True)
class Waves:
    svg: str
    waves: list[Wave]
    total: int  # constituents in the sum
    place: str
    first: dt.date
    last: dt.date


@dataclass(frozen=True)
class Moved:
    svg: str
    reference: str
    place: str
    date: dt.date
    offsets: Offsets
    pairs: list[tuple[str, str, str, str, str]]  # kind, time and height at each station


def contributions(p: HarmonicPredictor, times: np.ndarray) -> np.ndarray:
    """Each constituent's part of the predicted height at each time, in
    feet: a (times x constituents) array whose rows sum, with the station's
    mean level `z0`, to `p.heights(times)`. All times must be in one UTC
    year."""
    years = {utc_year(float(times.min())), utc_year(float(times.max()))}
    if len(years) != 1:
        raise ValueError("times span two years")
    y = p.years.get(years.pop())
    amp = y.f[p.index] * p.amplitude
    arg0 = y.vu[p.index] - p.phase
    hours = (times - y.start) / 3_600
    out: np.ndarray = np.cos(np.radians(np.outer(hours, p.speed) + arg0)) * amp
    return out


@dataclass(frozen=True)
class Frame:
    """Where a time and a height fall in the drawing."""

    start: float
    end: float
    lo: float
    hi: float

    def x(self, t: float) -> float:
        return PAD + (t - self.start) / (self.end - self.start) * (W - 2 * PAD)

    def y(self, h: float) -> float:
        pad = max((self.hi - self.lo) * 0.08, 0.1)
        return PAD + (self.hi + pad - h) / (self.hi - self.lo + 2 * pad) * (H - 2 * PAD)

    def path(self, times: np.ndarray, heights: np.ndarray) -> str:
        return "M" + " L".join(
            f"{self.x(float(t)):.1f},{self.y(float(h)):.1f}" for t, h in zip(times, heights, strict=True)
        )

    def svg(self, parts: list[str], quarter_days: int) -> str:
        """The drawing, with an upright line every six hours behind it."""
        step = (self.end - self.start) / quarter_days
        ticks = "".join(
            f'<line class="tick" x1="{self.x(self.start + i * step):.1f}" x2="{self.x(self.start + i * step):.1f}" '
            f'y1="{PAD}" y2="{H - PAD}"/>'
            for i in range(quarter_days + 1)
        )
        return (
            f'<svg class="tide-chart about-chart" viewBox="0 0 {W:.0f} {H:.0f}" aria-hidden="true" focusable="false">'
            + ticks
            + "".join(parts)
            + "</svg>"
        )


def waves(cat: Catalog) -> Waves:
    station = cat.station(REFERENCE)
    if station is None:
        raise ValueError(f"no station {REFERENCE}")
    p = cat.harmonic(REFERENCE)
    zone = ZoneInfo(station.tz)
    start = local_midnight(FIRST, zone)
    end = local_midnight(FIRST + dt.timedelta(days=2), zone)
    grid = np.arange(start, end + 1, STEP)
    parts_ft = contributions(p, grid)
    total = parts_ft.sum(axis=1)
    fr = Frame(start, end, float(total.min()), float(total.max()))
    y_amp = p.years.get(utc_year(start)).f[p.index] * p.amplitude
    order = [int(i) for i in np.argsort(-y_amp)[:SHOWN]]
    names = cat.constituent_names(REFERENCE)
    drawn: list[Wave] = []
    parts = [f'<line class="grid datum" x1="{PAD}" x2="{W - PAD}" y1="{fr.y(0.0):.1f}" y2="{fr.y(0.0):.1f}"/>']
    for rank, i in enumerate(order, start=1):
        css = f"wave wave-{rank}"
        parts.append(f'<path class="{css}" d="{fr.path(grid, parts_ft[:, i])}"/>')
        drawn.append(Wave(names[i], float(y_amp[i]), 360.0 / float(p.speed[i]), css))
    parts.append(f'<path class="curve" d="{fr.path(grid, total)}"/>')
    return Waves(fr.svg(parts, 8), drawn, len(names), station.display_name, FIRST, FIRST + dt.timedelta(1))


def reading(cat: Catalog) -> Day:
    """The station page's own chart and table for the example day."""
    station = cat.station(REFERENCE)
    if station is None:
        raise ValueError(f"no station {REFERENCE}")
    return station_day(station, cat.predictor(REFERENCE), FIRST)


def _row(e: TideEvent, zone: ZoneInfo) -> tuple[str, str]:
    return clock(dt.datetime.fromtimestamp(round(e.time / 60) * 60, zone)), feet(e.height)


def moved(cat: Catalog) -> Moved:
    ref, sub = cat.station(REFERENCE), cat.station(SUBORDINATE)
    if ref is None or sub is None or sub.reference_id != REFERENCE:
        raise ValueError(f"{SUBORDINATE} is not predicted from {REFERENCE}")
    zone = ZoneInfo(ref.tz)
    start = local_midnight(FIRST, zone)
    end = local_midnight(FIRST + dt.timedelta(days=1), zone)
    o = cat.offsets(SUBORDINATE)
    p = cat.harmonic(REFERENCE)
    # The reference station's highs and lows of the day, and each one moved
    # as NOAA's corrections move it; a moved one can fall past midnight.
    here = p.events(start, end)
    there = [
        TideEvent(
            e.time + (o.high_time_minutes if e.kind == "H" else o.low_time_minutes) * 60,
            (e.height * (o.high_height if e.kind == "H" else o.low_height))
            if o.adjustment == "R"
            else e.height + (o.high_height if e.kind == "H" else o.low_height),
            e.kind,
        )
        for e in here
    ]
    last = max(end, max(e.time for e in there) + 3_600.0)
    heights = [e.height for e in here + there]
    grid = np.arange(start, last + 1, STEP)
    curve = p.heights(grid)
    fr = Frame(start, last, min([*heights, float(curve.min())]), max([*heights, float(curve.max())]))
    parts = [f'<path class="curve" d="{fr.path(grid, curve)}"/>']
    for a, b in zip(here, there, strict=True):
        parts.append(
            f'<line class="shift" x1="{fr.x(a.time):.1f}" y1="{fr.y(a.height):.1f}" '
            f'x2="{fr.x(b.time):.1f}" y2="{fr.y(b.height):.1f}"/>'
        )
        parts.append(f'<circle class="dot dot-{a.kind}" cx="{fr.x(a.time):.1f}" cy="{fr.y(a.height):.1f}" r="4.5"/>')
        parts.append(
            f'<circle class="dot-moved dot-{b.kind}" cx="{fr.x(b.time):.1f}" cy="{fr.y(b.height):.1f}" r="5.5"/>'
        )
    pairs = [
        ("High" if a.kind == "H" else "Low", *_row(a, zone), *_row(b, zone)) for a, b in zip(here, there, strict=True)
    ]
    quarter_days = round((last - start) / 21_600.0)
    return Moved(fr.svg(parts, quarter_days), ref.display_name, sub.display_name, FIRST, o, pairs)
