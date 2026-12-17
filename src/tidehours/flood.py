"""Flood levels on a station page, and the reading of a live gauge
(docs/DECISIONS.md 0079).

Two things, each with its own switch, both off by default:

1. Flood levels (`Config.flood`, `--flood`). NOAA CO-OPS publishes, for
   many of its water-level gauges, the heights where minor, moderate and
   major flooding begin: the National Weather Service's levels for the
   gauge, and NOAA's own high tide flooding levels. `data/flood.json`
   (scripts/refresh_flood.py) holds them as NOAA sends them, in feet on
   the station datum, with each station's MLLW on that datum. A page shows
   one set, the National Weather Service's when it has a minor level and
   NOAA's otherwise, in feet above MLLW, and says which of the page's
   predicted high tides reach a level. Heights are compared as the page
   prints them, at a tenth of a foot, so the sentence never disagrees with
   the tide table above it.

2. The water now (`Config.live_water`, `--live-water`, needs the first).
   On the page of a station whose gauge reports, a script asks NOAA's
   public data service, from the reader's browser, for the latest observed
   water level and NOAA's prediction for the same minute. This is the one
   observation on the site. The build writes no number for it: the section
   is empty and hidden until the script has a reading under half an hour
   old, and stays that way when NOAA does not answer.

Neither is a flood forecast, and every page that shows either says that
flood watches, warnings and advisories come from the National Weather
Service.
"""

from __future__ import annotations

import datetime as dt
import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .days import feet, no_negative_zero, short_date

DATA = Path(__file__).parent / "data" / "flood.json"
COPY = Path(__file__).parent / "copy" / "flood.json"
LEVELS = ("minor", "moderate", "major")
SOURCES = ("nws", "nos")  # the order of preference
NWS_FORECAST = "https://forecast.weather.gov/MapClick.php?lat={lat:.4f}&lon={lon:.4f}"
NOAA_LEVELS = "https://tidesandcurrents.noaa.gov/waterlevels.html?id={id}"
# What the reader's browser asks NOAA (the only host the script names).
LIVE_API = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"
LIVE_QUERY = "date=latest&datum=MLLW&time_zone=gmt&units=english&format=json&application=tidehours.com"
LIVE_MAX_AGE_MINUTES = 30


def tenth(value: float) -> float:
    """A height as the page prints it: to a tenth of a foot."""
    return no_negative_zero(value, 1)


@dataclass(frozen=True)
class Thresholds:
    source: str  # "nws" or "nos"
    levels: tuple[tuple[str, float], ...]  # (name, feet above MLLW), minor first, rising

    @property
    def minor(self) -> float:
        return self.levels[0][1]

    def reached(self, height: float) -> str | None:
        """The highest level a height reaches, as printed, or None."""
        found = None
        for name, level in self.levels:
            if tenth(height) >= tenth(level):
                found = name
        return found


@dataclass(frozen=True)
class Gauge:
    """A station whose gauge reports, with its flood levels if NOAA
    publishes any."""

    thresholds: Thresholds | None


@dataclass(frozen=True)
class High:
    """A predicted high tide as the page prints it."""

    date: dt.date
    time: str  # "1:40 PM"
    height: float  # feet above MLLW


def _thresholds(sid: str, entry: dict[str, Any]) -> Thresholds | None:
    datum = entry.get("mllwOnStationDatumFt")
    for source in SOURCES:
        raw = entry.get(source)
        if not isinstance(raw, dict) or "minor" not in raw:
            continue
        if not isinstance(datum, (int, float)):
            raise ValueError(f"{sid}: flood levels without MLLW on the station datum")
        levels = tuple((name, float(raw[name]) - float(datum)) for name in LEVELS if name in raw)
        printed = [tenth(v) for _, v in levels]
        if printed != sorted(set(printed)):
            raise ValueError(f"{sid}: {source} flood levels do not rise: {printed}")
        return Thresholds(source, levels)
    return None


def load(path: Path | None = None) -> tuple[dict[str, Gauge], str]:
    """Station id -> its gauge, and the day NOAA's numbers were retrieved,
    from the committed file (or `path`, for tests)."""
    raw = json.loads((path or DATA).read_text(encoding="utf-8"))
    stations, retrieved = raw.get("stations"), raw.get("retrieved")
    if not isinstance(stations, dict) or not isinstance(retrieved, str):
        raise ValueError("flood.json: no stations or no retrieved date")
    dt.date.fromisoformat(retrieved)
    return {sid: Gauge(_thresholds(sid, entry)) for sid, entry in stations.items()}, retrieved


def copy(path: Path | None = None) -> dict[str, Any]:
    text: dict[str, Any] = json.loads((path or COPY).read_text(encoding="utf-8"))
    return text


def day_name(d: dt.date) -> str:
    """ "Sunday, Nov 1", as the answer at the top of the page names a day."""
    return f"{d.strftime('%A')}, {short_date(d)}"


