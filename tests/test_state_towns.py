"""Searched-for places on state pages (docs/DECISIONS.md 0089): a short list
near the top of a state page linking the station pages of places people
search for on it, from copy/state_towns.json. Each link's text is a part of
its station's own NOAA name. Negative controls prove check_site's
check_state_towns fails a state page whose list is out of step."""

from __future__ import annotations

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


def _check_site() -> Any:
    spec = importlib.util.spec_from_file_location("check_site", Path(__file__).parent.parent / "scripts/check_site.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("state-towns")
    assert cli.main(["--out", str(out), "--now", NOW, "--states", "CT,NC,SC"]) == 0
    return out


def read(root: Path, rel: str) -> str:
    return (root / rel / "index.html").read_text(encoding="utf-8")


# The committed entries.


def test_every_entry_applies_and_names_only_what_its_station_carries() -> None:
    entries = site.state_towns_entries()
    by_id = {s.id: s for s in load().stations}
    assert entries
    for code, places in entries.items():
        assert places, code
        names = [e["name"] for e in places]
        assert names == sorted(names, key=str.lower), code  # easy to scan
        assert len({e["id"] for e in places}) == len(places), code
        for e in places:
            assert set(e) == {"id", "station", "name", "query"}, (code, e)
            s = by_id[e["id"]]
            assert s.state == code, e
            assert s.display_name == e["station"], e
            # Never a place the station's own name does not carry.
            assert e["name"] in s.display_name, e
            assert site.indexable(s), e
            assert e["query"].strip(), e


def test_an_entry_that_no_longer_applies_is_left_out(tmp_path: Path) -> None:
    cat = load()
    ct = next(st for st in site.group(cat.stations) if st.code == "CT")
    good = {"id": "8463701", "station": "Clinton Harbor, CT", "name": "Clinton Harbor", "query": "q"}
    got = site.state_towns(ct, {"CT": [good]})
    assert [(s.id, name) for s, name in got] == [("8463701", "Clinton Harbor")]
    for bad in (
        {**good, "station": "Clinton Harbor, Conn."},  # display name changed
        {**good, "name": "Old Saybrook"},  # not a part of the station's name
        {"id": "8418150", "station": "Portland, ME", "name": "Portland", "query": "q"},  # another state's
    ):
        assert site.state_towns(ct, {"CT": [bad]}) == [], bad
    assert site.state_towns(ct, {}) == []
    f = tmp_path / "state_towns.json"
    f.write_text(json.dumps({"about": "test", "states": {"CT": [good]}}), encoding="utf-8")
    assert site.state_towns_entries(f) == {"CT": [good]}


# The built pages.


def test_state_pages_link_their_searched_places(built: Path) -> None:
    ct = read(built, "states/ct")
    section = re.search(r'<section class="towns" aria-labelledby="towns">(.*?)</section>', ct, re.S)
    assert section is not None
    assert '<h2 id="towns">Often-searched places</h2>' in section.group(1)
    links = re.findall(r'<a href="/stations/(\d+)/">([^<]+)</a>', section.group(1))
    assert links == [(e["id"], e["name"]) for e in site.state_towns_entries()["CT"]]
    # Near the top: before the first region's list.
    assert ct.index('class="towns"') < ct.index('<ul class="stations">')
    # The page keeps its notices.
    assert "Not for navigation" in ct or "not for navigation" in ct
    assert "NOAA" in ct
    # A state with no entry shows no list, and no empty heading.
    sc = read(built, "states/sc")
    assert 'class="towns"' not in sc and "Often-searched" not in sc
    assert _check_site().check_state_towns(built, load()) == []


# Each old string is unique to the list: the region lists link the same pages.
PAIR = '<li><a href="/stations/8465233/">Branford</a></li><li><a href="/stations/8463701/">Clinton Harbor</a>'
CASES: dict[str, tuple[str, str, str, str]] = {
    "renamed": ("states/ct", PAIR, PAIR.replace(">Clinton Harbor<", ">Clinton<"), "searched places"),
    "other-station": ("states/ct", PAIR, PAIR.replace("8463701", "8467150"), "searched places"),
    "removed": ("states/ct", '<section class="towns"', '<section class="gone"', "0 searched-places lists"),
    "unbuilt": (
        "states/nc",
        '<ul class="towns"><li><a href="/stations/8651370/">',
        '<ul class="towns"><li><a href="/stations/9999999/">',
        "was not built",
    ),
}


@pytest.mark.parametrize("how", sorted(CASES))
def test_check_state_towns_catches_a_bad_state_page(tmp_path: Path, built: Path, how: str) -> None:
    """Negative controls: check_state_towns passes a copy of the build, then
    fails each sabotage of one state page."""
    check = _check_site()
    root = tmp_path / "site"
    shutil.copytree(built, root)
    cat = load()
    assert check.check_state_towns(root, cat) == []
    rel, old, new, expect = CASES[how]
    page = root / rel / "index.html"
    html = page.read_text(encoding="utf-8")
    assert html.count(old) == 1, (how, old)
    page.write_text(html.replace(old, new), encoding="utf-8")
    assert page.read_text(encoding="utf-8") != html
    problems = check.check_state_towns(root, cat)
    assert problems and any(expect in p for p in problems), problems


def test_check_state_towns_catches_a_list_with_no_entry(tmp_path: Path, built: Path) -> None:
    check = _check_site()
    root = tmp_path / "site"
    shutil.copytree(built, root)
    page = root / "states/sc/index.html"
    html = page.read_text(encoding="utf-8")
    block = '<section class="towns" aria-labelledby="towns"><ul class="towns"></ul></section>\n'
    page.write_text(html.replace("<h1>", block + "<h1>", 1), encoding="utf-8")
    assert page.read_text(encoding="utf-8") != html
    problems = check.check_state_towns(root, load())
    assert problems == ["states/sc/: a searched-places list with no entry that applies"], problems
