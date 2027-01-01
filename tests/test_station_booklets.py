"""A station page's link to its printed booklet on Amazon (docs/DECISIONS.md
0030): an empty list leaves no trace; one listed booklet puts one link on
that station's page and nowhere else, with the privacy and terms lines;
a bad entry is refused; the link leaves when the booklet's year is over; and
it carries Tide Hours' Associates tag, with Amazon's disclosure right after
it, whether or not the affiliate switch is on (0076). Negative controls prove
each new check_site rule can fail, each asserting its sabotage changed the
build.

The ASIN below is made up. It lives only in a list a test writes to a
temporary directory; the committed list holds real ones or none."""

from __future__ import annotations

import datetime as dt
import html as htmllib
import importlib.util
import json
import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from tidehours import booklets, calendars, catalog, cli, posters

NOW = "2026-11-01T11:20:00Z"
STATION = "1630000"  # Apra Harbor, Guam
OTHER_STATION = "1631428"
ASIN = "B0TESTTEST"
TITLE = "2027 Tide Tables: Apra Harbor"
BARE = "https://www.amazon.com/dp/B0TESTTEST"
URL = f"{BARE}?tag=tidehours-20"
PAGE = f"stations/{STATION}/index.html"
SENTENCE = "A printed 2027 tide table for this station is sold on Amazon as 2027 Tide Tables: Apra Harbor."
TAG = "tidehours-20"
REL = "sponsored nofollow noopener"
DISCLOSURE = '<p class="booklet-disclosure">As an Amazon Associate I earn from qualifying purchases.</p>'
# The committed list: the owner's seven books of 2026-11-16, and the twelve
# more that were live on KDP on 2026-12-18 (six booklets and six regional
# hardcovers). Station id -> its books, (ASIN, title), in the order its page
# shows them: its own booklet first. A book in two formats is listed once,
# as its hardcover.
BAR_HARBOR = ("B0HRK68249", "2027 Tide Tables: Bar Harbor")
HALF_MOON_BAY = ("B0HRJ4XF7W", "2027 Tide Tables: Half Moon Bay")
GARIBALDI = ("B0HRT487NL", "2027 Tide Tables: Garibaldi")
BREWSTER_FLATS = ("B0HRTL7GPY", "2027 Tide Tables: Brewster Flats")
MAINE = ("B0HRP6Z64Q", "2027 Tide Tables: Maine Coast")
MASSACHUSETTS = ("B0HRTG9CCK", "2027 Tide Tables: Massachusetts")
WA_OR = ("B0HRTYK4FR", "2027 Tide Tables: Washington and Oregon Coast")
POINT_REYES = ("B0HWGJWYFL", "2027 Tide Tables: Point Reyes")
CRESCENT_CITY = ("B0HWH6MF68", "2027 Tide Tables: Crescent City, California")
SAN_FRANCISCO = ("B0HWZKGJLV", "2027 Tide Tables: San Francisco")
SANTA_MONICA = ("B0HWZCC8H9", "2027 Tide Tables: Santa Monica")
NEWPORT_BEACH = ("B0HXYV5RW3", "2027 Tide Tables: Newport Beach")
MONTEREY = ("B0HSLZ5HM3", "2027 Tide Tables: Monterey")
LA_JOLLA = ("B0HSLY6MC8", "2027 Tide Tables: La Jolla")
WESTPORT = ("B0HT7J5TP1", "2027 Tide Tables: Westport")
EASTPORT = ("B0HT7YV4N8", "2027 Tide Tables: Eastport")
OREGON = ("B0HVY29WCY", "2027 Tide Tables: Oregon Coast")
OR_CA_NORTH = ("B0HX2Q6K7Q", "2027 Tide Tables: Oregon and California North Coast")
NORCAL = ("B0HSKQZKBP", "2027 Tide Tables: Northern California Coast")
SOCAL = ("B0HV3Y2Q7D", "2027 Tide Tables: Southern California Coast")
CAROLINAS = ("B0HV2V8NMK", "2027 Tide Tables: North and South Carolina Coast")
NJ_DE_MD = ("B0HT7QZKP9", "2027 Tide Tables: New Jersey, Delaware and Maryland")
GA_FL = ("B0HSKSRJFT", "2027 Tide Tables: Georgia and Florida Atlantic Coast")
COMMITTED = {
    "8410140": (EASTPORT, MAINE),
    "8413320": (BAR_HARBOR, MAINE),
    "8415490": (MAINE,),
    "8418150": (MAINE,),
    "8418911": (MAINE,),
    "8419317": (MAINE,),
    "8440466": (MASSACHUSETTS,),
    "8441841": (MASSACHUSETTS,),
    "8446121": (MASSACHUSETTS,),
    "8446166": (MASSACHUSETTS,),
    "8446493": (MASSACHUSETTS,),
    "8447241": (BREWSTER_FLATS, MASSACHUSETTS),
    "8533615": (NJ_DE_MD,),
    "8534720": (NJ_DE_MD,),
    "8536110": (NJ_DE_MD,),
    "8557380": (NJ_DE_MD,),
    "8558690": (NJ_DE_MD,),
    "8570283": (NJ_DE_MD,),
    "8651370": (CAROLINAS,),
    "8656590": (CAROLINAS,),
    "8658163": (CAROLINAS,),
    "8659897": (CAROLINAS,),
    "8661070": (CAROLINAS,),
    "8665530": (CAROLINAS,),
    "8670870": (GA_FL,),
    "8677344": (GA_FL,),
    "8720030": (GA_FL,),
    "8720587": (GA_FL,),
    "8721164": (GA_FL,),
    "8721649": (GA_FL,),
    "9410079": (SOCAL,),
    "9410230": (LA_JOLLA, SOCAL),
    "9410580": (NEWPORT_BEACH, SOCAL),
    "9410660": (SOCAL,),
    "9410840": (SANTA_MONICA, SOCAL),
    "9411399": (SOCAL,),
    "9413450": (MONTEREY, NORCAL),
    "9414131": (HALF_MOON_BAY, NORCAL),
    "9414290": (SAN_FRANCISCO,),
    "9415020": (POINT_REYES, NORCAL),
    "9416841": (OR_CA_NORTH,),
    "9417426": (NORCAL,),
    "9418767": (NORCAL,),
    "9419750": (CRESCENT_CITY, NORCAL),
    "9419945": (OR_CA_NORTH,),
    "9431011": (OREGON,),
    "9431647": (OREGON,),
    "9432780": (OREGON,),
    "9433445": (OR_CA_NORTH,),
    "9434098": (OREGON,),
    "9434939": (OR_CA_NORTH,),
    "9435380": (WA_OR,),
    "9435827": (OREGON,),
    "9437540": (GARIBALDI, WA_OR),
    "9437954": (OR_CA_NORTH,),
    "9439011": (OR_CA_NORTH,),
    "9439040": (OREGON,),
    "9440581": (WA_OR,),
    "9441102": (WESTPORT, WA_OR),
    "9442396": (WA_OR,),
    "9446807": (WA_OR,),
}
COMMITTED_STATES = "ME,MA,OR,WA,CA,NC,SC,NJ,DE,MD,GA,FL"
PRIVACY = (
    "Some station pages link to a printed tide table for that station, which Tide Hours publishes and sells on "
    "Amazon. It is an affiliate link: if you buy something after following it, this site earns a commission, and "
    "it costs you nothing extra. As an Amazon Associate I earn from qualifying purchases. The link takes you to "
    "Amazon, where Amazon's own privacy notice applies."
)
# While the tide calendars page also names a state's book (0075).
PRIVACY_WITH_CALENDARS = (
    "Some station pages, and the tide calendars and posters page, link to printed tide tables that Tide Hours "
    "publishes and sells on Amazon. They are affiliate links: if you buy something after following one, this site "
    "earns a commission, and it costs you nothing extra. As an Amazon Associate I earn from qualifying purchases. A "
    "link takes you to Amazon, where Amazon's own privacy notice applies."
)
SHOP = "https://www.etsy.com/shop/TideHours"
AMAZON_A = re.compile(r'<a\b[^>]*href="(https?://[^"]*amazon\.[^"]*)"[^>]*>', re.I)
BLOCK = re.compile(r'<p class="booklet"[^>]*>.*?</p>', re.S)
SUFFIXES = (".html", ".xml", ".txt", ".json", ".css")
# The words and signs test_print_shop.py refuses (no claim, price or rating).
FORBIDDEN = re.compile(r"\b(best|top|only|first|cheap|deals?|rated|official)\b|[$%★]", re.I)
TERMS_OFF = "NOAA, other agency names, Apple and App Store are the names and trademarks of their owners."
TERMS_ON = "NOAA, other agency names, Apple, App Store and Amazon are the names and trademarks of their owners."
TERMS_ALL = "NOAA, other agency names, Apple, App Store, Amazon and Etsy are the names and trademarks of their owners."


