"""The tide calendars page names each state's printed tide table on Amazon
(docs/DECISIONS.md 0075): the committed list is the owner's live books; a
bad list is refused; under each listed state's section, after its list of
towns, one sentence with one link carrying Tide Hours' Associates tag, and
Amazon's disclosure once before the first state (0076); nowhere else; the
privacy page names the page; an empty list leaves the page and the privacy page as
before; a book leaves when its year is over. Negative controls prove each
new check_site rule can fail, each asserting its sabotage changed the build.

The test ASIN below is made up. It lives only in lists a test writes to a
temporary directory; the committed list holds real ones."""

from __future__ import annotations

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

from tidehours import booklets, calendars, catalog, cli, posters

NOW = "2026-11-01T11:20:00Z"
SHOP = "https://www.etsy.com/shop/TideHours"
STATES = "ME,WA"
HUB = "tide-calendars/index.html"
# The committed list, as the owner asked for it on 2026-12-08: one regional
# hardcover per state, live books only.
NORCAL = ("B0HSKQZKBP", "2027 Tide Tables: Northern California Coast")
CAROLINAS = ("B0HV2V8NMK", "2027 Tide Tables: North and South Carolina Coast")
WA_OR = ("B0HRTYK4FR", "2027 Tide Tables: Washington and Oregon Coast")
MAINE = ("B0HRP6Z64Q", "2027 Tide Tables: Maine Coast")
MASSACHUSETTS = ("B0HRTG9CCK", "2027 Tide Tables: Massachusetts")
GA_FL = ("B0HSKSRJFT", "2027 Tide Tables: Georgia and Florida Atlantic Coast")
NJ_DE_MD = ("B0HT7QZKP9", "2027 Tide Tables: New Jersey, Delaware and Maryland")
COMMITTED = {
    "CA": NORCAL,
    "WA": WA_OR,
    "OR": WA_OR,
    "ME": MAINE,
    "MA": MASSACHUSETTS,
    "GA": GA_FL,
    "FL": GA_FL,
    "NJ": NJ_DE_MD,
    "DE": NJ_DE_MD,
    "MD": NJ_DE_MD,
    "NC": CAROLINAS,
    "SC": CAROLINAS,
}
SENTENCE = "A printed 2027 tide table for this coast is sold on Amazon as {title}."
REL = "sponsored nofollow noopener"
DISCLOSURE = '<p class="state-book-disclosure">As an Amazon Associate I earn from qualifying purchases.</p>'
PRIVACY_WITH_PAGE = (
    "Some station pages, and the tide calendars and posters page, link to printed tide tables that Tide Hours "
    "publishes and sells on Amazon. They are affiliate links: if you buy something after following one, this site "
    "earns a commission, and it costs you nothing extra. As an Amazon Associate I earn from qualifying purchases. A "
    "link takes you to Amazon, where Amazon's own privacy notice applies."
)
PRIVACY_STATIONS_ONLY = (
    "Some station pages link to a printed tide table for that station, which Tide Hours publishes and sells on "
    "Amazon. It is an affiliate link: if you buy something after following it, this site earns a commission, and "
    "it costs you nothing extra. As an Amazon Associate I earn from qualifying purchases. The link takes you to "
    "Amazon, where Amazon's own privacy notice applies."
)
STATE_BOOK_P = re.compile(r'<p class="state-book"[^>]*>.*?</p>', re.S)
AMAZON_A = re.compile(r'<a\b[^>]*href="(https?://[^"]*amazon\.[^"]*)"[^>]*>', re.I)
SECTION = re.compile(r'<section aria-labelledby="p-([a-z]+)">(.*?)</section>', re.S)
PRIVACY_BOOKS = re.compile(r'<h2 id="booklets">(.*?)</h2>\s*<p>(.*?)</p>', re.S)
# The standing wording rules for book and shop copy (0051), and no claim,
# price or urgency.
FORBIDDEN = re.compile(
    r"\b(fish\w*|boat\w*|surf\w*|swim\w*|div(?:e|ing)|clam\w*|tide.?pools?|best|top|only|first|cheap|deals?|"
    r"rated|official|sale|now|today)\b|[$%★]",
    re.I,
)
TEST_ASIN = "B0TESTTEST"


def write_books(path: Path, entries: Any) -> Path:
    path.write_text(json.dumps({"books": entries}), encoding="utf-8")
    return path


