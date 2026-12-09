"""One place's highs and lows on each state page (docs/DECISIONS.md 0066):
the state's best-known NOAA reference station from copy/state_day.json,
shown as one dated line under the lead and named in the page's
description. Negative controls prove check_site's check_state_days fails a
state page whose line or description is out of step with the station
page."""

from __future__ import annotations

import dataclasses
import datetime as dt
import importlib.util
import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from tidehours import cli, site
from tidehours.catalog import load

NOW = "2026-11-29T11:20:00Z"
TAG = re.compile(r"<[^>]+>")


def _check_site() -> Any:
    spec = importlib.util.spec_from_file_location("check_site", Path(__file__).parent.parent / "scripts/check_site.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("state-day")
    assert cli.main(["--out", str(out), "--now", NOW, "--states", "CA,FL,NH"]) == 0
    return out


def read(root: Path, rel: str) -> str:
    return (root / rel / "index.html").read_text(encoding="utf-8")


def description(html: str) -> str:
    m = re.search(r'<meta name="description" content="([^"]*)">', html)
    assert m is not None
    return m.group(1).replace("&#39;", "'")


# The committed entries.


def test_every_entry_applies_to_a_reference_station_in_its_state() -> None:
    entries = site.state_day_entries()
    by_id = {s.id: s for s in load().stations}
    states = {st.code: st for st in site.group(load().stations)}
    assert "FL" not in entries  # no one place stands for both coasts
    assert len(entries) == len(states) - 2  # every state but Florida and "other"
    for code, entry in entries.items():
        assert set(entry) == {"id", "station", "name"}, code
        s = by_id[entry["id"]]
        assert s.state == code, code
        assert s.display_name == entry["station"], code
        assert entry["name"] in s.display_name, code
        assert site.indexable(s) and not s.is_subordinate, code


def test_an_entry_that_no_longer_applies_shows_nothing(tmp_path: Path) -> None:
    cat = load()
    nh = next(st for st in site.group(cat.stations) if st.code == "NH")
    ours = [s for r in nh.regions for s in r.stations]
    first = {k: v[0] for k, v in site.both_days(cat, ours, dt.datetime(2026, 11, 29, 11, 20, tzinfo=dt.UTC)).items()}
    good = {"NH": {"id": "8423898", "station": "Fort Point, NH", "name": "Fort Point"}}
    sd = site.state_day(nh, good, first)
    assert sd is not None and sd.name == "Fort Point"
    for bad in (
        {"id": "8423898", "station": "Fort Point, N.H.", "name": "Fort Point"},  # display name changed
        {"id": "8423898", "station": "Fort Point, NH", "name": "Portsmouth"},  # name not part of it
        {"id": "8418150", "station": "Portland, ME", "name": "Portland"},  # another state's station
    ):
        assert site.state_day(nh, {"NH": bad}, first) is None, bad
    assert site.state_day(nh, {}, first) is None
    f = tmp_path / "state_day.json"
    f.write_text(json.dumps({"about": "test", "states": good}), encoding="utf-8")
    assert site.state_day_entries(f) == good


# The words.


def test_description_tiers_and_fallback() -> None:
    cat = load()
    nh = next(st for st in site.group(cat.stations) if st.code == "NH")
    s = next(s for r in nh.regions for s in r.stations if s.id == "8423898")
    day = site.both_days(cat, [s], dt.datetime(2026, 11, 29, 11, 20, tzinfo=dt.UTC))[s.id][0]
    sd = site.StateDay(s, "Fort Point", day)
    assert site.day_times(day) == "high 2:24 AM, 2:35 PM; low 8:15 AM, 9:02 PM"
    assert site.state_description(nh, sd) == (
        "New Hampshire tides Nov 29 at Fort Point: high 2:24 AM, 2:35 PM; low 8:15 AM, 9:02 PM."
        " Tide times for 9 NOAA stations, by region."
    )
    before = (
        "Today's tide times at 9 NOAA tide stations in New Hampshire, by region:"
        " high and low tides and a tide curve for each."
    )
    assert site.state_description(nh, None) == before
    empty = dataclasses.replace(sd, day=dataclasses.replace(day, events=[]))
    assert site.state_description(nh, empty) == before  # absence never renders as a value
    assert site.day_times(empty.day) == "no high or low tide predicted"
    # A long name drops the station count, then falls back.
    long = dataclasses.replace(sd, name="X" * 50)
    assert site.state_description(nh, long).endswith("9:02 PM. Times for 9 stations.")
    assert site.state_description(nh, dataclasses.replace(sd, name="X" * 120)) == before


# The built pages.


def test_state_pages_show_the_line_and_description(built: Path) -> None:
    ca = read(built, "states/ca")
    assert description(ca) == (
        "California tides Nov 29 at San Francisco: high 4:03 AM, 2:32 PM; low 8:49 AM, 9:27 PM."
        " Tide times for 205 NOAA stations, by region."
    )
    line = re.search(r'<p class="state-day"[^>]*>(.*?)</p>', ca, re.S)
    assert line is not None
    assert " ".join(TAG.sub(" ", line.group(1)).split()) == (
        "High and low tides at San Francisco (Golden Gate) , Sunday, November 29, 2026 (Pacific Time) :"
        " High 4:03 AM, 2:32 PM Low 8:49 AM, 9:27 PM"
    )
    assert '<a href="/stations/9414290/">San Francisco (Golden Gate)</a>' in line.group(1)
    fl = read(built, "states/fl")
    assert 'class="state-day"' not in fl
    assert description(fl).startswith("Today's tide times at ")
    assert _check_site().check_state_days(built, load()) == []


CASES: dict[str, tuple[str, str, str, str]] = {
    "wrong-time": (
        "states/ca",
        "Low</span> 8:49 AM, 9:27 PM</span></span></p>",
        "Low</span> 8:49 AM, 9:72 PM</span></span></p>",
        "state-day times",
    ),
    "date": (
        "states/ca",
        'data-station="9414290" data-date="2026-11-29"',
        'data-station="9414290" data-date="2026-11-30"',
        "first day is not",
    ),
    "removed": ("states/ca", '<p class="state-day"', '<p class="state-gone"', "state-day lines []"),
    "other-station": ("states/ca", 'data-station="9414290"', 'data-station="9410170"', "state-day lines ['9410170']"),
    "description": (
        "states/ca",
        '<meta name="description" content="California tides Nov 29 at San Francisco: high 4:03 AM',
        '<meta name="description" content="California tides Nov 29 at San Francisco: high 4:30 AM',
        "description",
    ),
    "placeholder": (
        "states/ca",
        "Low</span> 8:49 AM, 9:27 PM</span></span></p>",
        "Low</span> None</span></span></p>",
        "contains 'None'",
    ),
}


@pytest.mark.parametrize("how", sorted(CASES))
def test_check_state_days_catches_a_bad_state_page(tmp_path: Path, built: Path, how: str) -> None:
    """Negative controls: check_state_days passes a copy of the build, then
    fails each sabotage of one state page."""
    check = _check_site()
    root = tmp_path / "site"
    shutil.copytree(built, root)
    cat = load()
    assert check.check_state_days(root, cat) == []
    rel, old, new, expect = CASES[how]
    page = root / rel / "index.html"
    html = page.read_text(encoding="utf-8")
    assert html.count(old) == 1, (how, old)
    page.write_text(html.replace(old, new), encoding="utf-8")
    assert page.read_text(encoding="utf-8") != html
    problems = check.check_state_days(root, cat)
    assert problems and any(expect in p for p in problems), problems


def test_check_state_days_catches_a_line_with_no_entry(tmp_path: Path, built: Path) -> None:
    check = _check_site()
    root = tmp_path / "site"
    shutil.copytree(built, root)
    page = root / "states/fl/index.html"
    html = page.read_text(encoding="utf-8")
    line = '<p class="state-day" data-station="8724580" data-date="2026-11-29">x</p>\n'
    page.write_text(html.replace("<h1>", line + "<h1>", 1), encoding="utf-8")
    assert page.read_text(encoding="utf-8") != html
    problems = check.check_state_days(root, load())
    assert problems == ["states/fl/: a state-day line with no entry that applies"], problems
