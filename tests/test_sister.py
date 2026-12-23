"""The station pages that link the same water's page on Lake Notice
(docs/DECISIONS.md 0088): which stations, the rule that the station's name
or NOAA region carries the water's name, the sentence, and the check."""

from __future__ import annotations

import dataclasses
import json
import shutil
from collections.abc import Mapping
from pathlib import Path

import pytest

from tidehours import cli, sister, site
from tidehours.catalog import Catalog, load

NOW = "2026-11-01T11:20:00Z"
MONTEREY = "stations/9413450/index.html"
SENTENCE = (
    '<p class="sister-link" data-sister="9413450">Also from the maker of Tide Hours: '
    '<a href="https://lakenotice.com/water/ca-monterey-monterey-bay/">'
    "Monterey Bay toxic algae advisories on Lake Notice</a>.</p>"
)


@pytest.fixture(scope="module")
def cat() -> Catalog:
    return load()


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("site")
    assert cli.main(["--out", str(out), "--now", NOW, "--states", "CA"]) == 0
    return out


def test_every_listed_station_carries_its_waters_name(cat: Catalog) -> None:
    links = sister.load()
    assert len(links.by_station) == 21
    for sid, link in links.by_station.items():
        s = cat.station(sid)
        assert s is not None and site.indexable(s), sid
        assert sister.for_station(links, s) == link, sid
        assert link.url.startswith("https://lakenotice.com/") and link.url.endswith("/") and "?" not in link.url
        assert link.text.startswith(link.water) and link.text.endswith(" on Lake Notice")
    hudson = links.by_station["8518934"]
    assert hudson.text == "Lower Hudson River algae bloom history on Lake Notice"
    assert hudson.url == "https://lakenotice.com/state/ny/lower-hudson-river/"
    # A station with no entry has no link.
    golden_gate = cat.station("9414290")
    assert golden_gate is not None and sister.for_station(links, golden_gate) is None


def test_an_entry_stops_when_the_name_no_longer_carries_the_water(cat: Catalog) -> None:
    links = sister.load()
    monterey, sausalito = cat.station("9413450"), cat.station("9414806")
    assert monterey is not None and sausalito is not None
    link = links.by_station["9413450"]
    # NOAA renames the station: the pin no longer holds.
    assert sister.for_station(links, dataclasses.replace(monterey, name="Monterey Harbor")) is None
    # Sausalito is on Richardson Bay, but neither its name nor its region says so.
    wrong = dataclasses.replace(link, station="9414806", pinned=sausalito.display_name, match="Richardson Bay")
    assert sister.for_station(sister.Links(links.before, links.after, {"9414806": wrong}), sausalito) is None
    # "Threemile Slough" is Lake Notice's "Three Mile Slough".
    slough = cat.station("9415236")
    assert slough is not None and sister.for_station(links, slough) == links.by_station["9415236"]


def _write(tmp_path: Path, change: Mapping[str, object], entry: Mapping[str, object] | None = None) -> Path:
    raw = json.loads(sister.LIST.read_text(encoding="utf-8"))
    raw.update(change)
    if entry is not None:
        raw["links"] = [{**raw["links"][0], **entry}, *raw["links"][1:]]
    path = tmp_path / "sister_links.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return path


def test_load_refuses_anything_but_a_plain_lake_notice_path(tmp_path: Path) -> None:
    assert sister.load(_write(tmp_path, {})) == sister.load()
    for entry in (
        {"path": "water/ca-monterey-monterey-bay/?utm_source=tidehours"},
        {"path": "https://example.com/"},
        {"path": "gear/"},
        {"kind": "best"},
        {"water": '<a href="x">Bay</a>'},
        {"station": "9410196"},  # listed twice
        {"price": "$5"},
    ):
        with pytest.raises(ValueError):
            sister.load(_write(tmp_path, {}, entry))
    for change in (
        {"before": "See https://example.com: "},
        {"extra": 1},
        {"text": {"advisories": "{water} advisories"}},
    ):
        with pytest.raises(ValueError):
            sister.load(_write(tmp_path, change))


def test_the_sentence_is_once_on_its_page_after_everything_for_sale(built: Path, cat: Catalog) -> None:
    text = (built / MONTEREY).read_text(encoding="utf-8")
    assert text.count(SENTENCE) == 1 and text.count("lakenotice.com") == 1
    at = text.index(SENTENCE)
    assert at < text.index('<section class="about-numbers"')
    for sold in ('class="booklet', 'class="calendar', 'class="custom-calendar', 'class="poster', 'class="rings'):
        assert text.rfind(sold) < at, sold
    assert "Predictions, not observations" in text or "not for navigation" in text
    # No other California page links there but the listed ones.
    listed = {f"stations/{sid}/index.html" for sid in sister.load().by_station}
    linking = {
        f.relative_to(built).as_posix() for f in built.rglob("*.html") if "lakenotice.com" in f.read_text("utf-8")
    }
    assert linking == {p for p in listed if (built / p).exists()} and len(linking) == 18
    assert sister.problems(built, cat) == []


def test_the_check_fails_on_a_missing_changed_or_stray_sentence(built: Path, cat: Catalog, tmp_path: Path) -> None:
    # Negative controls: each edit applies (asserted) and is reported.
    def broken(rel: str, old: str, new: str) -> list[str]:
        root = tmp_path / "site"
        shutil.rmtree(root, ignore_errors=True)
        shutil.copytree(built, root)
        text = (root / rel).read_text(encoding="utf-8")
        assert old in text
        (root / rel).write_text(text.replace(old, new, 1), encoding="utf-8")
        return sister.problems(root, cat)

    assert broken(MONTEREY, SENTENCE, "") == [
        f"{MONTEREY}: expected the Lake Notice sentence once, exactly as copy/sister_links.json gives it"
    ]
    assert len(broken(MONTEREY, "ca-monterey-monterey-bay/", "ca-monterey-monterey-bay/?ref=th")) == 1
    assert len(broken(MONTEREY, "advisories on Lake Notice", "advisories, the best on the web")) == 1
    stray = "stations/9414290/index.html"
    assert broken(stray, '<section class="about-numbers"', SENTENCE + '<section class="about-numbers"') == [
        f"{stray}: a Lake Notice link on a page that is not listed for one"
    ]
    assert len(broken("index.html", "</main>", '<a href="https://lakenotice.com/">Lake Notice</a></main>')) == 1
    # Moved below "What these numbers are": the sentence is cut, then the section's opening tag is put before it.
    root = tmp_path / "site"
    shutil.rmtree(root)
    shutil.copytree(built, root)
    text = (root / MONTEREY).read_text(encoding="utf-8")
    opening = '<section class="about-numbers"'
    assert text.index(SENTENCE) < text.index(opening)
    text = text.replace(SENTENCE, "").replace(opening, opening + ' data-x=""></section>' + SENTENCE + "<section", 1)
    (root / MONTEREY).write_text(text, encoding="utf-8")
    assert sister.problems(root, cat) == [
        f"{MONTEREY}: the Lake Notice sentence must come before 'What these numbers are'"
    ]
