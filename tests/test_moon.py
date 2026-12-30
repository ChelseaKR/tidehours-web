"""The moon calendar page, moon-calendar/ (docs/DECISIONS.md 0069).

The phases are sky.py's, checked here against the U.S. Naval Observatory's
2027 moon phases (tests/fixtures/usno-moon-phases-2027.json, the answer of
https://aa.usno.navy.mil/api/moon/phases/year?year=2027, fetched by hand on
2026-11-14; SHA-256 cd7746fc...c560). USNO is a test oracle only: the site
shows its own computed dates, never USNO's values. The eclipse list is
NASA's, committed in copy/moon_page.json, and checked against sky.py's own
moon (moon.eclipse_problems), with negative controls that move, drop or
mislabel an eclipse. The page is checked word for word, and check_site's
check_moon is shown to fail each sabotage of a built page.
"""

from __future__ import annotations

import datetime as dt
import html as htmllib
import importlib.util
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from tidehours import cli, gifts, moon, site

FIXTURE = Path(__file__).parent / "fixtures" / "usno-moon-phases-2027.json"
COMMITTED = Path(gifts.__file__).parent / "copy" / "gifts.json"
NOW = "2026-11-29T11:20:00Z"
PAGE = "moon-calendar/index.html"
KINDS = {"New Moon": moon.NEW, "First Quarter": moon.FIRST, "Full Moon": moon.FULL, "Last Quarter": moon.LAST}
TAG = re.compile(r"<[^>]+>")

FULL_ROWS = [
    ("Wolf Moon", "January 22", "The closest full moon of 2027, often called a supermoon"),
    ("Snow Moon", "February 20", "A penumbral eclipse of the moon"),
    ("Worm Moon", "March 22", ""),
    ("Pink Moon", "April 20", ""),
    ("Flower Moon", "May 20", ""),
    ("Strawberry Moon", "June 18", ""),
    ("Buck Moon", "July 18", "A penumbral eclipse of the moon"),
    ("Sturgeon Moon", "August 17 (August 16 in Alaska and Hawaii)", "A penumbral eclipse of the moon"),
    ("Harvest Moon", "September 15", ""),
    ("Hunter's Moon", "October 15", ""),
    ("Beaver Moon", "November 13", ""),
    ("Cold Moon", "December 13", ""),
]
ECLIPSE_ROWS = [
    ("February 6", "Annular eclipse of the sun"),
    ("February 20", "Penumbral eclipse of the moon"),
    ("July 18", "Penumbral eclipse of the moon"),
    ("August 2", "Total eclipse of the sun"),
    ("August 17 (August 16 in Alaska and Hawaii)", "Penumbral eclipse of the moon"),
]
# The sentence on the sun's two eclipses is true of 2027 only; a new year needs its own.
ECLIPSE_TEXT = (
    "A penumbral eclipse of the moon is a faint shading that is easy to miss. Neither eclipse of the sun can be "
    "seen from the lower 48 states, except for a possible sliver of the August 2 one at sunrise in far eastern "
    "Maine. Eclipse dates are from NASA's eclipse tables by Fred Espenak."
)
# The moon posters and calendars of the committed gift list, printed first.
SHOP_LINKS = [
    ("https://www.etsy.com/listing/4623323737", "Moon Phase Calendar 2027 Poster: US Time Zones"),
    ("https://www.etsy.com/listing/4627403342", "Moon Phase Calendar 2027 Poster: Spiral"),
    ("https://www.etsy.com/listing/4632353130", "Moon Phase Calendar 2027 Framed Poster: Spiral"),
    ("https://www.etsy.com/listing/4632373313", "Moon Phase Calendar 2027 Canvas: Spiral"),
    ("https://www.etsy.com/listing/4632379653", "Moon Phase Calendar 2027 Blanket: Spiral"),
    ("https://www.etsy.com/listing/4632382751", "Moon Phase Calendar 2027 Puzzle: Spiral"),
    ("https://www.etsy.com/listing/4628633328", "Moon Phase Wall Calendar 2027: US Time Zones"),
    ("https://www.etsy.com/listing/4616888829", "2027 Moon Phase Poster: US Time Zones"),
    ("https://www.etsy.com/listing/4616911593", "2027 Moon Phase Calendar: US Time Zones"),
    ("https://www.etsy.com/listing/4616923752", "2027 Moon Phase Poster: Southern Hemisphere"),
    ("https://www.etsy.com/listing/4628375641", "2027 Moon Phase Poster: Full Moon Names"),
    ("https://www.etsy.com/listing/4628376323", "2027 Moon Phase Calendar: Desk Cards"),
    ("https://www.etsy.com/listing/4628387650", "2027 Moon Phase Calendar: Planner Inserts"),
    ("https://www.etsy.com/listing/4628649572", "2027 Moon Phase Calendar: Gardening by the Moon"),
    ("https://www.etsy.com/listing/4628666484", "2027 Moon Phase Calendar: Ramadan"),
]