def entry(**changes: Any) -> dict[str, Any]:
    return {"asin": ASIN, "year": 2027, "title": TITLE} | changes


def write_list(path: Path, entries: Any) -> Path:
    path.write_text(json.dumps({"booklets": entries}), encoding="utf-8")
    return path


def build(out: Path, list_file: Path | None, *extra: str, now: str = NOW, states: str = "GU") -> Path:
    args = ["--out", str(out), "--now", now, "--states", states, *extra]
    if list_file is not None:
        args += ["--booklets", str(list_file)]
    assert cli.main(args) == 0
    return out


@pytest.fixture(scope="module")
def empty(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return write_list(tmp_path_factory.mktemp("lists") / "empty.json", {})


@pytest.fixture(scope="module")
def listed(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return write_list(tmp_path_factory.mktemp("lists") / "one.json", {STATION: entry()})


@pytest.fixture(scope="module")
def off(tmp_path_factory: pytest.TempPathFactory, empty: Path) -> Path:
    return build(tmp_path_factory.mktemp("off"), empty, "--ga4-id", "G-TEST123")


@pytest.fixture(scope="module")
def on(tmp_path_factory: pytest.TempPathFactory, listed: Path) -> Path:
    return build(tmp_path_factory.mktemp("on"), listed, "--ga4-id", "G-TEST123")


@pytest.fixture(scope="module")
def both(tmp_path_factory: pytest.TempPathFactory, listed: Path) -> Path:
    """The affiliate switch, the print shop and a booklet, all at once."""
    return build(
        tmp_path_factory.mktemp("both"), listed, "--ga4-id", "G-TEST123", "--amazon-tag", TAG, "--print-shop-url", SHOP
    )


@pytest.fixture(scope="module")
def check_site() -> Any:
    path = Path(__file__).resolve().parent.parent / "scripts" / "check_site.py"
    spec = importlib.util.spec_from_file_location("check_site_for_booklets", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(root: Path, rel: str) -> str:
    return (root / rel / "index.html").read_text(encoding="utf-8")


def text_of(html: str) -> str:
    return " ".join(htmllib.unescape(re.sub(r"<[^>]+>", " ", html)).split())


def plain(html: str) -> str:
    """A sentence's words as they read, tags dropped in place."""
    return htmllib.unescape(re.sub(r"<[^>]+>", "", html)).strip()


def pages(root: Path) -> list[Path]:
    return sorted(root.rglob("*.html"))


def traces(root: Path) -> list[str]:
    """Every file of a build that mentions Amazon or a booklet at all.
    Shared by the empty-list test and its negative control."""
    found = []
    for f in sorted(root.rglob("*")):
        if f.is_file() and f.suffix in SUFFIXES:
            body = f.read_text(encoding="utf-8").lower()
            if "amazon" in body or "booklet" in body:
                found.append(f.relative_to(root).as_posix())
    return found


def differing(a: Path, b: Path) -> list[str]:
    """The files that are in only one of two builds, or differ in a byte."""
    names = {f.relative_to(root).as_posix() for root in (a, b) for f in root.rglob("*") if f.is_file()}
    return sorted(
        n
        for n in names
        if not ((a / n).is_file() and (b / n).is_file() and (a / n).read_bytes() == (b / n).read_bytes())
    )


def problems(check_site: Any, root: Path, list_file: Path, tag: str = "") -> list[str]:
    """What check_site's main does for Amazon: the pages due a booklet link,
    from the list and each page's own date, then the Amazon rules."""
    want, undated = check_site.booklet_pages(root, booklets.load(list_file))
    # The tide calendars page's state books (docs/DECISIONS.md 0075), from
    # the committed lists.
    cat = catalog.load()
    cal, more = check_site.calendar_pages(root, calendars.load())
    pos, most = check_site.poster_pages(root, posters.load())
    due, last = check_site.state_book_sections(root, cat, booklets.load_states(), cal, pos)
    found: list[str] = undated + more + most + last
    found += check_site.check_affiliate(root, pages(root), tag, want, False, due)
    return found


def statement_problems(check_site: Any, root: Path) -> list[str]:
    """check_site's page check on every page: the disclaimers, the NOAA
    credit, nothing absent rendered as a value. Its link check is left out:
    a Guam-only build has no pages for the West Coast stations the king-tide
    pages link to."""
    return [p for f in pages(root) for p in check_site.check_page(root, f) if "broken link" not in p]


# The list


def test_the_committed_list_is_the_owners_books() -> None:
    cat = catalog.load()
    listed = booklets.load()
    assert {sid: tuple((b.asin, b.title) for b in books) for sid, books in listed.items()} == COMMITTED
    for station_id, books in listed.items():
        station = cat.station(station_id)
        assert station is not None, station_id
        assert station.state in COMMITTED_STATES.split(","), station_id
        for booklet, (asin, _) in zip(books, COMMITTED[station_id], strict=True):
            assert booklet.year == 2027
            assert booklet.url == f"https://www.amazon.com/dp/{asin}?tag=tidehours-20"
    # Each hardcover covers six stations; each booklet, one.
    covers: dict[str, int] = {}
    for pairs in COMMITTED.values():
        for asin, _ in pairs:
            covers[asin] = covers.get(asin, 0) + 1
    assert covers == {
        BAR_HARBOR[0]: 1, BREWSTER_FLATS[0]: 1, CRESCENT_CITY[0]: 1, EASTPORT[0]: 1, GARIBALDI[0]: 1,
        HALF_MOON_BAY[0]: 1, LA_JOLLA[0]: 1, MONTEREY[0]: 1, NEWPORT_BEACH[0]: 1, POINT_REYES[0]: 1,
        SAN_FRANCISCO[0]: 1, SANTA_MONICA[0]: 1, WESTPORT[0]: 1,
        CAROLINAS[0]: 6, GA_FL[0]: 6, MAINE[0]: 6, MASSACHUSETTS[0]: 6, NJ_DE_MD[0]: 6, NORCAL[0]: 6,
        OREGON[0]: 6, OR_CA_NORTH[0]: 6, SOCAL[0]: 6, WA_OR[0]: 6,
    }  # fmt: skip


@pytest.fixture(scope="module")
def committed(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The states of the committed books, with the committed list, the default."""
    return build(tmp_path_factory.mktemp("committed"), None, "--ga4-id", "G-TEST123", states=COMMITTED_STATES)


def test_the_committed_booklets_show_on_their_own_stations_only(committed: Path, check_site: Any) -> None:
    links = {
        f.relative_to(committed).as_posix(): AMAZON_A.findall(f.read_text(encoding="utf-8"))
        for f in committed.rglob("*")
        if f.is_file() and f.suffix in SUFFIXES and AMAZON_A.search(f.read_text(encoding="utf-8"))
    }
    # Besides the station pages, only the tide calendars page links to a
    # book: one regional book under each state (docs/DECISIONS.md 0075).
    state_books = links.pop("tide-calendars/index.html")
    assert sorted(state_books) == sorted(
        f"https://www.amazon.com/dp/{b.asin}?tag=tidehours-20"
        for code, b in booklets.load_states().items()
        if code in COMMITTED_STATES
    )
    assert links == {
        f"stations/{sid}/index.html": [f"https://www.amazon.com/dp/{asin}?tag=tidehours-20" for asin, _ in books]
        for sid, books in COMMITTED.items()
    }
    for sid, books in COMMITTED.items():
        html = read(committed, f"stations/{sid}")
        blocks = BLOCK.findall(html)
        assert len(blocks) == len(books), sid
        # Amazon's disclosure, once, right after the last book sentence.
        assert html.count(DISCLOSURE) == 1 and html[html.index(blocks[-1]) + len(blocks[-1]) :].lstrip().startswith(
            DISCLOSURE
        ), sid
        for block, (asin, title) in zip(blocks, books, strict=True):
            assert plain(block) == f"A printed 2027 tide table for this station is sold on Amazon as {title}."
            assert block == (
                f'<p class="booklet" data-booklet="{asin}">A printed 2027 tide table for this station is sold on '
                f'Amazon as <a href="https://www.amazon.com/dp/{asin}?tag=tidehours-20" rel="{REL}">{title}</a>.</p>'
            )
    said = text_of(read(committed, "privacy"))
    assert PRIVACY_WITH_CALENDARS in said and said.count("Amazon") == PRIVACY_WITH_CALENDARS.count("Amazon")
    # The committed calendars and posters link to Etsy, so the terms page
    # names both stores.
    terms = text_of(read(committed, "terms"))
    assert TERMS_ALL in terms and terms.count("Amazon") == 1
    assert problems(check_site, committed, booklets.LIST) == []


def test_the_committed_booklets_leave_on_january_1_2028(tmp_path: Path, check_site: Any) -> None:
    after = build(tmp_path / "2028", None, now="2028-01-01T11:20:00Z", states=COMMITTED_STATES)
    for sid in COMMITTED:
        assert 'data-station-date="2028-01-01"' in read(after, f"stations/{sid}")
    assert traces(after) == []
    assert problems(check_site, after, booklets.LIST) == []


def test_valid_asin() -> None:
    for good in (ASIN, "B0D1ABCDE2", "0306406152", "080442957X"):
        assert booklets.valid_asin(good), good
    for bad in (
        "",
        "b0testtest",
        "B0TESTTES",
        "B0TESTTEST1",
        "B0TESTTEST ",
        "B0TESTTEST\n",
        "B0TEST-EST",
        "A0TESTTEST",
        "0306406153",  # an ISBN-10 with the wrong check digit
        "030640615x",
        URL,
        ASIN + "?tag=" + TAG,
    ):
        assert not booklets.valid_asin(bad), bad


@pytest.mark.parametrize(
    ("entries", "message"),
    [
        ({STATION: entry(asin="b0testtest")}, "is not an ASIN"),
        ({STATION: entry(asin=URL)}, "is not an ASIN"),
        ({STATION: entry(asin=ASIN + "?tag=" + TAG)}, "is not an ASIN"),
        ({STATION: entry(asin=1630000000)}, "is not an ASIN"),
        ({STATION: entry(year="2027")}, "is not a year"),
        ({STATION: entry(year=True)}, "is not a year"),
        ({STATION: entry(year=27)}, "is not a year"),
        ({STATION: entry(title="Apra Harbor Tide Tables 2027")}, "is not a title"),
        ({STATION: entry(title="2026 Tide Tables: Apra Harbor")}, "is not a title"),
        ({STATION: entry(title="2027 Tide Tables: Best Harbor")}, "is not a title"),
        ({STATION: entry(title="2027 Tide Tables: Apra Harbor, $9.99")}, "is not a title"),
        ({STATION: entry(title=2027)}, "is not a title"),
        ({STATION: entry(tag=TAG)}, "exactly asin, year and title"),
        ({STATION: {"asin": ASIN, "year": 2027}}, "exactly asin, year and title"),
        ({STATION: ASIN}, "exactly asin, year and title"),
        ({"163000": entry()}, "is not a station id"),
        (
            {STATION: entry(), OTHER_STATION: entry(year=2028, title="2028 Tide Tables: Apra Harbor")},
            "two years or titles",
        ),
        ({STATION: entry(), OTHER_STATION: entry(title="2027 Tide Tables: Guam")}, "two years or titles"),
        ({STATION: [entry(), entry()]}, "lists one ASIN twice"),
        ({STATION: []}, "an empty list of books"),
        ({STATION: [entry(), ASIN]}, "exactly asin, year and title"),
        ([entry()], "expected"),
    ],
)
def test_a_bad_list_is_refused(tmp_path: Path, entries: Any, message: str) -> None:
    bad = write_list(tmp_path / "bad.json", entries)
    with pytest.raises(ValueError, match=re.escape(message)):
        booklets.load(bad)
    with pytest.raises(SystemExit, match="booklets: "):
        cli.main(["--out", str(tmp_path / "x"), "--now", NOW, "--states", "GU", "--booklets", str(bad)])
    assert not (tmp_path / "x").exists()  # refused before anything is built


def test_a_list_that_is_not_json_or_not_there_is_refused(tmp_path: Path) -> None:
    broken = tmp_path / "broken.json"
    broken.write_text('{"booklets": ', encoding="utf-8")
    for path in (broken, tmp_path / "missing.json"):
        with pytest.raises(SystemExit, match="booklets: "):
            cli.main(["--out", str(tmp_path / "x"), "--now", NOW, "--states", "GU", "--booklets", str(path)])
    extra = tmp_path / "extra.json"
    extra.write_text(json.dumps({"booklets": {}, "tag": TAG}), encoding="utf-8")
    with pytest.raises(ValueError, match="expected"):
        booklets.load(extra)


def test_a_station_the_catalog_does_not_have_stops_the_build(tmp_path: Path) -> None:
    unknown = write_list(tmp_path / "unknown.json", {"9999999": entry()})
    with pytest.raises(ValueError, match="no station 9999999 in the catalog"):
        build(tmp_path / "x", unknown)


# Several books on one page


HARDCOVER_ASIN = "B0TESTHARD"
HARDCOVER = "2027 Tide Tables: Guam"
HARDCOVER_URL = f"https://www.amazon.com/dp/{HARDCOVER_ASIN}?tag=tidehours-20"
OTHER_PAGE_PATH = f"stations/{OTHER_STATION}/index.html"


def hardcover(**changes: Any) -> dict[str, Any]:
    return entry(asin=HARDCOVER_ASIN, title=HARDCOVER) | changes


@pytest.fixture(scope="module")
def several_list(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A booklet for Apra Harbor and a hardcover for both Guam stations,
    the hardcover listed first: the page puts the booklet first anyway."""
    entries = {STATION: [hardcover(), entry()], OTHER_STATION: hardcover()}
    return write_list(tmp_path_factory.mktemp("lists") / "several.json", entries)


@pytest.fixture(scope="module")
def several(tmp_path_factory: pytest.TempPathFactory, several_list: Path) -> Path:
    return build(tmp_path_factory.mktemp("several"), several_list, "--ga4-id", "G-TEST123")


def test_several_books_show_one_sentence_each_booklet_first(several: Path, several_list: Path, check_site: Any) -> None:
    listed = booklets.load(several_list)
    assert [b.asin for b in listed[STATION]] == [ASIN, HARDCOVER_ASIN]
    assert [b.asin for b in listed[OTHER_STATION]] == [HARDCOVER_ASIN]
    assert listed[STATION][1] == listed[OTHER_STATION][0]
    blocks = BLOCK.findall(read(several, f"stations/{STATION}"))
    assert [plain(b) for b in blocks] == [
        SENTENCE,
        f"A printed 2027 tide table for this station is sold on Amazon as {HARDCOVER}.",
    ]
    assert f'<a href="{HARDCOVER_URL}" rel="{REL}">{HARDCOVER}</a>' in blocks[1]
    other = BLOCK.findall(read(several, f"stations/{OTHER_STATION}"))
    assert [plain(b) for b in other] == [
        f"A printed 2027 tide table for this station is sold on Amazon as {HARDCOVER}."
    ]
    links = {
        f.relative_to(several).as_posix(): AMAZON_A.findall(f.read_text(encoding="utf-8"))
        for f in several.rglob("*")
        if f.is_file() and f.suffix in SUFFIXES and AMAZON_A.search(f.read_text(encoding="utf-8"))
    }
    assert links == {PAGE: [URL, HARDCOVER_URL], OTHER_PAGE_PATH: [HARDCOVER_URL]}
    said = text_of(read(several, "privacy"))
    assert PRIVACY in said and said.count("Amazon") == PRIVACY.count("Amazon")
    assert problems(check_site, several, several_list) == []
    assert statement_problems(check_site, several) == []


def test_each_book_leaves_when_its_own_year_is_over(tmp_path: Path, on: Path, check_site: Any) -> None:
    """A page due two books in its list is due only the one whose year is
    not over; the build of a single 2027 booklet then has the right one."""
    mixed = write_list(
        tmp_path / "mixed.json",
        {STATION: [entry(), hardcover(year=2025, title="2025 Tide Tables: Guam")]},
    )
    want, _ = check_site.booklet_pages(on, booklets.load(mixed))
    assert [b.asin for b in want[PAGE]] == [ASIN]
    assert problems(check_site, on, mixed) == []
    built = build(tmp_path / "built", mixed)
    assert AMAZON_A.findall(read(built, f"stations/{STATION}")) == [URL]


@pytest.mark.parametrize(
    ("sabotage", "expect"),
    [
        ("drop the hardcover", f"{PAGE}: 1 booklet links, exactly 2 expected"),
        ("swap the order", f"{PAGE}: {HARDCOVER_URL} is not the booklet's address, {URL}"),
        ("drop it from the other station", f"{OTHER_PAGE_PATH}: 0 booklet links, exactly 1 expected"),
    ],
)
def test_check_site_catches_a_broken_page_of_several_books(
    several: Path, several_list: Path, tmp_path: Path, check_site: Any, sabotage: str, expect: str
) -> None:
    """Negative controls: each sabotage must change the build and be reported."""
    bad = tmp_path / "bad"
    shutil.copytree(several, bad)
    assert problems(check_site, bad, several_list) == []
    rel = OTHER_PAGE_PATH if sabotage == "drop it from the other station" else PAGE
    was = (bad / rel).read_text(encoding="utf-8")
    first, *rest = BLOCK.findall(was)
    if sabotage == "swap the order":
        now = was.replace(first + rest[0], rest[0] + first)
    elif sabotage == "drop the hardcover":
        now = was.replace(rest[0], "")
    else:
        now = was.replace(first, "")
    assert now != was  # the sabotage applied
    (bad / rel).write_text(now, encoding="utf-8")
    assert expect in problems(check_site, bad, several_list)


# The empty list


def test_an_empty_list_leaves_no_trace(off: Path, empty: Path, tmp_path: Path, check_site: Any) -> None:
    assert traces(off) == []
    assert TERMS_OFF in text_of(read(off, "terms"))
    assert problems(check_site, off, empty) == []
    # Guam has no booklet in the committed list, so the default build is the
    # same build, file for file.
    assert not any(station_id in (STATION, OTHER_STATION) for station_id in booklets.load())
    assert differing(off, build(tmp_path / "default", None, "--ga4-id", "G-TEST123")) == []


def test_the_empty_list_check_can_fail(off: Path, on: Path, empty: Path, tmp_path: Path, check_site: Any) -> None:
    """Negative control: put the sentence into an empty-list build and both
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
        f"{PAGE}: a booklet link on a page that is due none",
        f"{PAGE}: mentions amazon with no tag set",
    ]


# One listed booklet


def test_one_booklet_puts_one_link_on_one_page(off: Path, on: Path, listed: Path, check_site: Any) -> None:
    # Nothing but that station's page, the privacy and terms pages, and the
    # record of their fingerprints differs from the empty-list build.
    assert differing(off, on) == ["lastmod.json", "privacy/index.html", PAGE, "terms/index.html"]
    links = {
        f.relative_to(on).as_posix(): AMAZON_A.findall(f.read_text(encoding="utf-8"))
        for f in on.rglob("*")
        if f.is_file() and f.suffix in SUFFIXES and AMAZON_A.search(f.read_text(encoding="utf-8"))
    }
    assert links == {PAGE: [URL]}
    html = read(on, f"stations/{STATION}")
    blocks = BLOCK.findall(html)
    assert len(blocks) == 1
    assert plain(blocks[0]) == SENTENCE
    assert blocks[0].count("<a ") == 1
    assert f'<a href="{URL}" rel="{REL}">{TITLE}</a>' in blocks[0]
    for unwanted in ("&", "/ref", "data-ga", "<img"):
        assert unwanted not in blocks[0], unwanted
    # Amazon's disclosure, once, right after the sentence (0076).
    assert html.count(DISCLOSURE) == 1 and html[html.index(blocks[0]) + len(blocks[0]) :].lstrip().startswith(
        DISCLOSURE
    )
    # Take the sentence and the disclosure out and the page is the
    # empty-list page, byte for byte.
    assert html.replace(blocks[0], "").replace(DISCLOSURE, "") == read(off, f"stations/{STATION}")
    # After the tide tables and the app line, before the closing notes.
    last_day = html.rindex('<section class="day"')
    assert (
        html.index("</section>", last_day) < html.index('id="week"') < html.index(blocks[0]) < html.index('id="what"')
    )
    assert sorted(traces(on)) == sorted(["privacy/index.html", PAGE, "terms/index.html"])
    assert problems(check_site, on, listed) == []


def test_not_in_json_ld_or_the_files_beside_the_pages(on: Path) -> None:
    html = read(on, f"stations/{STATION}")
    for script in re.findall(r'<script type="application/ld\+json">.*?</script>', html, re.S):
        assert "amazon" not in script.lower() and ASIN not in script
    for name in ("sitemap.xml", "robots.txt", "lastmod.json", "llms.txt"):
        body = (on / name).read_text(encoding="utf-8")
        assert "amazon" not in body.lower() and ASIN not in body, name
    for rel in ("", "states/gu", "states/gu/guam", "king-tides", "es/king-tides", "about", f"stations/{OTHER_STATION}"):
        assert "amazon" not in read(on, rel).lower(), rel


def test_privacy_and_terms_say_so(on: Path, off: Path) -> None:
    privacy = read(on, "privacy")
    assert 'id="booklets"' in privacy and 'id="booklets"' not in read(off, "privacy")
    said = text_of(privacy)
    assert "sells on Amazon" in said
    assert "It is an affiliate link" in said and "this site sends nothing to Amazon" not in said
    assert "As an Amazon Associate I earn from qualifying purchases." in said
    assert "The link takes you to Amazon" in said
    assert AMAZON_A.findall(privacy) == []
    # A tagged link is not a display ad, as with the king-tide links (0016).
    assert "no accounts, no forms and no display ads." in said
    terms = text_of(read(on, "terms"))
    assert TERMS_ON in terms and terms.count("Amazon") == 1


def test_every_page_keeps_the_required_statements(on: Path, check_site: Any) -> None:
    assert statement_problems(check_site, on) == []
    html = read(on, f"stations/{STATION}")
    assert "They are predictions, not observed water levels, and not for navigation." in html
    assert "Tide Hours is not a NOAA product" in html and "NOAA CO-OPS" in html


def test_the_sentence_makes_no_claim(on: Path) -> None:
    copy = json.loads(booklets.COPY.read_text(encoding="utf-8"))
    built = BLOCK.search(read(on, f"stations/{STATION}"))
    assert built is not None
    for prose in (*copy.values(), plain(built.group(0))):
        assert FORBIDDEN.search(prose) is None, prose
    assert booklets.blocks(()) == []
    assert booklets.notice(False) is None


# The year


def test_shown_until_the_year_is_over() -> None:
    booklet = booklets.Booklet(ASIN, 2027, TITLE)
    assert booklets.shown(booklet, dt.date(2026, 11, 1))
    assert booklets.shown(booklet, dt.date(2027, 12, 31))
    assert not booklets.shown(booklet, dt.date(2028, 1, 1))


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
    tmp_path: Path, listed: Path, empty: Path, check_site: Any, now: str, date: str, shows: bool
) -> None:
    with_list = build(tmp_path / "listed", listed, now=now)
    assert f'data-station-date="{date}"' in read(with_list, f"stations/{STATION}")
    assert (AMAZON_A.findall(read(with_list, f"stations/{STATION}")) == [URL]) == shows
    want, undated = check_site.booklet_pages(with_list, booklets.load(listed))
    assert undated == [] and list(want) == ([PAGE] if shows else [])
    assert problems(check_site, with_list, listed) == []
    if not shows:
        # Nobody edited the list, and the build is the empty-list build again.
        assert traces(with_list) == []
        assert differing(with_list, build(tmp_path / "empty", empty, now=now)) == []


def test_check_site_catches_a_link_left_up_after_its_year(on: Path, tmp_path: Path, check_site: Any) -> None:
    """Negative control: the same build, checked against a list whose
    booklet's year is over on the page's date."""
    past = write_list(tmp_path / "past.json", {STATION: entry(year=2025, title="2025 Tide Tables: Apra Harbor")})
    due_now, _ = check_site.booklet_pages(on, booklets.load(past))
    assert due_now == {}  # the sabotage applied: the list no longer calls for the link
    assert f"{PAGE}: a booklet link on a page that is due none" in problems(check_site, on, past)


# Next to the affiliate switch


def test_with_the_affiliate_switch_on_too(both: Path, listed: Path, check_site: Any) -> None:
    assert problems(check_site, both, listed, TAG) == []
    assert check_site.check_print_shop(both, pages(both), SHOP) == []
    assert statement_problems(check_site, both) == []
    station = read(both, f"stations/{STATION}")
    assert AMAZON_A.findall(station) == [URL]  # the book's own tag, as with the switch off
    assert "gear_click" not in station and station.count("As an Amazon Associate") == 1
    searches = [htmllib.unescape(href) for href in AMAZON_A.findall(read(both, "king-tides"))]
    assert len(searches) == 4 and all(href.endswith(f"&tag={TAG}") for href in searches)
    terms = text_of(read(both, "terms"))
    assert TERMS_ALL in terms and terms.count("Amazon") == 1
    privacy = read(both, "privacy")
    assert 'id="affiliate"' in privacy and 'id="booklets"' in privacy and 'id="shop"' in privacy


def test_the_affiliate_switch_alone_is_unchanged(tmp_path: Path, empty: Path, check_site: Any) -> None:
    tagged = build(tmp_path / "tagged", empty, "--amazon-tag", TAG)
    assert TERMS_ON in text_of(read(tagged, "terms"))
    assert 'id="booklets"' not in read(tagged, "privacy")
    assert problems(check_site, tagged, empty, TAG) == []


# Negative controls for check_site

LINK = f'href="{URL}"'
END_OF_LINK = f'rel="{REL}">' + TITLE
NOT_THE_ADDRESS = f"is not the booklet's address, {URL}"
MISPLACED = f"{PAGE}: the booklet link is not between the tide tables and the closing notes"
NO_DISCLOSURE = f"{PAGE}: Amazon's disclosure is not once, word for word, right after the booklet links"
OTHER_PAGE = f"stations/{OTHER_STATION}/index.html"
JSON_LD_TYPE = '"@type": "WebPage"'
Sabotage = Callable[[str, str], str]  # (the file's text, the booklet sentence) -> the file's text, broken


def swap(old: str, new: str) -> Sabotage:
    return lambda text, block: text.replace(old, new)


def before(marker: str, addition: str | None = None) -> Sabotage:
    """Put `addition` (the booklet sentence, if None) in front of the first `marker`."""
    return lambda text, block: text.replace(marker, (addition or block) + marker, 1)


def move_before(marker: str) -> Sabotage:
    return lambda text, block: text.replace(block, "").replace(marker, block + marker, 1)


# name -> (the file to break, how, the problem check_site must report)
BROKEN: dict[str, tuple[str, Sabotage, str]] = {
    "missing": (PAGE, lambda text, block: text.replace(block, ""), f"{PAGE}: 0 booklet links, exactly 1 expected"),
    "repeated": (
        PAGE,
        lambda text, block: text.replace(block, block + block),
        f"{PAGE}: 2 booklet links, exactly 1 expected",
    ),
    "untagged": (PAGE, swap(LINK, f'href="{BARE}"'), f"{PAGE}: {BARE} {NOT_THE_ADDRESS}"),
    "another tag": (PAGE, swap(LINK, f'href="{BARE}?tag=other-20"'), f"{PAGE}: {BARE}?tag=other-20 {NOT_THE_ADDRESS}"),
    "tracking path": (
        PAGE,
        swap(LINK, f'href="{BARE}/ref=sr_1_1?tag={TAG}"'),
        f"{PAGE}: {BARE}/ref=sr_1_1?tag={TAG} {NOT_THE_ADDRESS}",
    ),
    "another book": (
        PAGE,
        swap(LINK, 'href="https://www.amazon.com/dp/B0OTHERONE"'),
        f"{PAGE}: https://www.amazon.com/dp/B0OTHERONE {NOT_THE_ADDRESS}",
    ),
    "plain rel": (
        PAGE,
        swap(END_OF_LINK, 'rel="noopener">' + TITLE),
        f"{PAGE}: {URL} rel is ['noopener']",
    ),
    "click event": (
        PAGE,
        swap(END_OF_LINK, f'rel="{REL}" data-ga-event="gear_click">' + TITLE),
        f"{PAGE}: the booklet link carries a click event",
    ),
    "second link": (
        PAGE,
        swap(f"{TITLE}</a>.</p>", f'{TITLE}</a>. <a href="/about/">About</a></p>'),
        f"{PAGE}: the booklet sentence has 2 links, exactly 1 expected",
    ),
    "no disclosure": (PAGE, swap(DISCLOSURE, ""), NO_DISCLOSURE),
    "disclosure reworded": (
        PAGE,
        swap(DISCLOSURE, DISCLOSURE.replace("qualifying purchases", "purchases")),
        NO_DISCLOSURE,
    ),
    "disclosure twice": (PAGE, swap(DISCLOSURE, DISCLOSURE + DISCLOSURE), NO_DISCLOSURE),
    "disclosure away from the links": (
        PAGE,
        lambda text, block: text.replace(DISCLOSURE, "", 1).replace("</main>", DISCLOSURE + "</main>", 1),
        NO_DISCLOSURE,
    ),
    "disclosure on another station": (
        OTHER_PAGE,
        before("</main>", DISCLOSURE),
        f"{OTHER_PAGE}: a booklet disclosure on a page that is due none",
    ),
    "before the tables": (PAGE, move_before('<section class="day"'), MISPLACED),
    "after the notes": (PAGE, move_before("</main>"), MISPLACED),
    "another station": (OTHER_PAGE, before("</main>"), f"{OTHER_PAGE}: a booklet link on a page that is due none"),
    "state page": (
        "states/gu/index.html",
        before("</main>"),
        "states/gu/index.html: a booklet link on a page that is due none",
    ),
    "extra link": (
        PAGE,
        before("</main>", f'<p><a href="{URL}" rel="noopener">Buy</a></p>'),
        f"{PAGE}: mentions amazon with no tag set",
    ),
    "json-ld": (
        PAGE,
        swap(JSON_LD_TYPE, f'{JSON_LD_TYPE}, "sameAs": "{URL}"'),
        f"{PAGE}: mentions amazon with no tag set",
    ),
    "privacy links": (
        "privacy/index.html",
        before("</main>", f'<p><a href="{URL}" rel="noopener">{TITLE}</a></p>'),
        "privacy/index.html: mentions amazon with no tag set",
    ),
    "about names it": (
        "about/index.html",
        before("</main>", "<p>Our booklets are sold on Amazon.</p>"),
        "about/index.html: mentions amazon with no tag set",
    ),
    "sitemap": (
        "sitemap.xml",
        before("</urlset>", f"<url><loc>{URL}</loc></url>"),
        "sitemap.xml: mentions amazon",
    ),
    "llms.txt": ("llms.txt", lambda text, block: f"{text}\n- [{TITLE}]({URL})\n", "llms.txt: mentions amazon"),
    "undated": (
        PAGE,
        lambda text, block: re.sub(r' data-station-date="[^"]*"', "", text),
        f"{PAGE}: no date to tell whether its booklet's year is over",
    ),
}

# The same where the affiliate switch is on, which is where a tag is most
# likely to be added to the booklet link by mistake.
BROKEN_TAGGED: dict[str, tuple[str, Sabotage, str]] = {
    "untagged": BROKEN["untagged"],
    "another tag": BROKEN["another tag"],
    "extra link": (
        PAGE,
        before("</main>", f'<p><a href="{URL}?tag={TAG}" rel="sponsored">Buy</a></p>'),
        f"{PAGE}: amazon link outside king-tides/",
    ),
    "json-ld": (PAGE, BROKEN["json-ld"][1], f"{PAGE}: amazon in JSON-LD"),
    "on the king-tide page": (
        "king-tides/index.html",
        before("</main>"),
        "king-tides/index.html: a booklet link on a page that is due none",
    ),
    "privacy links": (
        "privacy/index.html",
        before("</main>", f'<p><a href="{URL}" rel="noopener">{TITLE}</a></p>'),
        "privacy/index.html: amazon link outside king-tides/",
    ),
}


def break_and_check(check_site: Any, good: Path, bad: Path, listed: Path, tag: str, name: str) -> None:
    """Copy a good build, check it passes, apply one sabotage, assert that it
    changed a file, and assert check_site reports it."""
    rel, sabotage, expect = (BROKEN_TAGGED if tag else BROKEN)[name]
    shutil.copytree(good, bad)
    assert problems(check_site, bad, listed, tag) == []
    block = BLOCK.search((bad / PAGE).read_text(encoding="utf-8"))
    assert block is not None
    target = bad / rel
    was = target.read_text(encoding="utf-8")
    now = sabotage(was, block.group(0))
    assert now != was  # the sabotage applied
    target.write_text(now, encoding="utf-8")
    assert expect in problems(check_site, bad, listed, tag)


@pytest.mark.parametrize("name", sorted(BROKEN))
def test_check_site_catches_a_broken_booklet_build(
    on: Path, listed: Path, tmp_path: Path, check_site: Any, name: str
) -> None:
    """Negative controls: each sabotage must change the build and be reported."""
    break_and_check(check_site, on, tmp_path / "bad", listed, "", name)


@pytest.mark.parametrize("name", sorted(BROKEN_TAGGED))
def test_check_site_catches_a_broken_booklet_build_with_the_affiliate_switch_on(
    both: Path, listed: Path, tmp_path: Path, check_site: Any, name: str
) -> None:
    break_and_check(check_site, both, tmp_path / "bad", listed, TAG, name)
