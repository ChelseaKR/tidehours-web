"""A station page's link to the made-to-order tide calendar in the Tide
Hours shop on Etsy (docs/DECISIONS.md 0077, built as 0035 builds the town
calendar links): the committed file names the owner's one listing; an empty
listing id leaves no trace; with a listing, each station with harmonic
constants of its own carries one sentence with one plain link, and a
subordinate station's page carries none; a town with a calendar of its own
keeps that sentence and gets no second one; the sentence sits before the
poster sentence; it leaves when the calendar's year is over on the
station's own date; the privacy page says many station pages link to Etsy;
and with GA4 on, the page counts the click as shop_click. Negative controls
prove each check_site rule for the sentence can fail, each asserting its
sabotage changed the build.

The listing ids below are made up, except COMMITTED. They live only in
files a test writes to a temporary directory."""

from __future__ import annotations

import html as htmllib
import importlib.util
import json
import re
from pathlib import Path
from typing import Any

import pytest

from tidehours import calendars, catalog, cli, custom, posters

NOW = "2026-11-20T11:20:00Z"
STATE = "DC"  # one station with harmonic constants of its own, four subordinate
STATION = "8594900"  # Washington, Washington Channel
LISTING = "1234567893"
TITLE = "Custom Tide Calendar 2027"
URL = "https://www.etsy.com/listing/1234567893"
BEFORE = "A printable {year} tide calendar can be made to order for this station, in the Tide Hours shop on Etsy:"
SENTENCE = (
    "A printable 2027 tide calendar can be made to order for this station, in the Tide Hours shop on Etsy: "
    "Custom Tide Calendar 2027."
)
PAGE_BEFORE = "For a town that is not listed here, a printable {year} tide calendar can be made to order:"
PAGE_SENTENCE = "For a town that is not listed here, a printable 2027 tide calendar can be made to order: Custom Tide Calendar 2027."
LIST_PAGE = "tide-calendars/index.html"
CALENDAR_LISTING = "1234567890"
CALENDAR_TITLE = "2027 Tide Calendar: Washington"
POSTER_LISTING = "1234567891"
POSTER_TITLE = "2027 Tide Poster: Washington"
PAGE = f"stations/{STATION}/index.html"
# The committed file, as the owner's listing stood on 2026-12-16.
COMMITTED = Path(custom.__file__).parent / "copy" / "custom_calendar.json"
BLOCK = re.compile(r'<p class="custom-calendar"[^>]*>.*?</p>', re.S)
PAGE_BLOCK = re.compile(r'<p class="custom-calendar-page"[^>]*>.*?</p>', re.S)
CALENDAR = re.compile(r'<p class="calendar"[^>]*>.*?</p>', re.S)
POSTER = re.compile(r'<p class="poster"[^>]*>.*?</p>', re.S)
SHOP_SECTION = re.compile(r'<h2 id="shop">(.*?)</h2>\s*<p>(.*?)</p>', re.S)
SUFFIXES = (".html", ".xml", ".txt", ".json", ".css")
PRIVACY = (
    "Shop links",
    "Many station pages link to listings in the Tide Hours shop on Etsy. This site sends nothing to Etsy. The link "
    "takes you to Etsy, where Etsy's own privacy policy applies.",
)


def entry(**changes: Any) -> dict[str, Any]:
    return {
        "listing": LISTING,
        "year": 2027,
        "title": TITLE,
        "before": BEFORE,
        "after": ".",
        "pageBefore": PAGE_BEFORE,
        "pageAfter": ".",
    } | changes


def write(path: Path, value: Any) -> Path:
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def build(out: Path, custom_file: Path, *extra: str, now: str = NOW, states: str = STATE) -> Path:
    args = ["--out", str(out), "--now", now, "--states", states, "--custom-calendar", str(custom_file), *extra]
    assert cli.main(args) == 0
    return out


