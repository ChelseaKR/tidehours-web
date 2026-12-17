"""Refresh src/tidehours/data/flood.json: NOAA's flood thresholds and the
list of stations with a working water-level gauge (docs/DECISIONS.md 0079).
Network; run by hand, never in `make verify` or the daily build.

    uv run python scripts/refresh_flood.py

1. One request for NOAA CO-OPS's active water-level stations with their
   flood levels: `mdapi/prod/webapi/stations.json?type=waterlevels&expand=floodlevels&units=english`.
   Only the stations the site's catalog predicts from harmonic constants
   are kept. A station in that list has a gauge that reports; the file
   lists it even when NOAA gives it no flood level.
2. One request per station that has a flood level, half a second apart, for
   its datums (`stations/{id}/datums.json?units=english`): NOAA gives the
   flood levels in feet on the station datum, and the site's heights are
   feet above MLLW, so each station's MLLW on the station datum is kept
   beside them. A station with a flood level and no MLLW datum is listed
   without thresholds.

The numbers are written as NOAA sent them; src/tidehours/flood.py does the
subtraction. A failed request or a response without the expected fields
exits non-zero and writes nothing. Then record the printed SHA-256 in
docs/DATA.md.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "src" / "tidehours" / "data"
MDAPI = "https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi"
UA = "tidehours.com data refresh"
SETS = ("nws", "nos")
LEVELS = ("minor", "moderate", "major")
MIN_GAUGES = 150


def get_json(url: str) -> Any:
    if not url.startswith("https://api.tidesandcurrents.noaa.gov/"):
        raise SystemExit(f"refusing to fetch {url}")
    for attempt in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})  # noqa: S310
            with urllib.request.urlopen(req, timeout=120) as res:  # noqa: S310
                return json.load(res)
        except Exception as err:
            if attempt == 3:
                raise SystemExit(f"{url}: {err}") from err
            time.sleep(2 * attempt)
    raise AssertionError("unreachable")


def levels(raw: Any) -> dict[str, dict[str, float]]:
    """NOAA's flood levels as {"nws": {"minor": ..}, "nos": {..}}, with only
    the numbers it gives."""
    out: dict[str, dict[str, float]] = {}
    for name in SETS:
        found = {lv: float(v) for lv in LEVELS if isinstance(v := (raw or {}).get(f"{name}_{lv}"), (int, float))}
        if found:
            out[name] = found
    return out


def mllw(sid: str) -> float | None:
    d = get_json(f"{MDAPI}/stations/{sid}/datums.json?units=english")
    values = {x["name"]: x["value"] for x in d.get("datums") or []}
    v = values.get("MLLW")
    return float(v) if isinstance(v, (int, float)) else None


def main() -> int:
    harmonic = {s["id"] for s in json.loads((DATA / "stations.json").read_text(encoding="utf-8"))["harmonic"]}
    listed = get_json(f"{MDAPI}/stations.json?type=waterlevels&expand=floodlevels&units=english")["stations"]
    gauges = {s["id"]: s for s in listed if s.get("id") in harmonic}
    if len(gauges) < MIN_GAUGES:
        raise SystemExit(f"only {len(gauges)} of the catalog's stations in NOAA's water-level list")
    stations: dict[str, dict[str, Any]] = {}
    for sid in sorted(gauges):
        entry: dict[str, Any] = {}
        found = levels(gauges[sid].get("floodlevels"))
        if found:
            datum = mllw(sid)
            time.sleep(0.5)
            if datum is not None:
                entry = {"mllwOnStationDatumFt": datum, **found}
        stations[sid] = entry
    out = DATA / "flood.json"
    out.write_text(
        json.dumps(
            {
                "source": (
                    f"{MDAPI}/stations.json?type=waterlevels&expand=floodlevels&units=english and "
                    f"{MDAPI}/stations/{{id}}/datums.json?units=english (NOAA CO-OPS), public domain"
                ),
                "retrieved": dt.date.today().isoformat(),
                "units": "feet on the station datum",
                "stations": stations,
            },
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )
    with_levels = sum(1 for e in stations.values() if e)
    print(
        f"flood.json {hashlib.sha256(out.read_bytes()).hexdigest()}; "
        f"{len(stations)} gauges, {with_levels} with flood levels"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