def usno() -> list[tuple[int, dt.datetime]]:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    out = []
    for p in data["phasedata"]:
        hour, minute = (int(x) for x in p["time"].split(":"))
        when = dt.datetime(p["year"], p["month"], p["day"], hour, minute, tzinfo=dt.UTC)
        out.append((KINDS[p["phase"]], when))
    return out


def test_every_phase_is_within_two_minutes_of_usno() -> None:
    ours = moon.phases(2027)
    theirs = usno()
    assert len(ours) == len(theirs) == 49
    for p, (kind, when) in zip(ours, theirs, strict=True):
        assert p.kind == kind, when
        assert abs(p.at - when.timestamp()) <= 120, (when, dt.datetime.fromtimestamp(p.at, dt.UTC))


def test_every_date_is_usno_s_in_all_six_zones() -> None:
    for p, (_, when) in zip(moon.phases(2027), usno(), strict=True):
        assert p.dates == tuple(when.astimezone(ZoneInfo(tz)).date() for _, tz in moon.ZONES), when


def test_the_full_moons_word_for_word() -> None:
    block = moon.block([])
    assert block["full"]["rows"] == FULL_ROWS
    assert block["eclipses"]["rows"] == ECLIPSE_ROWS
    assert block["phases"]["rows"][7] == moon.MonthRow(
        "August",
        ("2, 31", "9 (8 in Central, Mountain, Pacific, Alaska and Hawaii)", "17 (16 in Alaska and Hawaii)", "24"),
    )
    assert block["phases"]["rows"][1].cells[3] == "28 (27 in Central, Mountain, Pacific, Alaska and Hawaii)"
    assert [r.month for r in block["phases"]["rows"]] == list(moon.MONTHS)


def test_the_eclipse_text_is_word_for_word_and_for_2027_only() -> None:
    block = moon.block([])
    assert (block["year"], block["eclipses"]["text"]) == (2027, ECLIPSE_TEXT)
    # The build stops for any other year, because the eclipses listed are 2027's.
    for year in (2026, 2028):
        with pytest.raises(ValueError, match="moon within an hour"):
            moon.block([], year)


def test_the_closest_full_moon_is_january_22_by_a_wide_margin() -> None:
    fulls = sorted((moon._ecliptic(p.at)[1], p.dates[0]) for p in moon.phases(2027) if p.kind == moon.FULL)
    assert fulls[0][1] == dt.date(2027, 1, 22)
    # sky.py's shortened series is good to a few hundred km; the next closest
    # full moon (February 20) is over 5,000 km farther.
    assert fulls[1][0] - fulls[0][0] > 5_000


def test_the_harvest_moon_is_september_s_in_2027() -> None:
    assert dt.datetime.fromtimestamp(moon.equinox(2027), dt.UTC).date() == dt.date(2027, 9, 23)


def test_a_year_the_names_do_not_fit_stops_the_build(monkeypatch: pytest.MonkeyPatch) -> None:
    # 2026 has two full moons in May.
    with pytest.raises(ValueError, match="one full moon a month"):
        moon.full_moons(2026)
    # An equinox in October would make October's full moon the Harvest Moon.
    october = dt.datetime(2027, 10, 15, tzinfo=dt.UTC).timestamp()
    monkeypatch.setattr(moon, "equinox", lambda year: october)
    with pytest.raises(ValueError, match="Harvest Moon is not in September"):
        moon.full_moons(2027)


def test_the_committed_eclipses_agree_with_the_computed_moon() -> None:
    assert moon.eclipse_problems(2027) == []


def with_eclipses(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, edit: Callable[[list[dict[str, str]]], object]
) -> None:
    copy = json.loads(moon.COPY.read_text(encoding="utf-8"))
    edit(copy["eclipseList"])
    path = tmp_path / "moon_page.json"
    path.write_text(json.dumps(copy), encoding="utf-8")
    monkeypatch.setattr(moon, "COPY", path)


SABOTAGE: dict[str, tuple[Callable[[list[dict[str, str]]], object], str]] = {
    "one left out": (lambda e: e.pop(2), "a full moon near a node"),
    "moved a month": (lambda e: e[1].update(greatest="2027-03-22T10:44Z"), "deg off the ecliptic"),
    "an hour from any full moon": (lambda e: e[4].update(greatest="2027-08-17T12:00Z"), "within an hour"),
    "annular called total": (lambda e: e[0].update(kind="total"), "not larger than the sun's"),
    "total called annular": (lambda e: e[3].update(kind="annular"), "not smaller than the sun's"),
    "a solar eclipse called lunar": (lambda e: e[0].update(kind="penumbral"), "within an hour"),
}


