"""Write src/tidehours/data/tideclock.json: how well a tide clock follows
each harmonic station's predicted high tides (docs/DECISIONS.md 0082).
No network: everything comes from the committed stations.json. About 35
seconds. Run by hand after stations.json changes, never in `make verify` or
the daily build; tests/test_tide_clock.py fails if the file was computed
from another stations.json. Then record the printed SHA-256 in docs/DATA.md.

    uv run python scripts/refresh_tide_clock.py
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys

from tidehours import catalog, tideclock


def main() -> int:
    cat = catalog.load()
    rows: dict[str, list[int]] = {}
    skipped: list[str] = []
    for s in cat.stations:
        if s.is_subordinate:
            continue
        m = tideclock.measure(cat.harmonic(s.id))
        if m is None:
            skipped.append(s.id)
            continue
        rows[s.id] = [m.clock_highs, m.within_30, m.within_60]
    body = {
        "schema": 1,
        "year": tideclock.YEAR,
        "cycleSeconds": tideclock.CYCLE,
        "computed": dt.datetime.now(dt.UTC).date().isoformat(),
        "stationsSha256": tideclock.stations_sha256(),
        "stations": dict(sorted(rows.items())),
    }
    text = json.dumps(body, indent=None, separators=(",", ":")) + "\n"
    tideclock.FILE.write_text(text, encoding="utf-8")
    print(f"{len(rows)} stations measured, {len(skipped)} without a high in some month: {' '.join(skipped) or 'none'}")
    print(f"sha256 {hashlib.sha256(text.encode()).hexdigest()}  {tideclock.FILE.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