@pytest.fixture(scope="module")
def lists(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("lists")


@pytest.fixture(scope="module")
def off_file(lists: Path) -> Path:
    return write(lists / "off.json", entry(listing=""))


@pytest.fixture(scope="module")
def on_file(lists: Path) -> Path:
    return write(lists / "on.json", entry())


@pytest.fixture(scope="module")
def calendar_list(lists: Path) -> Path:
    entries = {STATION: {"listing": CALENDAR_LISTING, "year": 2027, "title": CALENDAR_TITLE}}
    return write(lists / "calendars.json", {"calendars": entries})


@pytest.fixture(scope="module")
def poster_list(lists: Path) -> Path:
    entries = {STATION: {"listing": POSTER_LISTING, "year": 2027, "title": POSTER_TITLE}}
    return write(lists / "posters.json", {"posters": entries})


@pytest.fixture(scope="module")
def off(tmp_path_factory: pytest.TempPathFactory, off_file: Path) -> Path:
    return build(tmp_path_factory.mktemp("off"), off_file)


@pytest.fixture(scope="module")
def on(tmp_path_factory: pytest.TempPathFactory, on_file: Path) -> Path:
    return build(tmp_path_factory.mktemp("on"), on_file)


@pytest.fixture(scope="module")
def check_site() -> Any:
    path = Path(__file__).resolve().parent.parent / "scripts" / "check_site.py"
    spec = importlib.util.spec_from_file_location("check_site_for_custom", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def both_kinds() -> tuple[list[str], list[str]]:
    """The test state's station ids: those with harmonic constants of their own, and
    the subordinate ones."""
    stations = [s for s in catalog.load().stations if s.state == STATE]
    return [s.id for s in stations if not s.is_subordinate], [s.id for s in stations if s.is_subordinate]


def read(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8")


def plain(html: str) -> str:
    return htmllib.unescape(re.sub(r"<[^>]+>", "", html)).strip()


def problems(
    check_site: Any,
    root: Path,
    custom_file: Path,
    calendar_file: Path | None = None,
    poster_file: Path | None = None,
) -> list[str]:
    """What check_site's main does for the Etsy links of a build with no
    gift list and no shop address."""
    empty = custom_file.with_name("none.json")
    want_calendars, undated = check_site.calendar_pages(
        root, calendars.load(calendar_file or write(empty, {"calendars": {}}))
    )
    want_posters, undated_posters = check_site.poster_pages(
        root, posters.load(poster_file or write(empty, {"posters": {}}))
    )
    want, undated_custom = check_site.custom_pages(root, catalog.load(), custom.load(custom_file), want_calendars)
    found: list[str] = undated + undated_posters + undated_custom
    html = sorted(root.rglob("*.html"))
    found += check_site.check_print_shop(root, html, "", want_calendars, want_posters, False, None, None, want)
    found += check_site.check_printables(
        root, html, catalog.load(), want_calendars, want_posters, next(iter(want.values()), None)
    )
    return found


def sabotaged(root: Path, tmp_path: Path, rel: str, old: str, new: str) -> Path:
    """A copy of a build with one page changed; fails if nothing changed."""
    import shutil

    copy = tmp_path / "copy"
    shutil.copytree(root, copy)
    before = read(copy, rel)
    after = before.replace(old, new)
    assert after != before, "the sabotage changed nothing"
    (copy / rel).write_text(after, encoding="utf-8")
    return copy


def test_the_committed_file_is_the_owners_listing() -> None:
    made = custom.load(COMMITTED)
    assert made is not None
    assert (made.listing, made.year, made.title) == ("4620608762", 2027, "Custom Tide Calendar 2027")
    assert made.url == "https://www.etsy.com/listing/4620608762"
    listed = {c.listing for c in calendars.load().values()} | {p.listing for p in posters.load().values()}
    assert made.listing not in listed


@pytest.mark.parametrize(
    "bad",
    [
        entry(listing="https://www.etsy.com/listing/1234567893"),
        entry(listing="1234567893?ref=x"),
        entry(year="2027"),
        entry(year=2028),
        entry(title="Best Custom Tide Calendar 2027"),
        entry(before="The best calendar:"),
        entry(before="See https://example.com:"),
        entry(before="<b>A calendar</b>:"),
        entry(before=" "),
        entry(pageBefore=" "),
        entry(pageBefore="The best calendar:"),
        entry() | {"price": "$16"},
        {"listing": LISTING},
    ],
)
def test_a_file_that_is_not_exactly_a_listing_and_a_sentence_is_refused(bad: Any, tmp_path: Path) -> None:
    path = write(tmp_path / "bad.json", bad)
    with pytest.raises(ValueError):
        custom.load(path)
    with pytest.raises(SystemExit):
        cli.main(["--out", str(tmp_path / "site"), "--now", NOW, "--states", STATE, "--custom-calendar", str(path)])


def test_an_empty_listing_leaves_no_trace(off: Path, off_file: Path, check_site: Any) -> None:
    assert custom.load(off_file) is None
    for f in sorted(off.rglob("*")):
        if f.is_file() and f.suffix in SUFFIXES:
            body = f.read_text(encoding="utf-8").lower()
            assert "etsy" not in body and "custom-calendar" not in body, f
    assert problems(check_site, off, off_file) == []


def test_one_sentence_on_each_harmonic_station_and_none_on_a_subordinate(
    on: Path, on_file: Path, check_site: Any
) -> None:
    harmonic, subordinate = both_kinds()
    assert STATION in harmonic and subordinate
    for sid in harmonic:
        blocks = BLOCK.findall(read(on, f"stations/{sid}/index.html"))
        assert len(blocks) == 1, sid
        assert plain(blocks[0]) == SENTENCE
        assert re.findall(r"<a\b[^>]*>", blocks[0]) == [f'<a href="{URL}" rel="noopener">']
    for sid in subordinate:
        text = read(on, f"stations/{sid}/index.html")
        assert not BLOCK.search(text) and "etsy" not in text.lower(), sid
    assert problems(check_site, on, on_file) == []


def test_only_station_pages_and_the_privacy_and_terms_pages_change(on: Path, off: Path) -> None:
    harmonic, _ = both_kinds()
    # The terms page names Etsy among the trademarks while any page links to
    # it (0029), and lastmod.json records the pages that changed.
    allowed = {f"stations/{sid}/index.html" for sid in harmonic}
    allowed |= {"privacy/index.html", "terms/index.html", "lastmod.json"}
    assert "Etsy" in read(on, "terms/index.html") and "Etsy" not in read(off, "terms/index.html")
    names = {f.relative_to(root).as_posix() for root in (on, off) for f in root.rglob("*") if f.is_file()}
    changed = {
        n
        for n in names
        if not ((on / n).is_file() and (off / n).is_file() and (on / n).read_bytes() == (off / n).read_bytes())
    }
    assert changed == allowed
    for name in ("sitemap.xml", "robots.txt", "llms.txt"):
        assert "etsy" not in read(on, name).lower()
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', read(on, PAGE), re.S):
        assert "etsy" not in block.lower()


def test_the_privacy_page_says_many_station_pages(on: Path, off: Path) -> None:
    section = [
        (htmllib.unescape(h), htmllib.unescape(p)) for h, p in SHOP_SECTION.findall(read(on, "privacy/index.html"))
    ]
    assert section == [PRIVACY]
    assert not SHOP_SECTION.search(read(off, "privacy/index.html"))


def test_a_town_with_its_own_calendar_keeps_that_and_gets_no_second(
    tmp_path: Path, on_file: Path, calendar_list: Path, check_site: Any
) -> None:
    root = build(tmp_path / "site", on_file, "--calendars", str(calendar_list))
    text = read(root, PAGE)
    assert len(CALENDAR.findall(text)) == 1 and not BLOCK.search(text)
    assert problems(check_site, root, on_file, calendar_list) == []


def test_before_the_poster_sentence(tmp_path: Path, on_file: Path, poster_list: Path, check_site: Any) -> None:
    root = build(tmp_path / "site", on_file, "--posters", str(poster_list))
    text = read(root, PAGE)
    made, poster = BLOCK.search(text), POSTER.search(text)
    assert made is not None and poster is not None and made.start() < poster.start()
    assert problems(check_site, root, on_file, poster_file=poster_list) == []


def test_the_link_leaves_when_the_year_is_over(tmp_path: Path, on_file: Path, check_site: Any) -> None:
    # Washington is five hours behind UTC in winter: at 04:59Z on January 1
    # the page's first day is still in 2027, and a minute later it is 2028.
    last = build(tmp_path / "last", on_file, now="2028-01-01T04:59:00Z")
    assert len(BLOCK.findall(read(last, PAGE))) == 1
    over = build(tmp_path / "over", on_file, now="2028-01-01T05:00:00Z")
    for f in over.rglob("*.html"):
        assert "etsy" not in f.read_text(encoding="utf-8").lower(), f
    assert problems(check_site, over, on_file) == []


def test_the_click_is_counted_only_where_the_link_is(tmp_path: Path, on_file: Path) -> None:
    root = build(tmp_path / "site", on_file, "--ga4-id", "G-TEST12345")
    _, subordinate = both_kinds()
    assert '"shop_click"' in read(root, PAGE)
    assert '"shop_click"' not in read(root, f"stations/{subordinate[0]}/index.html")


@pytest.mark.parametrize(
    ("old", "new", "expect"),
    [
        (URL, URL + "?ref=shop", "is not the made-to-order calendar's address"),
        ('rel="noopener">Custom', 'rel="nofollow">Custom', "rel is"),
        ("can be made to order", "is the best made to order", "sentence reads"),
        (f'<a href="{URL}" rel="noopener">', f'<a href="{URL}" rel="noopener" data-ga-event="x">', "click event"),
    ],
)
def test_check_site_catches_a_changed_sentence(
    on: Path, on_file: Path, tmp_path: Path, check_site: Any, old: str, new: str, expect: str
) -> None:
    broken = sabotaged(on, tmp_path, PAGE, old, new)
    assert any(expect in p for p in problems(check_site, broken, on_file))


def test_check_site_catches_a_missing_a_doubled_and_a_stray_sentence(
    on: Path, on_file: Path, tmp_path: Path, check_site: Any
) -> None:
    sentence = BLOCK.findall(read(on, PAGE))[0]
    missing = sabotaged(on, tmp_path / "a", PAGE, sentence, "")
    assert any("0 made-to-order calendar links" in p for p in problems(check_site, missing, on_file))
    doubled = sabotaged(on, tmp_path / "b", PAGE, sentence, sentence + "\n" + sentence)
    assert any("2 made-to-order calendar links" in p for p in problems(check_site, doubled, on_file))
    _, subordinate = both_kinds()
    other = f"stations/{subordinate[0]}/index.html"
    stray = sabotaged(on, tmp_path / "c", other, '<section class="upsell"', sentence + '\n<section class="upsell"')
    assert any(other in p and "due none" in p for p in problems(check_site, stray, on_file))


def test_check_site_catches_a_sentence_left_up_after_its_year(
    on: Path, on_file: Path, tmp_path: Path, check_site: Any
) -> None:
    late = write(tmp_path / "late.json", entry(year=2025, title="Custom Tide Calendar 2025"))
    assert any("due none" in p for p in problems(check_site, on, late))


def test_check_site_catches_a_sentence_beside_the_towns_own_calendar(
    tmp_path: Path, on_file: Path, calendar_list: Path, on: Path, check_site: Any
) -> None:
    root = build(tmp_path / "site", on_file, "--calendars", str(calendar_list))
    sentence = BLOCK.findall(read(on, PAGE))[0]
    town = CALENDAR.findall(read(root, PAGE))[0]
    broken = sabotaged(root, tmp_path, PAGE, town, town + "\n" + sentence)
    assert any("due none" in p for p in problems(check_site, broken, on_file, calendar_list))


@pytest.fixture(scope="module")
def with_list_page(tmp_path_factory: pytest.TempPathFactory, on_file: Path, calendar_list: Path) -> Path:
    """Washington has a town calendar, so the tide calendars page is built;
    Guam's two stations carry the made-to-order sentence."""
    return build(tmp_path_factory.mktemp("page"), on_file, "--calendars", str(calendar_list), states="DC,GU")


def test_the_tide_calendars_page_carries_its_own_sentence(
    with_list_page: Path, on_file: Path, calendar_list: Path, check_site: Any
) -> None:
    text = read(with_list_page, LIST_PAGE)
    blocks = PAGE_BLOCK.findall(text)
    assert len(blocks) == 1 and plain(blocks[0]) == PAGE_SENTENCE
    assert re.findall(r"<a\b[^>]*>", blocks[0]) == [f'<a href="{URL}" rel="noopener">']
    assert text.index(blocks[0]) < text.index("<section aria-labelledby=")
    assert problems(check_site, with_list_page, on_file, calendar_list) == []


def test_the_tide_calendars_page_has_no_sentence_with_the_link_off(
    tmp_path: Path, off_file: Path, calendar_list: Path, check_site: Any
) -> None:
    root = build(tmp_path / "site", off_file, "--calendars", str(calendar_list), states="DC,GU")
    assert not PAGE_BLOCK.search(read(root, LIST_PAGE))
    assert problems(check_site, root, off_file, calendar_list) == []


@pytest.mark.parametrize(
    ("old", "new", "expect"),
    [
        (URL, URL + "?ref=shop", "link is not exactly"),
        ("can be made to order", "is the best made to order", "sentence reads"),
    ],
)
def test_check_site_catches_a_changed_page_sentence(
    with_list_page: Path,
    on_file: Path,
    calendar_list: Path,
    tmp_path: Path,
    check_site: Any,
    old: str,
    new: str,
    expect: str,
) -> None:
    broken = sabotaged(with_list_page, tmp_path, LIST_PAGE, old, new)
    assert any(LIST_PAGE in p and expect in p for p in problems(check_site, broken, on_file, calendar_list))


def test_check_site_catches_a_missing_doubled_or_stray_page_sentence(
    with_list_page: Path, on_file: Path, off_file: Path, calendar_list: Path, tmp_path: Path, check_site: Any
) -> None:
    sentence = PAGE_BLOCK.findall(read(with_list_page, LIST_PAGE))[0]
    missing = sabotaged(with_list_page, tmp_path / "a", LIST_PAGE, sentence, "")
    assert any("0 made-to-order calendar links" in p for p in problems(check_site, missing, on_file, calendar_list))
    doubled = sabotaged(with_list_page, tmp_path / "b", LIST_PAGE, sentence, sentence + "\n" + sentence)
    assert any("2 made-to-order calendar links" in p for p in problems(check_site, doubled, on_file, calendar_list))
    # Read with the link off, the same build's page sentence is due none.
    assert any(
        LIST_PAGE in p and "due none" in p for p in problems(check_site, with_list_page, off_file, calendar_list)
    )
