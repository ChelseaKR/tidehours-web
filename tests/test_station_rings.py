"""A station page's link to its printable tide rings art print in the Tide
Hours shop on Etsy (docs/DECISIONS.md 0073, built as 0037 builds the poster
links): the prints are the tide rings entries of copy/gifts.json, the ten
of 2026-11-14, read from that one list; an empty list leaves no trace; one
listed print puts one plain link on that station's page and on the tide
gifts page; a draft (no `live`) is refused; the link leaves when the
print's year is over on the station's own date; it shows only on a page
the build has; the sentence sits after the poster sentence, or the
calendar sentence when there is no poster; and the privacy page names the
station pages that link to one. Negative controls prove each check_site
rule for the sentence can fail, each asserting its sabotage changed the
build.

The Guam listing ids below are made up. They live only in lists a test
writes to a temporary directory; the committed lists hold the real ones."""

from __future__ import annotations

import datetime as dt
import functools
import html as htmllib
import importlib.util
import json
import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from tidehours import calendars, catalog, cli, gifts, posters, printables, rings

NOW = "2026-11-20T11:20:00Z"
STATION = "1630000"  # Apra Harbor, Guam
OTHER_STATION = "1631428"
LISTING = "1234567892"
TITLE = "2027 Tide Rings: Apra Harbor"
URL = "https://www.etsy.com/listing/1234567892"
CALENDAR_LISTING = "1234567890"
CALENDAR_TITLE = "2027 Tide Calendar: Apra Harbor"
CALENDAR_URL = "https://www.etsy.com/listing/1234567890"
POSTER_LISTING = "1234567891"
POSTER_TITLE = "2027 Tide Poster: Apra Harbor"
POSTER_URL = "https://www.etsy.com/listing/1234567891"
PAGE = f"stations/{STATION}/index.html"
GIFTS_PAGE = "tide-gifts/index.html"
FOOTER = ' · <a href="/tide-gifts/">Tide gifts</a>'
SENTENCE = (
    "A printable 2027 tide rings art print for this station, the whole tide year drawn as rings with one ring for "
    "each lunar month, is in the Tide Hours shop on Etsy: 2027 Tide Rings: Apra Harbor."
)
SHOP = "https://www.etsy.com/shop/TideHours"
# The committed gift list. tests/conftest.py points gifts.load() at an empty
# list for the session, so the tests that mean the site as published name
# this one, as tests/test_gifts.py does.
GIFTS_LIST = Path(gifts.__file__).parent / "copy" / "gifts.json"
# The tide rings entries of the committed gift list, as the owner listed
# them on 2026-11-14: station id -> (listing id, title).
COMMITTED = {
    "8413320": ("4617246732", "2027 Tide Rings: Bar Harbor"),
    "9413450": ("4617240419", "2027 Tide Rings: Monterey"),
    "9414290": ("4617280124", "2027 Tide Rings: San Francisco"),
    "9414131": ("4617279303", "2027 Tide Rings: Half Moon Bay"),
    "8419317": ("4617388180", "2027 Tide Rings: Ogunquit"),
    "8536110": ("4617381055", "2027 Tide Rings: Cape May"),
    "8661070": ("4617393736", "2027 Tide Rings: Myrtle Beach"),
    "8670870": ("4617387277", "2027 Tide Rings: Tybee Island"),
    "9435380": ("4617389139", "2027 Tide Rings: Newport"),
    "9440581": ("4617391319", "2027 Tide Rings: Long Beach"),
}
ETSY_A = re.compile(r'<a\b[^>]*href="(https?://[^"]*etsy\.[^"]*)"[^>]*>', re.I)
BLOCK = re.compile(r'<p class="rings"[^>]*>.*?</p>', re.S)
CALENDAR = re.compile(r'<p class="calendar"[^>]*>.*?</p>', re.S)
POSTER = re.compile(r'<p class="poster"[^>]*>.*?</p>', re.S)
SUFFIXES = (".html", ".xml", ".txt", ".json", ".css")
# The words and signs test_print_shop.py refuses (no claim, price or rating).
FORBIDDEN = re.compile(r"\b(best|top|only|first|cheap|deals?|rated|official)\b|[$%★]", re.I)
SHOP_SECTION = re.compile(r'<h2 id="shop">(.*?)</h2>\s*<p>(.*?)</p>', re.S)
PRIVACY_RINGS_ONLY = (
    "Shop links",
    "The tide gifts page and the station pages of towns with a printable tide rings art print link to listings in "
    "the Tide Hours shop on Etsy. This site sends nothing to Etsy. The link takes you to Etsy, where Etsy's own "
    "privacy policy applies.",
)
PRIVACY_EVERYTHING = (
    "Shop links",
    "The home, About and king tides pages, the tide calendars and posters page, the tide gifts page, and the station "
    "pages of towns with a printable calendar, poster or tide rings art print, link to the Tide Hours shop on Etsy. "
    "This site sends nothing to Etsy. The link takes you to Etsy, where Etsy's own privacy policy applies.",
)


