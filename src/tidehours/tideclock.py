"""How well a tide clock follows a station's predicted high tides
(docs/DECISIONS.md 0082).

A tide clock is a clock with one hand that goes around once every 12 hours
25 minutes 14 seconds, half a mean lunar day, and points to "high tide" once
a turn. It assumes high tides that far apart, every time. `measure` asks how
often that is so at one station: it runs the clock through a year of the
station's own predicted highs and counts how many of the clock's high tides
fall within 30 and within 60 minutes of a predicted one.

The clock gets every benefit: at the start of each month (UTC) it is set
again, to the setting that fits that month's predicted highs best (their
circular mean on the clock's cycle). A real clock is set once, at one high
tide, so a real one does no better than this.

The verdict is from the share within an hour, as a whole percent, the number
the page shows: the cut-offs are this site's own, not NOAA's. Only harmonic
stations are measured; a subordinate station's highs are its reference
station's moved by a fixed number of minutes, so its answer is its
reference station's.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from tidehours.catalog import DATA_DIR

CYCLE = 12 * 3_600.0 + 25 * 60.0 + 14.0  # seconds from one clock high tide to the next
YEAR = 2027
FILE = DATA_DIR / "tideclock.json"
STATIONS_FILE = DATA_DIR / "stations.json"
PATH = "tide-clock/"
LINK = {"path": PATH, "label": "Do tide clocks work here?"}  # the footer's link


@dataclass(frozen=True)
class Verdict:
    key: str
    floor: int  # the lowest whole percent within an hour that earns it
    short: str  # the answer, as a sentence
    word: str  # for a table cell


CLOSE = Verdict("close", 90, "A tide clock keeps close to the tide here.", "Keeps close")
ROUGH = Verdict("rough", 70, "A tide clock is a rough guide here.", "Rough guide")
POOR = Verdict("poor", 50, "A tide clock is often more than an hour off here.", "Often over an hour off")
NO = Verdict("no", 0, "A tide clock does not follow the tide here.", "Does not follow the tide")
VERDICTS = (CLOSE, ROUGH, POOR, NO)


def classify(percent_60: int) -> Verdict:
    """The verdict for a whole percent of clock highs within an hour."""
    for v in VERDICTS:
        if percent_60 >= v.floor:
            return v
    raise ValueError(f"not a percent: {percent_60}")


@dataclass(frozen=True)
class Measured:
    clock_highs: int  # the clock's high tides in the year
    within_30: int  # of them, within 30 minutes of a predicted high
    within_60: int

    @property
    def percent_30(self) -> int:
        return round(100 * self.within_30 / self.clock_highs)

    @property
    def percent_60(self) -> int:
        return round(100 * self.within_60 / self.clock_highs)

    @property
    def verdict(self) -> Verdict:
        return classify(self.percent_60)


def _utc(year: int, month: int) -> float:
    return dt.datetime(year + (month - 1) // 12, (month - 1) % 12 + 1, 1, tzinfo=dt.UTC).timestamp()


def best_setting(highs: Sequence[float]) -> float:
    """The moment in the clock's cycle (seconds, 0 to CYCLE) that sits
    closest to these highs: their circular mean."""
    turn = 2 * math.pi / CYCLE
    s = sum(math.sin(turn * (t % CYCLE)) for t in highs)
    c = sum(math.cos(turn * (t % CYCLE)) for t in highs)
    return (math.atan2(s, c) % (2 * math.pi)) / turn


def count(highs: Sequence[float], year: int = YEAR) -> Measured | None:
    """Run the clock through `year` against sorted predicted high-tide times
    (Unix seconds) that cover the year and a day each side. None when a
    month has no predicted high at all: nothing to set the clock by."""
    n = close = near = 0
    for month in range(1, 13):
        start, end = _utc(year, month), _utc(year, month + 1)
        own = highs[bisect_left(highs, start) : bisect_left(highs, end)]
        if not own:
            return None
        t = best_setting(own)
        t += math.ceil((start - t) / CYCLE) * CYCLE
        while t < end:
            i = bisect_left(highs, t)
            off = min(abs(t - h) for h in highs[max(0, i - 1) : i + 1])
            n += 1
            close += off <= 1_800.0
            near += off <= 3_600.0
            t += CYCLE
    return Measured(n, close, near)


def measure(predictor: object, year: int = YEAR) -> Measured | None:
    """`count` on a predictor's own highs for the year."""
    events = predictor.events(_utc(year, 1) - 86_400.0, _utc(year, 13) + 86_400.0)  # type: ignore[attr-defined]
    return count([e.time for e in events if e.kind == "H"], year)


def stations_sha256(path: Path = STATIONS_FILE) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass(frozen=True)
class Table:
    year: int
    computed: str  # ISO date the file was written
    source_sha256: str  # of the stations.json it was computed from
    by_id: dict[str, Measured]


def load(path: Path | None = None) -> Table:
    raw = json.loads((path or FILE).read_text(encoding="utf-8"))
    if raw.get("schema") != 1:
        raise ValueError(f"unsupported tideclock.json schema {raw.get('schema')!r}")
    if raw["cycleSeconds"] != CYCLE:
        raise ValueError("tideclock.json was computed for another clock")
    by_id = {sid: Measured(int(row[0]), int(row[1]), int(row[2])) for sid, row in raw["stations"].items()}
    for sid, m in by_id.items():
        if not 0 <= m.within_30 <= m.within_60 <= m.clock_highs or m.clock_highs <= 0:
            raise ValueError(f"tideclock.json: impossible counts for {sid}")
    return Table(int(raw["year"]), str(raw["computed"]), str(raw["stationsSha256"]), by_id)


@dataclass(frozen=True)
class Shown:
    """What a station page says."""

    measured: Measured
    at_reference: bool  # measured at the station's reference station


def shown(table: Table, station_id: str, reference_id: str | None) -> Shown | None:
    """A harmonic station's own measurement, or its reference station's for
    a subordinate one; None when neither was measured."""
    m = table.by_id.get(reference_id or station_id)
    return Shown(m, reference_id is not None) if m is not None else None


@dataclass(frozen=True)
class StateRow:
    code: str
    name: str
    path: str
    stations: int  # harmonic stations measured
    low: int  # the lowest percent within an hour among them
    typical: int  # the middle station's (the lower of two middles)
    high: int

    @property
    def verdict(self) -> Verdict:
        return classify(self.typical)


def state_row(table: Table, code: str, name: str, path: str, station_ids: Sequence[str]) -> StateRow | None:
    """One state's line on the hub page, from its measured stations; None
    when it has none."""
    shares = sorted(table.by_id[i].percent_60 for i in station_ids if i in table.by_id)
    if not shares:
        return None
    return StateRow(code, name, path, len(shares), shares[0], shares[(len(shares) - 1) // 2], shares[-1])


def before(predictor: object, midnight: float, zone: dt.tzinfo) -> str | None:
    """The last high or low before a station's first day on the page, as
    "<ISO time> high" or "<ISO time> low", for the page's clock face: with
    it the hand has somewhere to be before the day's first tide. None when
    there is none in the 36 hours before."""
    events = [e for e in predictor.events(midnight - 36 * 3_600.0, midnight) if e.time < midnight]  # type: ignore[attr-defined]
    if not events:
        return None
    last = events[-1]
    t = dt.datetime.fromtimestamp(round(last.time / 60) * 60, zone)
    return f"{t.isoformat(timespec='minutes')} {'high' if last.kind == 'H' else 'low'}"
