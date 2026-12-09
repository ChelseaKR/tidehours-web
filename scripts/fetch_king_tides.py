"""Fetch NOAA's own published high and low predictions for the Maine and
Massachusetts calendar stations (kingtides.EAST_STATIONS), rank them with
the site's king-tide rule, and write the result as the fixture
tests/test_king_calendar_east.py holds the site's computed runs to. Network;
run by hand, never in `make verify` or the daily build.

    uv run python scripts/fetch_king_tides.py

One request per station to the CO-OPS data API (product=predictions,
interval=hilo, datum MLLW, feet, local standard or daylight time), for the
twelve months from kingtides.SEASON_START. The fixture has the shape of
tests/fixtures/king-tides-noaa-2026-27.json, which holds the same for the
West Coast stations.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from tidehours import kingtides  # noqa: E402

OUT = ROOT / "tests" / "fixtures" / "king-tides-noaa-2026-27-east.json"
API = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"
UA = "tidehours-web test fixture (https://github.com/ChelseaKR/tidehours-web)"
DATUMS = ROOT / "src" / "tidehours" / "data" / "datums.json"


def get_json(url: str) -> Any:
    if not url.startswith("https://api.tidesandcurrents.noaa.gov/"):
        raise SystemExit(f"refusing to fetch {url}")
    for attempt in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})  # noqa: S310
            with urllib.request.urlopen(req, timeout=60) as res:  # noqa: S310
                return json.load(res)
        except Exception as err:
            if attempt == 3:
                raise SystemExit(f"{url}: {err}") from err
            time.sleep(2 * attempt)
    raise AssertionError("unreachable")


def main() -> int:
    first, last = kingtides.window()
    datums = json.loads(DATUMS.read_text(encoding="utf-8"))["datums"]
    query = {
        "product": "predictions",
        "interval": "hilo",
        "datum": "MLLW",
        "units": "english",
        "time_zone": "lst_ldt",
        "format": "json",
        "begin_date": first.replace("-", ""),
        "end_date": last.replace("-", ""),
    }
    stations = []
    for state, sid, place in kingtides.EAST_STATIONS:
        data = get_json(f"{API}?{urllib.parse.urlencode({**query, 'station': sid})}")
        rows = data.get("predictions")
        if not rows or len(rows) < 1000:
            raise SystemExit(f"{sid}: no year of predictions ({data.get('error')})")
        events = [(r["t"][:10], r["t"][11:16], float(r["v"]), r["type"]) for r in rows]
        series = kingtides.rank(events, first)
        if not series:
            raise SystemExit(f"{sid}: no series")
        mhhw = datums[sid]["mhhwAboveMllwFt"]
        stations.append(
            {
                "id": sid,
                "state": state,
                "place": place,
                "mhhwFt": mhhw,
                "datumEpoch": datums[sid]["epoch"],
                "series": [{"days": [{"date": d.date, "time": d.time, "ft": d.height} for d in run]} for run in series],
            }
        )
        time.sleep(0.5)
    OUT.write_text(
        json.dumps(
            {
                "generated": dt.date.today().isoformat(),
                "window": {"start": first, "end": last},
                "units": "feet",
                "datum": "MLLW",
                "timeZone": "Local standard or daylight time at each station",
                "ranking": "kingtides.STANDARD over NOAA's published highs and lows",
                "sources": {
                    "predictions": f"{API}?product=predictions&interval=hilo&datum=MLLW&units=english&time_zone=lst_ldt"
                },
                "stations": stations,
            },
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"{OUT.name}: {len(stations)} stations")
    return 0


if __name__ == "__main__":
    sys.exit(main())