def entry(**changes: Any) -> dict[str, Any]:
    return {
        "kind": "rings",
        "listing": LISTING,
        "year": 2027,
        "title": TITLE,
        "station": STATION,
        "live": "2026-11-14",
    } | changes


def write_list(path: Path, entries: Any, key: str = "gifts") -> Path:
    path.write_text(json.dumps({key: entries}), encoding="utf-8")
    return path


def build(out: Path, list_file: Path, *extra: str, now: str = NOW, states: str = "GU") -> Path:
    assert cli.main(["--out", str(out), "--now", now, "--states", states, "--gifts", str(list_file), *extra]) == 0
    return out


@pytest.fixture(scope="module")
def empty(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return write_list(tmp_path_factory.mktemp("lists") / "empty.json", [])


@pytest.fixture(scope="module")
def listed(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return write_list(tmp_path_factory.mktemp("lists") / "one.json", [entry()])


@pytest.fixture(scope="module")
def calendar_list(tmp_path_factory: pytest.TempPathFactory) -> Path:
    entries = {STATION: {"listing": CALENDAR_LISTING, "year": 2027, "title": CALENDAR_TITLE}}
    return write_list(tmp_path_factory.mktemp("lists") / "calendars.json", entries, "calendars")


@pytest.fixture(scope="module")
def poster_list(tmp_path_factory: pytest.TempPathFactory) -> Path:
    entries = {STATION: {"listing": POSTER_LISTING, "year": 2027, "title": POSTER_TITLE}}
    return write_list(tmp_path_factory.mktemp("lists") / "posters.json", entries, "posters")


@pytest.fixture(scope="module")
def off(tmp_path_factory: pytest.TempPathFactory, empty: Path) -> Path:
    return build(tmp_path_factory.mktemp("off"), empty)


@pytest.fixture(scope="module")
def on(tmp_path_factory: pytest.TempPathFactory, listed: Path) -> Path:
    """A tide rings link with no calendar or poster and the print shop off."""
    return build(tmp_path_factory.mktemp("on"), listed)


@pytest.fixture(scope="module")
def everything(tmp_path_factory: pytest.TempPathFactory, listed: Path, calendar_list: Path, poster_list: Path) -> Path:
    """A calendar, a poster and a tide rings print on one page, with the
    print shop on."""
    return build(
        tmp_path_factory.mktemp("everything"),
        listed,
        "--calendars",
        str(calendar_list),
        "--posters",
        str(poster_list),
        "--print-shop-url",
        SHOP,
    )


@pytest.fixture(scope="module")
def committed(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The committed lists, for Maine (Bar Harbor: a calendar, a poster and
    a tide rings print) and New Jersey (Cape May: a calendar and a tide
    rings print)."""
    out = tmp_path_factory.mktemp("committed")
    assert cli.main(["--out", str(out), "--now", NOW, "--states", "ME,NJ", "--gifts", str(GIFTS_LIST)]) == 0
    return out


@pytest.fixture(scope="module")
def check_site() -> Any:
    path = Path(__file__).resolve().parent.parent / "scripts" / "check_site.py"
    spec = importlib.util.spec_from_file_location("check_site_for_rings", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def the_catalog() -> catalog.Catalog:
    return catalog.load()


def read(root: Path, rel: str) -> str:
    return (root / rel / "index.html").read_text(encoding="utf-8")


def plain(html: str) -> str:
    """A sentence's words as they read, tags dropped in place."""
    return htmllib.unescape(re.sub(r"<[^>]+>", "", html)).strip()


def pages(root: Path) -> list[Path]:
    return sorted(root.rglob("*.html"))


def traces(root: Path) -> list[str]:
    """Every file of a build that mentions Etsy, a tide rings link or the
    tide gifts page."""
    found = []
    for f in sorted(root.rglob("*")):
        if f.is_file() and f.suffix in SUFFIXES:
            body = f.read_text(encoding="utf-8").lower()
            if "etsy" in body or "data-rings" in body or "tide-gifts" in body:
                found.append(f.relative_to(root).as_posix())
    return found


def differing(a: Path, b: Path, ignoring: str = "") -> list[str]:
    """The files that are in only one of two builds, or differ in a byte
    once every `ignoring` is taken out of both."""
    names = {f.relative_to(root).as_posix() for root in (a, b) for f in root.rglob("*") if f.is_file()}
    cut = ignoring.encode("utf-8")

    def same(n: str) -> bool:
        if not ((a / n).is_file() and (b / n).is_file()):
            return False
        one, other = (a / n).read_bytes(), (b / n).read_bytes()
        return one == other or (bool(cut) and one.replace(cut, b"") == other.replace(cut, b""))

    return sorted(n for n in names if not same(n))


def problems(
    check_site: Any,
    root: Path,
    gift_file: Path | None,
    url: str = "",
    calendar_file: Path | None = None,
    poster_file: Path | None = None,
) -> list[str]:
    """What check_site's main does for Etsy: the pages due a calendar,
    poster or tide rings link, from the lists and each page's own date, then
    the Etsy rules, the page that lists calendars and posters, and the tide
    gifts page."""
    want_calendars, undated_calendars = check_site.calendar_pages(root, calendars.load(calendar_file))
    want_posters, undated_posters = check_site.poster_pages(root, posters.load(poster_file))
    want, undated = check_site.rings_pages(root, rings.load(gift_file))
    gift_page, unbuilt = check_site.gift_listing(
        root, the_catalog(), gifts.load(gift_file), url, want_calendars, want_posters
    )
    found: list[str] = undated_calendars + undated_posters + undated + unbuilt
    found += check_site.check_print_shop(
        root, pages(root), url, want_calendars, want_posters, gifts.has_etsy(gift_page), None, want
    )
    found += check_site.check_printables(root, pages(root), the_catalog(), want_calendars, want_posters)
    found += check_site.check_gifts(root, pages(root), gift_page)
    return found


def shop_section(root: Path) -> list[tuple[str, str]]:
    return [(htmllib.unescape(h), htmllib.unescape(p)) for h, p in SHOP_SECTION.findall(read(root, "privacy"))]


# The list


def test_the_committed_list_is_the_owners_tide_rings_prints() -> None:
    cat = the_catalog()
    listed = rings.load(GIFTS_LIST)
    assert {sid: tuple((r.ref, r.title) for r in found) for sid, found in listed.items()} == {
        sid: (pair,) for sid, pair in COMMITTED.items()
    }
    # Read from the gift list, not a copy of it: every one is a gift entry.
    in_gifts = {(g.station, g.ref) for g in gifts.load(GIFTS_LIST) if g.kind == "rings"}
    assert in_gifts == {(sid, listing) for sid, (listing, _) in COMMITTED.items()}
    elsewhere = {c.listing for c in calendars.load().values()} | {p.listing for p in posters.load().values()}
    for station_id, (ring,) in listed.items():
        assert cat.station(station_id) is not None, station_id
        assert ring.year == 2027 and ring.live == dt.date(2026, 11, 14)
        assert ring.url == f"https://www.etsy.com/listing/{COMMITTED[station_id][0]}"
        assert ring.ref not in elsewhere


def test_a_draft_is_refused(tmp_path: Path) -> None:
    """An entry not marked live cannot be linked: the gift list refuses it,
    and so the build stops before anything is built."""
    draft = entry()
    del draft["live"]
    bad = write_list(tmp_path / "draft.json", [draft])
    with pytest.raises(ValueError, match="a rings entry has exactly"):
        rings.load(bad)
    with pytest.raises(SystemExit, match="gifts: "):
        cli.main(["--out", str(tmp_path / "x"), "--now", NOW, "--states", "GU", "--gifts", str(bad)])
    assert not (tmp_path / "x").exists()


def test_the_earlier_year_shows_when_a_station_has_two() -> None:
    def gift(listing: str, year: int) -> gifts.Gift:
        return gifts.Gift("rings", listing, year, f"{year} Tide Rings: Apra Harbor", dt.date(2026, 11, 14), STATION)

    listed = {STATION: (gift("1234567893", 2028), gift(LISTING, 2027))}
    chosen = rings.for_station(listed, STATION, dt.date(2026, 11, 20))
    assert chosen is not None and chosen.ref == LISTING
    later = rings.for_station(listed, STATION, dt.date(2028, 1, 1))
    assert later is not None and later.ref == "1234567893"
    assert rings.for_station(listed, OTHER_STATION, dt.date(2026, 11, 20)) is None


# The empty list


def test_an_empty_list_leaves_no_trace(off: Path, empty: Path, check_site: Any) -> None:
    assert traces(off) == []
    assert shop_section(off) == []
    assert problems(check_site, off, empty) == []
    # The committed list has no tide rings print in Guam.
    assert not any(sid in (STATION, OTHER_STATION) for sid in rings.load(GIFTS_LIST))


def test_the_empty_list_check_can_fail(off: Path, on: Path, empty: Path, tmp_path: Path, check_site: Any) -> None:
    """Negative control: put the sentence into an empty-list build and the
    checks see it."""
    bad = tmp_path / "bad"
    shutil.copytree(off, bad)
    sentence = BLOCK.search(read(on, f"stations/{STATION}"))
    assert sentence is not None
    target = bad / PAGE
    before = target.read_text(encoding="utf-8")
    after = before.replace("</main>", sentence.group(0) + "</main>", 1)
    assert after != before  # the sabotage applied
    target.write_text(after, encoding="utf-8")
    assert traces(bad) == [PAGE]
    assert problems(check_site, bad, empty) == [
        f"{PAGE}: a tide rings link on a page that is due none",
        f"{PAGE}: mentions etsy with no shop address set",
    ]


def test_no_page_no_link(tmp_path: Path, listed: Path, check_site: Any) -> None:
    """A build without the print's station has no sentence, no tide gifts
    page and no word of Etsy."""
    root = build(tmp_path / "hawaii", listed, states="HI")
    assert traces(root) == []
    assert problems(check_site, root, listed) == []


# One listed print


def test_one_print_puts_one_link_on_its_page_and_on_the_gifts_page(
    off: Path, on: Path, listed: Path, check_site: Any
) -> None:
    # Every English page's footer gains the link to the tide gifts page.
    # Apart from that, nothing but that station's page, the privacy and
    # terms pages, the gifts page itself, the sitemap and llms.txt that name
    # it and the record of fingerprints differs from the empty-list build.
    assert differing(off, on, ignoring=FOOTER) == [
        "lastmod.json",
        "llms.txt",
        "privacy/index.html",
        "sitemap.xml",
        PAGE,
        "terms/index.html",
        GIFTS_PAGE,
    ]
    links = {
        f.relative_to(on).as_posix(): ETSY_A.findall(f.read_text(encoding="utf-8"))
        for f in on.rglob("*")
        if f.is_file() and f.suffix in SUFFIXES and ETSY_A.search(f.read_text(encoding="utf-8"))
    }
    assert links == {PAGE: [URL], GIFTS_PAGE: [URL]}
    html = read(on, f"stations/{STATION}")
    blocks = BLOCK.findall(html)
    assert len(blocks) == 1
    assert plain(blocks[0]) == SENTENCE
    assert blocks[0] == (
        f'<p class="rings" data-rings="{LISTING}">A printable 2027 tide rings art print for this station, the whole '
        "tide year drawn as rings with one ring for each lunar month, is in the Tide Hours shop on Etsy: "
        f'<a href="{URL}" rel="noopener">{TITLE}</a>.</p>'
    )
    for unwanted in ("?", "&", "ref=shop", "utm_", "data-ga", "sponsored", "nofollow", "<img", "$"):
        assert unwanted not in blocks[0], unwanted
    # Take the sentence and the footer's link out and the page is the
    # empty-list page, byte for byte.
    assert html.replace(blocks[0], "").replace(FOOTER, "") == read(off, f"stations/{STATION}")
    # After the tide tables and the app line, before the closing notes.
    last_day = html.rindex('<section class="day"')
    assert (
        html.index("</section>", last_day) < html.index('id="week"') < html.index(blocks[0]) < html.index('id="what"')
    )
    assert shop_section(on) == [PRIVACY_RINGS_ONLY]
    assert problems(check_site, on, listed) == []


def test_not_in_json_ld_or_the_files_beside_the_pages(on: Path) -> None:
    html = read(on, f"stations/{STATION}")
    for script in re.findall(r'<script type="application/ld\+json">.*?</script>', html, re.S):
        assert "etsy" not in script.lower() and LISTING not in script
    for name in ("sitemap.xml", "robots.txt", "lastmod.json", "llms.txt"):
        body = (on / name).read_text(encoding="utf-8")
        assert "etsy" not in body.lower() and LISTING not in body, name
    for rel in ("", "states/gu", "king-tides", "es/king-tides", "about", f"stations/{OTHER_STATION}"):
        assert "etsy" not in read(on, rel).lower(), rel


def test_the_sentence_makes_no_claim(on: Path) -> None:
    copy = json.loads(rings.COPY.read_text(encoding="utf-8"))
    assert set(copy) == {"before", "after"}
    built = BLOCK.search(read(on, f"stations/{STATION}"))
    assert built is not None
    for prose in (*copy.values(), plain(built.group(0))):
        assert FORBIDDEN.search(prose) is None, prose
        assert re.search(r"\b(fish|boat|swim|div)\w*", prose, re.I) is None, prose
    assert rings.block(None) is None


def test_the_privacy_words_follow_what_links_to_etsy() -> None:
    """With only station pages linking to a tide rings print (a station's
    date still in the print's year after the tide gifts page has dropped
    it), the privacy page names those pages alone; with no tide rings link,
    the words are the ones the build had before (0035, 0037, 0041)."""
    alone = gifts.shop_notice(None, None, False, False, True)
    assert alone is not None and alone["body"] == (
        "The station pages of towns with a printable tide rings art print link to listings in the Tide Hours shop "
        "on Etsy. This site sends nothing to Etsy. The link takes you to Etsy, where Etsy's own privacy policy applies."
    )
    with_posters = gifts.shop_notice("posters", None, False, False, True)
    assert with_posters is not None and with_posters["body"].startswith(
        "The tide posters page and the station pages of towns with a printable poster or tide rings art print link "
        "to listings in the Tide Hours shop on Etsy."
    )
    for which in (None, "both", "calendars", "posters"):
        assert gifts.shop_notice(which, None, False, False, False) == printables.notice(which, None)


# Next to a calendar, a poster and the print shop


def test_after_the_calendar_and_the_poster(
    everything: Path, listed: Path, calendar_list: Path, poster_list: Path, check_site: Any
) -> None:
    html = read(everything, f"stations/{STATION}")
    calendar, poster, ring = CALENDAR.search(html), POSTER.search(html), BLOCK.search(html)
    assert calendar is not None and poster is not None and ring is not None
    assert calendar.end() <= poster.start() and poster.end() <= ring.start()
    assert plain(ring.group(0)) == SENTENCE
    assert ETSY_A.findall(html) == [CALENDAR_URL, POSTER_URL, URL]
    assert shop_section(everything) == [PRIVACY_EVERYTHING]
    assert problems(check_site, everything, listed, SHOP, calendar_list, poster_list) == []


def test_the_committed_pages(committed: Path, check_site: Any) -> None:
    """Cape May: the calendar sentence, then the tide rings sentence. Bar
    Harbor: the calendar, the poster, then the tide rings sentence."""
    for station_id, earlier in (("8536110", [CALENDAR]), ("8413320", [CALENDAR, POSTER])):
        html = read(committed, f"stations/{station_id}")
        found = [p.search(html) for p in (*earlier, BLOCK)]
        assert all(m is not None for m in found), station_id
        starts = [m.start() for m in found if m is not None]
        assert starts == sorted(starts), station_id
        listing, title = COMMITTED[station_id]
        ring = found[-1]
        assert ring is not None and ETSY_A.findall(ring.group(0)) == [f"https://www.etsy.com/listing/{listing}"]
        assert plain(ring.group(0)).endswith(f"is in the Tide Hours shop on Etsy: {title}.")
    assert "tide rings art print" in shop_section(committed)[0][1]
    assert problems(check_site, committed, GIFTS_LIST) == []


# The year


@pytest.mark.parametrize(
    ("now", "date", "shows"),
    [
        ("2027-12-31T11:20:00Z", "2027-12-31", True),
        # 15:00 UTC on December 31 is already January 1 in Guam: the page's
        # own first day decides, not the build's clock in UTC.
        ("2027-12-31T15:00:00Z", "2028-01-01", False),
        ("2028-01-01T11:20:00Z", "2028-01-01", False),
    ],
)
def test_the_link_leaves_when_the_year_is_over(
    tmp_path: Path, listed: Path, check_site: Any, now: str, date: str, shows: bool
) -> None:
    root = build(tmp_path / "listed", listed, now=now)
    html = read(root, f"stations/{STATION}")
    assert f'data-station-date="{date}"' in html
    assert (BLOCK.search(html) is not None) == shows
    want, undated = check_site.rings_pages(root, rings.load(listed))
    assert undated == [] and list(want) == ([PAGE] if shows else [])
    assert problems(check_site, root, listed) == []


def test_check_site_catches_a_link_left_up_after_its_year(on: Path, tmp_path: Path, check_site: Any) -> None:
    """Negative control: the same build, checked against a list whose
    print's year is over on the page's date."""
    past = write_list(tmp_path / "past.json", [entry(year=2025, title="2025 Tide Rings: Apra Harbor")])
    due_now, _ = check_site.rings_pages(on, rings.load(past))
    assert due_now == {}  # the sabotage applied: the list no longer calls for the link
    assert f"{PAGE}: a tide rings link on a page that is due none" in problems(check_site, on, past)


# Negative controls for check_site

LINK = f'href="{URL}"'
END_OF_LINK = 'rel="noopener">' + TITLE
NOT_THE_ADDRESS = f"is not the tide rings print's address, {URL}"
MISPLACED = f"{PAGE}: the tide rings link is not between the tide tables and the closing notes"
OTHER_PAGE = f"stations/{OTHER_STATION}/index.html"
Sabotage = Callable[[str, str], str]  # (the file's text, the tide rings sentence) -> the file's text, broken


def swap(old: str, new: str) -> Sabotage:
    return lambda text, block: text.replace(old, new)


def before(marker: str, addition: str | None = None) -> Sabotage:
    """Put `addition` (the tide rings sentence, if None) in front of the first `marker`."""
    return lambda text, block: text.replace(marker, (addition or block) + marker, 1)


def move_before(marker: str) -> Sabotage:
    return lambda text, block: text.replace(block, "").replace(marker, block + marker, 1)


# name -> (the file to break, how, the problem check_site must report), on a
# build with a tide rings link, no calendar or poster and the print shop
# off. The sabotage is applied to the station page's copy of the sentence
# only; the gifts page's own link is tests/test_gifts.py's.
BROKEN: dict[str, tuple[str, Sabotage, str]] = {
    "missing": (PAGE, lambda text, block: text.replace(block, ""), f"{PAGE}: 0 tide rings links, exactly 1 expected"),
    "repeated": (
        PAGE,
        lambda text, block: text.replace(block, block + block),
        f"{PAGE}: 2 tide rings links, exactly 1 expected",
    ),
    "slug": (
        PAGE,
        swap(LINK, f'href="{URL}/2027-tide-rings-apra-harbor"'),
        f"{PAGE}: {URL}/2027-tide-rings-apra-harbor {NOT_THE_ADDRESS}",
    ),
    "query string": (PAGE, swap(LINK, f'href="{URL}?ref=tidehours"'), f"{PAGE}: {URL}?ref=tidehours {NOT_THE_ADDRESS}"),
    "tracking parameter": (
        PAGE,
        swap(LINK, f'href="{URL}?utm_source=tidehours"'),
        f"{PAGE}: {URL}?utm_source=tidehours {NOT_THE_ADDRESS}",
    ),
    "another listing": (
        PAGE,
        swap(LINK, 'href="https://www.etsy.com/listing/9999999999"'),
        f"{PAGE}: https://www.etsy.com/listing/9999999999 {NOT_THE_ADDRESS}",
    ),
    "the shop instead": (PAGE, swap(LINK, f'href="{SHOP}"'), f"{PAGE}: {SHOP} {NOT_THE_ADDRESS}"),
    "sponsored rel": (
        PAGE,
        swap(END_OF_LINK, 'rel="sponsored nofollow noopener">' + TITLE),
        f"{PAGE}: {URL} rel is ['nofollow', 'noopener', 'sponsored']",
    ),
    "click event": (
        PAGE,
        swap(END_OF_LINK, 'rel="noopener" data-ga-event="rings_click">' + TITLE),
        f"{PAGE}: the tide rings link carries a click event",
    ),
    "second link": (
        PAGE,
        swap(f"{TITLE}</a>.</p>", f'{TITLE}</a>. <a href="/about/">About</a></p>'),
        f"{PAGE}: the tide rings sentence has 2 links, exactly 1 expected",
    ),
    "other words": (
        PAGE,
        swap("for this station, the whole tide year", "for this station, the best tide year"),
        f"{PAGE}: the tide rings sentence reads",
    ),
    "a price": (
        PAGE,
        swap(f"{TITLE}</a>.</p>", f"{TITLE}</a>, $12.</p>"),
        f"{PAGE}: the tide rings sentence reads",
    ),
    "before the tables": (PAGE, move_before('<section class="day"'), MISPLACED),
    "after the notes": (PAGE, move_before("</main>"), MISPLACED),
    "another station": (OTHER_PAGE, before("</main>"), f"{OTHER_PAGE}: a tide rings link on a page that is due none"),
    "state page": (
        "states/gu/index.html",
        before("</main>"),
        "states/gu/index.html: a tide rings link on a page that is due none",
    ),
    "extra link": (
        PAGE,
        before("</main>", f'<p><a href="{URL}" rel="noopener">Buy</a></p>'),
        f"{PAGE}: mentions etsy with no shop address set",
    ),
    "undated": (
        PAGE,
        lambda text, block: re.sub(r' data-station-date="[^"]*"', "", text),
        f"{PAGE}: no date to tell whether its tide rings print's year is over",
    ),
    "privacy leaves out the station pages": (
        "privacy/index.html",
        swap(" and the station pages of towns with a printable tide rings art print", ""),
        "privacy/index.html: the shop section is",
    ),
}

# Where the page has a calendar and a poster sentence too, and the print
# shop is on.
BROKEN_WITH_OTHERS: dict[str, tuple[str, Sabotage, str]] = {
    "before the poster": (
        PAGE,
        lambda text, block: text.replace(block, "").replace('<p class="poster"', block + '<p class="poster"', 1),
        f"{PAGE}: the tide rings link comes before the booklet, calendar or poster link",
    ),
    "before the calendar": (
        PAGE,
        lambda text, block: text.replace(block, "").replace('<p class="calendar"', block + '<p class="calendar"', 1),
        f"{PAGE}: the tide rings link comes before the booklet, calendar or poster link",
    ),
    "extra link": (
        PAGE,
        before("</main>", f'<p><a href="{URL}" rel="noopener">Buy</a></p>'),
        f"{PAGE}: etsy link outside about/, king-tides/",
    ),
    "on the about page": (
        "about/index.html",
        before("</main>"),
        "about/index.html: a tide rings link on a page that is due none",
    ),
    "privacy says calendar or poster only": (
        "privacy/index.html",
        swap("a printable calendar, poster or tide rings art print", "a printable calendar or poster"),
        "privacy/index.html: the shop section is",
    ),
}


def break_and_check(
    check_site: Any,
    good: Path,
    bad: Path,
    listed: Path,
    lists: tuple[str, Path | None, Path | None],
    broken: dict[str, tuple[str, Sabotage, str]],
    name: str,
) -> None:
    """Copy a good build, check it passes, apply one sabotage, assert that it
    changed a file, and assert check_site reports it."""
    rel, sabotage, expect = broken[name]
    shutil.copytree(good, bad)
    assert problems(check_site, bad, listed, *lists) == []
    block = BLOCK.search((bad / PAGE).read_text(encoding="utf-8"))
    assert block is not None
    target = bad / rel
    was = target.read_text(encoding="utf-8")
    now = sabotage(was, block.group(0))
    assert now != was  # the sabotage applied
    target.write_text(now, encoding="utf-8")
    found = problems(check_site, bad, listed, *lists)
    assert any(p.startswith(expect) or expect in p for p in found), found


@pytest.mark.parametrize("name", sorted(BROKEN))
def test_check_site_catches_a_broken_rings_build(
    on: Path, listed: Path, tmp_path: Path, check_site: Any, name: str
) -> None:
    """Negative controls: each sabotage must change the build and be reported."""
    break_and_check(check_site, on, tmp_path / "bad", listed, ("", None, None), BROKEN, name)


@pytest.mark.parametrize("name", sorted(BROKEN_WITH_OTHERS))
def test_check_site_catches_a_broken_rings_build_with_a_calendar_and_poster(
    everything: Path, listed: Path, calendar_list: Path, poster_list: Path, tmp_path: Path, check_site: Any, name: str
) -> None:
    lists = (SHOP, calendar_list, poster_list)
    break_and_check(check_site, everything, tmp_path / "bad", listed, lists, BROKEN_WITH_OTHERS, name)