def build(out: Path, *extra: str, now: str = NOW, states: str = STATES) -> Path:
    assert cli.main(["--out", str(out), "--now", now, "--states", states, "--print-shop-url", SHOP, *extra]) == 0
    return out


@functools.cache
def the_catalog() -> catalog.Catalog:
    return catalog.load()


@pytest.fixture(scope="module")
def check_site() -> Any:
    path = Path(__file__).resolve().parent.parent / "scripts" / "check_site.py"
    spec = importlib.util.spec_from_file_location("check_site_for_calendar_books", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def committed(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build(tmp_path_factory.mktemp("committed"))


@pytest.fixture(scope="module")
def empty_list(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return write_books(tmp_path_factory.mktemp("lists") / "empty.json", {})


@pytest.fixture(scope="module")
def empty(tmp_path_factory: pytest.TempPathFactory, empty_list: Path) -> Path:
    return build(tmp_path_factory.mktemp("empty"), "--state-books", str(empty_list))


def read(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8")


def plain(html: str) -> str:
    return htmllib.unescape(re.sub(r"<[^>]+>", "", html)).strip()


def pages(root: Path) -> list[Path]:
    return sorted(root.rglob("*.html"))


def problems(check_site: Any, root: Path, state_books: Path | None = None) -> list[str]:
    """What check_site's main does for Amazon and the privacy page's book
    section, with the committed station, calendar and poster lists."""
    cat = the_catalog()
    want_books, undated = check_site.booklet_pages(root, booklets.load())
    want_calendars, more = check_site.calendar_pages(root, calendars.load())
    undated += more
    want_posters, more = check_site.poster_pages(root, posters.load())
    undated += more
    due, more = check_site.state_book_sections(
        root, cat, booklets.load_states(state_books), want_calendars, want_posters
    )
    found: list[str] = undated + more
    found += check_site.check_affiliate(root, pages(root), "", want_books, False, due)
    page_name = "the tide calendars and posters page" if due else None
    found += check_site._check_book_notice(root, want_books, False, page_name)
    found += check_site.check_printables(root, pages(root), cat, want_calendars, want_posters)
    return found


# The list


def test_the_committed_list_is_the_owners_live_books() -> None:
    listed = booklets.load_states(states=tuple(catalog.STATE_NAMES))
    assert {code: (b.asin, b.title) for code, b in listed.items()} == COMMITTED
    assert {b.year for b in listed.values()} == {2027}
    # A book that is also on station pages has the same title there.
    on_stations = {b.asin: b.title for books in booklets.load().values() for b in books}
    for b in listed.values():
        assert on_stations.get(b.asin, b.title) == b.title


def test_the_sentence_makes_no_claim_and_uses_no_barred_word() -> None:
    frame = json.loads((Path(booklets.COPY)).read_text(encoding="utf-8"))
    for key in ("stateBefore", "privacyPages"):
        assert not FORBIDDEN.search(frame[key]), key
    for _, title in COMMITTED.values():
        assert not FORBIDDEN.search(title)


@pytest.mark.parametrize(
    ("entries", "message"),
    [
        ({"ca": {"asin": TEST_ASIN, "year": 2027, "title": "2027 Tide Tables: Test"}}, "not a state code"),
        ({"XX": {"asin": TEST_ASIN, "year": 2027, "title": "2027 Tide Tables: Test"}}, "not a state code"),
        ({"ME": {"asin": "B0BAD", "year": 2027, "title": "2027 Tide Tables: Test"}}, "not an ASIN"),
        ({"ME": {"asin": TEST_ASIN, "year": 2027, "title": "Best 2027 Tide Tables"}}, "not a title"),
        ({"ME": {"asin": TEST_ASIN, "year": 2026, "title": "2027 Tide Tables: Test"}}, "not a title"),
        ({"ME": {"asin": TEST_ASIN, "year": 2027, "title": "2027 Tide Tables: Test", "price": 1}}, "exactly asin"),
        # The Maine Coast book under another title than the station list's.
        ({"ME": {"asin": MAINE[0], "year": 2027, "title": "2027 Tide Tables: Maine"}}, "two years or titles"),
        (
            {
                "ME": {"asin": TEST_ASIN, "year": 2027, "title": "2027 Tide Tables: Test"},
                "MA": {"asin": TEST_ASIN, "year": 2027, "title": "2027 Tide Tables: Other"},
            },
            "two years or titles",
        ),
    ],
)
def test_a_bad_list_is_refused(tmp_path: Path, entries: Any, message: str) -> None:
    path = write_books(tmp_path / "bad.json", entries)
    with pytest.raises(ValueError, match=message):
        booklets.load_states(path, states=tuple(catalog.STATE_NAMES))
    with pytest.raises(SystemExit, match="state books"):
        cli.main(["--out", str(tmp_path / "s"), "--now", NOW, "--states", "GU", "--state-books", str(path)])


def test_a_list_that_is_not_an_object_of_books_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"booklets": {}}), encoding="utf-8")
    with pytest.raises(ValueError, match="expected"):
        booklets.load_states(path)


# The page


def test_each_listed_state_has_its_one_sentence_after_its_towns(committed: Path, check_site: Any) -> None:
    text = read(committed, HUB)
    sections = dict(SECTION.findall(text))
    assert set(sections) == {"me", "wa"}
    for code, body in sections.items():
        asin, title = COMMITTED[code.upper()]
        found = STATE_BOOK_P.findall(body)
        assert len(found) == 1, code
        assert plain(found[0]) == SENTENCE.format(title=title)
        assert body.index("</ul>") < body.index(found[0])
        href = f"https://www.amazon.com/dp/{asin}?tag=tidehours-20"
        assert f'<a href="{href}" rel="{REL}">{htmllib.escape(title)}</a>' in found[0]
        assert "data-ga" not in found[0] and "&" not in found[0]
    # Amazon's disclosure, once, before the first state section (0076).
    assert text.count(DISCLOSURE) == 1 and text.index(DISCLOSURE) < text.index('<section aria-labelledby="p-')
    assert problems(check_site, committed) == []


def test_amazon_is_linked_only_from_station_pages_and_this_page(committed: Path) -> None:
    for f in pages(committed):
        rel = f.relative_to(committed).as_posix()
        hrefs = AMAZON_A.findall(f.read_text(encoding="utf-8"))
        if rel == HUB:
            want = [f"https://www.amazon.com/dp/{COMMITTED[c][0]}?tag=tidehours-20" for c in ("ME", "WA")]
            assert sorted(hrefs) == sorted(want)
        elif not rel.startswith("stations/"):
            assert hrefs == [], rel
    for name in ("sitemap.xml", "robots.txt", "lastmod.json", "llms.txt"):
        f = committed / name
        assert not f.exists() or "amazon" not in f.read_text(encoding="utf-8").lower(), name
    head = read(committed, HUB).split("<main", 1)[0]
    assert "amazon" not in head.lower()  # not in the title, description or JSON-LD


def test_the_privacy_page_names_the_page(committed: Path, empty: Path) -> None:
    found = PRIVACY_BOOKS.findall(read(committed, "privacy/index.html"))
    assert [(h, htmllib.unescape(p)) for h, p in found] == [("Book links", PRIVACY_WITH_PAGE)]
    before = PRIVACY_BOOKS.findall(read(empty, "privacy/index.html"))
    assert [(h, htmllib.unescape(p)) for h, p in before] == [("Booklet links", PRIVACY_STATIONS_ONLY)]


def test_an_empty_list_changes_nothing_but_this_page_and_privacy(
    committed: Path, empty: Path, empty_list: Path, check_site: Any
) -> None:
    assert not STATE_BOOK_P.search(read(empty, HUB)) and "state-book-disclosure" not in read(empty, HUB)
    assert problems(check_site, empty, empty_list) == []
    names = {f.relative_to(r).as_posix() for r in (committed, empty) for f in r.rglob("*") if f.is_file()}
    differ = sorted(n for n in names if (committed / n).read_bytes() != (empty / n).read_bytes())
    assert differ == sorted([HUB, "lastmod.json", "privacy/index.html"])


def test_a_book_leaves_when_its_year_is_over(tmp_path: Path, check_site: Any) -> None:
    listed = write_books(
        tmp_path / "old.json", {"ME": {"asin": TEST_ASIN, "year": 2026, "title": "2026 Tide Tables: Maine Coast"}}
    )
    during = build(tmp_path / "during", "--state-books", str(listed), states="ME")
    assert len(STATE_BOOK_P.findall(read(during, HUB))) == 1
    assert problems(check_site, during, listed) == []
    after = build(tmp_path / "after", "--state-books", str(listed), states="ME", now="2027-01-02T11:20:00Z")
    assert not STATE_BOOK_P.search(read(after, HUB)) and "state-book-disclosure" not in read(after, HUB)
    assert problems(check_site, after, listed) == []


# Negative controls

Sabotage = Callable[[str], str]


def swap(old: str, new: str, count: int = 1) -> Sabotage:
    return lambda text: text.replace(old, new, count)


WA_LINK = f'<a href="https://www.amazon.com/dp/{WA_OR[0]}?tag=tidehours-20" rel="{REL}">'
NO_DISCLOSURE = "Amazon's disclosure is not once, word for word, before the first state section"
BROKEN: dict[str, tuple[str, Sabotage, str]] = {
    "a sentence missing": (HUB, lambda t: STATE_BOOK_P.sub("", t, count=1), "exactly 1 expected"),
    "an untagged address": (
        HUB,
        swap(WA_LINK, f'<a href="https://www.amazon.com/dp/{WA_OR[0]}" rel="{REL}">'),
        "is not the book's address",
    ),
    "another tag": (
        HUB,
        swap(WA_LINK, f'<a href="https://www.amazon.com/dp/{WA_OR[0]}?tag=x-20" rel="{REL}">'),
        "is not the book's address",
    ),
    "another book's address": (
        HUB,
        swap(WA_LINK, f'<a href="https://www.amazon.com/dp/{MAINE[0]}?tag=tidehours-20" rel="{REL}">'),
        "is not the book's address",
    ),
    "a click event": (HUB, swap(WA_LINK, WA_LINK.replace("<a ", '<a data-ga-event="book_click" ')), "click event"),
    "a plain rel": (HUB, swap(WA_LINK, WA_LINK.replace(REL, "noopener")), "rel is"),
    "no disclosure": (HUB, swap(DISCLOSURE, ""), NO_DISCLOSURE),
    "the disclosure reworded": (HUB, swap(DISCLOSURE, DISCLOSURE.replace("qualifying ", "")), NO_DISCLOSURE),
    "the disclosure twice": (HUB, swap(DISCLOSURE, DISCLOSURE + DISCLOSURE), NO_DISCLOSURE),
    "the disclosure after the states": (
        HUB,
        lambda t: t.replace(DISCLOSURE, "", 1).replace("</main>", DISCLOSURE + "</main>", 1),
        NO_DISCLOSURE,
    ),
    "the disclosure on another page": (
        "about/index.html",
        swap("</main>", DISCLOSURE + "</main>"),
        "a state book disclosure off the tide calendars page",
    ),
    "other words": (HUB, swap("for this coast", "for the best coast"), "reads"),
    "before the list": (
        HUB,
        lambda t: re.sub(
            r"(<ul class=\"printables\">.*?</ul>)(\s*)(<p class=\"state-book\".*?</p>)",
            r"\3\2\1",
            t,
            count=1,
            flags=re.S,
        ),
        "comes before the section's list",
    ),
    "a sentence on another page": (
        "about/index.html",
        swap(
            "</main>",
            f'<p class="state-book" data-state-book="{WA_OR[0]}">x {WA_LINK}y</a>.</p></main>',
        ),
        "off the tide calendars page",
    ),
    "the privacy page's old words": (
        "privacy/index.html",
        swap(
            htmllib.escape(PRIVACY_WITH_PAGE).replace("&#x27;", "&#39;"),
            htmllib.escape(PRIVACY_STATIONS_ONLY).replace("&#x27;", "&#39;"),
        ),
        "the book section is",
    ),
}


@pytest.mark.parametrize("name", sorted(BROKEN))
def test_check_site_catches_a_broken_book_sentence(name: str, committed: Path, tmp_path: Path, check_site: Any) -> None:
    rel, sabotage, expect = BROKEN[name]
    bad = tmp_path / "site"
    shutil.copytree(committed, bad)
    was = read(bad, rel)
    now = sabotage(was)
    assert now != was  # the sabotage applied
    (bad / rel).write_text(now, encoding="utf-8")
    found = problems(check_site, bad)
    assert any(expect in p for p in found), found