@pytest.mark.parametrize("name", list(SABOTAGE))
def test_a_wrong_eclipse_list_is_caught(name: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    edit, words = SABOTAGE[name]
    with_eclipses(monkeypatch, tmp_path, edit)
    found = moon.eclipse_problems(2027)
    assert any(words in p for p in found), found
    with pytest.raises(ValueError, match="moon: "):
        moon.block([])


def test_date_text() -> None:
    d = dt.date
    assert moon.date_text((d(2027, 1, 22),) * 6) == "January 22"
    many = (d(2027, 2, 28), d(2027, 2, 27), d(2027, 2, 27), d(2027, 2, 27), d(2027, 2, 27), d(2027, 2, 27))
    assert moon.date_text(many, day_only=True) == "28 (27 in Central, Mountain, Pacific, Alaska and Hawaii)"
    across = (d(2027, 3, 1), d(2027, 3, 1), d(2027, 3, 1), d(2027, 2, 28), d(2027, 2, 28), d(2027, 2, 28))
    assert moon.date_text(across, day_only=True) == "1 (February 28 in Pacific, Alaska and Hawaii)"


def test_title_and_description_fit() -> None:
    block = moon.block([])
    assert block["title"] == "Moon calendar 2027: full moon names and phases"
    assert len(block["title"] + " | Tide Hours") <= site.TITLE_MAX
    assert block["description"] == (
        "2027 full moon dates and names, Wolf Moon (January 22) to Cold Moon (December 13), every moon "
        "phase and the five eclipses, in Eastern to Pacific Time."
    )
    assert len(block["description"]) <= site.DESCRIPTION_MAX


# The built page


@pytest.fixture(scope="module")
def check_site() -> Any:
    path = Path(__file__).resolve().parent.parent / "scripts" / "check_site.py"
    spec = importlib.util.spec_from_file_location("check_site_for_moon", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build(out: Path, *extra: str) -> Path:
    assert cli.main(["--out", str(out), "--now", NOW, "--states", "HI", *extra]) == 0
    return out


@pytest.fixture(scope="module")
def published(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build(tmp_path_factory.mktemp("moon"), "--gifts", str(COMMITTED))


def moon_problems(check: Any, root: Path, gifts_file: Path = COMMITTED, gift_etsy: bool = True) -> list[str]:
    from tidehours.catalog import load

    shown = check.moon_gifts(root, load(), gifts.load(gifts_file))
    html = sorted(root.rglob("*.html"))
    found: list[str] = check.check_moon(root, html, shown)
    found += check.check_print_shop(root, html, "", None, None, gift_etsy)
    return found


def main_text(root: Path) -> str:
    text = (root / PAGE).read_text(encoding="utf-8")
    return text[text.find("<main") : text.find("</main>")]


def test_the_published_page(published: Path, check_site: Any) -> None:
    text = (published / PAGE).read_text(encoding="utf-8")
    assert "<title>Moon calendar 2027: full moon names and phases | Tide Hours</title>" in text
    assert "<h1>Moon calendar 2027: full moon names, moon phases and eclipses</h1>" in text
    assert '<h2 id="m-full">Full moon names and dates in 2027</h2>' in text
    assert '<h2 id="m-phases">Moon phases in 2027, month by month</h2>' in text
    assert "Where the date is different in Central, Mountain, Pacific, Alaska or Hawaii Time" in text
    assert f"<p>{ECLIPSE_TEXT}</p>" in htmllib.unescape(text)
    assert '<p><a href="/#states">Find a station page by state</a></p>' in text
    links = [
        (htmllib.unescape(h), htmllib.unescape(TAG.sub("", t)))
        for h, t in re.findall(r'<a href="(https://www\.etsy\.com/[^"]*)" rel="noopener">(.*?)</a>', text)
    ]
    assert links == SHOP_LINKS
    shop = main_text(published).split('<section aria-labelledby="m-shop" data-moon-shop>')
    assert len(shop) == 2 and "etsy" not in shop[0].lower()
    assert '<h2 id="m-shop">Moon posters and calendars from Tide Hours</h2>' in shop[1]
    assert moon_problems(check_site, published) == []


def test_the_page_is_in_the_sitemap_llms_txt_and_every_english_footer(published: Path) -> None:
    assert "<loc>https://tidehours.com/moon-calendar/</loc>" in (published / "sitemap.xml").read_text(encoding="utf-8")
    llms = (published / "llms.txt").read_text(encoding="utf-8")
    assert "[Moon calendar 2027](https://tidehours.com/moon-calendar/)" in llms and "etsy" not in llms.lower()
    for f in sorted(published.rglob("*.html")):
        text = f.read_text(encoding="utf-8")
        want = 1 if '<html lang="en">' in text else 0
        assert text.count('href="/moon-calendar/"') == want, f


def test_the_privacy_page_names_it(published: Path) -> None:
    privacy = (published / "privacy" / "index.html").read_text(encoding="utf-8").replace("&#39;", "'")
    assert (
        "<p>The tide gifts page and the moon calendar page link to listings in the Tide Hours shop on Etsy." in privacy
    )


def test_with_no_moon_gift_there_is_no_shop_section_and_no_etsy(tmp_path: Path, check_site: Any) -> None:
    root = build(tmp_path / "s")
    text = (root / PAGE).read_text(encoding="utf-8")
    assert "data-moon-shop" not in text and "etsy" not in text.lower()
    assert moon_problems(check_site, root, gifts.LIST, gift_etsy=False) == []


def test_the_page_carries_a_dataset_and_no_event(published: Path) -> None:
    text = (published / PAGE).read_text(encoding="utf-8")
    nodes = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)]
    assert [n["@type"] for n in nodes] == ["Dataset"]
    assert nodes[0]["temporalCoverage"] == "2027-01-01/2027-12-31"
    assert "etsy" not in json.dumps(nodes).lower()


def edit(rel: str, old: str, new: str) -> Callable[[Path], None]:
    def apply(root: Path) -> None:
        f = root / rel
        text = f.read_text(encoding="utf-8")
        assert old in text, (rel, old)
        f.write_text(text.replace(old, new, 1), encoding="utf-8")

    return apply


NOT_LISTED = "https://www.etsy.com/listing/1234567890"
PAGE_SABOTAGE: dict[str, Callable[[Path], None]] = {
    "a wrong full moon date": edit(PAGE, "<td>January 22</td>", "<td>January 21</td>"),
    "a wrong name": edit(PAGE, ">Worm Moon<", ">Crow Moon<"),
    "a phase date": edit(PAGE, "<td>2, 31</td>", "<td>2</td>"),
    "an eclipse left out": edit(PAGE, "<td>Annular eclipse of the sun</td>", "<td></td>"),
    "the supermoon note dropped": edit(PAGE, "The closest full moon of 2027, often called a supermoon", ""),
    "a title": edit(PAGE, "<title>Moon calendar 2027", "<title>Best moon calendar 2027"),
    "a gift left out": edit(PAGE, 'rel="noopener">2027 Moon Phase Calendar: Desk Cards</a>', 'rel="noopener"></a>'),
    "a listing not listed": edit(PAGE, "</main>", f'<p><a href="{NOT_LISTED}" rel="noopener">x</a></p></main>'),
    "an Etsy link outside the shop section": edit(
        PAGE, '<h2 id="m-full">', f'<p><a href="{SHOP_LINKS[0][0]}" rel="noopener">x</a></p><h2 id="m-full">'
    ),
    "a click event": edit(
        PAGE, f'href="{SHOP_LINKS[1][0]}" rel="noopener"', f'href="{SHOP_LINKS[1][0]}" rel="noopener" data-ga="x"'
    ),
    "a price": edit(PAGE, "Digital files that you print:", "Digital files that you print, $5:"),
    "no footer link": edit("index.html", ' · <a href="/moon-calendar/">Moon calendar 2027</a>', ""),
    "a footer link on the Spanish page": edit(
        "es/king-tides/index.html", "</footer>", '<a href="/moon-calendar/">Luna</a></footer>'
    ),
    "privacy leaves out the page": edit("privacy/index.html", " and the moon calendar page", ""),
}


@pytest.mark.parametrize("name", list(PAGE_SABOTAGE))
def test_check_moon_catches_a_broken_page(name: str, tmp_path: Path, published: Path, check_site: Any) -> None:
    import shutil

    root = tmp_path / "s"
    shutil.copytree(published, root)
    before = {f: f.read_bytes() for f in root.rglob("*.html")}
    PAGE_SABOTAGE[name](root)
    assert {f: f.read_bytes() for f in root.rglob("*.html")} != before, "the sabotage changed nothing"
    assert moon_problems(check_site, root) != []


def test_no_moon_page_is_caught(tmp_path: Path, published: Path, check_site: Any) -> None:
    import shutil

    root = tmp_path / "s"
    shutil.copytree(published, root)
    (root / PAGE).unlink()
    assert any("no moon calendar page" in p for p in moon_problems(check_site, root))