def levels_sentence(t: Thresholds, text: dict[str, Any]) -> str:
    parts = [text["level"].replace("{name}", name).replace("{height}", feet(level)) for name, level in t.levels]
    return str(text["levels"][t.source]).replace("{levels}", ", ".join(parts))


def reach_sentence(t: Thresholds, dates: list[dt.date], highs: Iterable[High], text: dict[str, Any]) -> str:
    """Which of the page's predicted high tides reach a flood level. With no
    high tide on the page it says so; it never names a height that is not
    there."""
    highs = list(highs)
    days = text["days_joiner"].join(day_name(d) for d in dates)
    if not highs:
        return str(text["reach"]["no_highs"]).replace("{days}", days)
    reaching = [(h, name) for h in highs if (name := t.reached(h.height)) is not None]
    if not reaching:
        top = max(highs, key=lambda h: (tenth(h.height), -highs.index(h)))
        return (
            str(text["reach"]["none"])
            .replace("{days}", days)
            .replace("{height}", feet(top.height))
            .replace("{day}", day_name(top.date))
            .replace("{time}", top.time)
        )
    items = [
        str(text["reach"]["item"])
        .replace("{day}", day_name(h.date))
        .replace("{time}", h.time)
        .replace("{height}", feet(h.height))
        .replace("{name}", name)
        for h, name in reaching
    ]
    return str(text["reach"]["some"]).replace("{list}", "; ".join(items))


def reach_stamp(t: Thresholds, highs: Iterable[High]) -> str:
    """The highest level any high tide on the page reaches, or "none": the
    section's `data-flood-reach`."""
    order = {name: i for i, name in enumerate(LEVELS)}
    found = [name for h in highs if (name := t.reached(h.height)) is not None]
    return max(found, key=order.__getitem__) if found else "none"


def block(
    gauge: Gauge | None,
    *,
    station_id: str,
    lat: float,
    lon: float,
    dates: list[dt.date],
    highs: list[High],
    retrieved: str,
    text: dict[str, Any],
) -> dict[str, Any] | None:
    """What the station template needs for the flood levels section, or None
    for a station NOAA publishes no flood level for."""
    if gauge is None or gauge.thresholds is None:
        return None
    t = gauge.thresholds
    return {
        "source": t.source,
        "minor": f"{tenth(t.minor):.1f}",
        "reach": reach_stamp(t, highs),
        "heading": text["heading"],
        "levels": levels_sentence(t, text),
        "reaching": reach_sentence(t, dates, highs, text),
        "caveat": text["caveat"],
        "nws_before": text["nws_before"],
        "nws_link": text["nws_link"],
        "nws_url": NWS_FORECAST.format(lat=lat, lon=lon),
        "noaa_before": text["noaa_before"],
        "noaa_link": str(text["noaa_link"]).replace("{id}", station_id),
        "noaa_url": NOAA_LEVELS.format(id=station_id),
        "meta": str(text["meta"]).replace("{retrieved}", retrieved),
    }


def live_block(
    gauge: Gauge | None, *, station_id: str, lat: float, lon: float, text: dict[str, Any]
) -> dict[str, Any] | None:
    """What the template needs for the live reading, or None for a station
    without a reporting gauge. No number of NOAA's is in it: only the
    station's id, its flood levels as the page prints them, and the words."""
    if gauge is None:
        return None
    live = text["live"]
    levels = [[name, tenth(v)] for name, v in gauge.thresholds.levels] if gauge.thresholds else []
    return {
        "station": station_id,
        "heading": live["heading"],
        "source": live["source"],
        "nws_before": text["nws_before"],
        "nws_link": text["nws_link"],
        "nws_url": NWS_FORECAST.format(lat=lat, lon=lon),
        "script": {
            "api": LIVE_API,
            "query": LIVE_QUERY,
            "maxAgeMinutes": LIVE_MAX_AGE_MINUTES,
            "levels": levels,
            "words": {k: live[k] for k in ("reading", "above", "below", "same", "preliminary", "flood")},
        },
    }


def privacy(text: dict[str, Any]) -> dict[str, str]:
    """The privacy page's section while the live reading is on."""
    return {"heading": text["privacy"]["heading"], "body": text["privacy"]["body"]}


def page_blocks(
    gauge: Gauge | None,
    *,
    station_id: str,
    lat: float,
    lon: float,
    days: list[Any],
    retrieved: str,
    text: dict[str, Any],
    live: bool,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """A station page's flood levels section and its live reading, each None
    when the page is due none. `days` are the page's days (days.Day)."""
    highs = [High(d.date, e.time, e.raw_height) for d in days for e in d.events if e.kind == "High"]
    levels = block(
        gauge,
        station_id=station_id,
        lat=lat,
        lon=lon,
        dates=[d.date for d in days],
        highs=highs,
        retrieved=retrieved,
        text=text,
    )
    now = live_block(gauge, station_id=station_id, lat=lat, lon=lon, text=text) if live else None
    return levels, now
