"""State and region pages name the coast books of the stations they list
(docs/DECISIONS.md 0091), behind --hub-books: off by default, leaving the
pages and the privacy page as before; on, each coast book (one listed under
two or more stations) that a listed station shows on its own page, in the
page's order, with the tide calendars page's sentence, one tagged link,
and Amazon's disclosure once, right after the last one; a town's own
booklet stays on its station page. Negative controls prove each new
check_site rule can fail, each asserting its sabotage changed the page."""

from __future__ import annotations

import html as htmllib
import importlib.util
import re
from pathlib import Path
from typing import Any

import pytest

from tidehours import booklets, cli

NOW = "2026-12-20T11:20:00Z"
STATES = "CA,OR"
OR_CA_NORTH = ("B0HX2Q6K7Q", "2027 Tide Tables: Oregon and California North Coast")
NORCAL = ("B0HSKQZKBP", "2027 Tide Tables: Northern California Coast")
SOCAL = ("B0HV3Y2Q7D", "2027 Tide Tables: Southern California Coast")
SENTENCE = "A printed 2027 tide table for this coast is sold on Amazon as {title}."
REL = "sponsored nofollow noopener"
DISCLOSURE = '<p class="hub-book-disclosure">As an Amazon Associate I earn from qualifying purchases.</p>'
HUB_BOOK_P = re.compile(r'<p class="hub-book"[^>]*>.*?</p>', re.S)
PRIVACY_BOOKS = re.compile(r'<h2 id="booklets">(.*?)</h2>\s*<p>(.*?)</p>', re.S)


def build(out: Path, *extra: str) -> Path:
    assert cli.main(["--out", str(out), "--now", NOW, "--states", STATES, *extra]) == 0
    return out


@pytest.fixture(scope="module")
def on(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build(tmp_path_factory.mktemp("hub-on"), "--hub-books")


@pytest.fixture(scope="module")
def off(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build(tmp_path_factory.mktemp("hub-off"))


@pytest.fixture(scope="module")
def check_site() -> Any:
    path = Path(__file__).resolve().parent.parent / "scripts" / "check_site.py"
    spec = importlib.util.spec_from_file_location("check_site_for_hub_books", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8")


def plain(html: str) -> str:
    return htmllib.unescape(re.sub(r"<[^>]+>", "", html)).strip()


def hub_pages(root: Path) -> list[str]:
    return sorted(
        f.relative_to(root).as_posix() for f in (root / "states").rglob("index.html") if "hub-book" in f.read_text()
    )


def problems(check_site: Any, root: Path, rel: str, text: str | None = None) -> list[str]:
    want_books, _ = check_site.booklet_pages(root, booklets.load())
    due = check_site.hub_book_pages(root, booklets.load(), want_books)
    _, found = check_site._check_hub_books(rel, read(root, rel) if text is None else text, due.get(rel))
    return list(found)


def test_off_by_default_leaves_pages_and_privacy_as_before(off: Path) -> None:
    assert hub_pages(off) == []
    _, body = PRIVACY_BOOKS.findall(read(off, "privacy/index.html"))[0]
    assert "state and region pages" not in body


def test_state_page_names_its_coast_books_in_page_order(on: Path) -> None:
    page = read(on, "states/ca/index.html")
    blocks = HUB_BOOK_P.findall(page)
    assert [plain(b) for b in blocks] == [SENTENCE.format(title=t) for _, t in (OR_CA_NORTH, NORCAL, SOCAL)]
    for (asin, _), block in zip((OR_CA_NORTH, NORCAL, SOCAL), blocks, strict=True):
        assert f'href="https://www.amazon.com/dp/{asin}?tag=tidehours-20"' in block
        assert f'rel="{REL}"' in block
        assert "data-ga" not in block
    assert page.count(DISCLOSURE) == 1
    assert page[page.rfind(blocks[-1]) + len(blocks[-1]) :].lstrip().startswith(DISCLOSURE)
    assert page.rfind('<ul class="stations">') < page.find(blocks[0])


def test_region_pages_only_where_a_listed_station_has_a_coast_book(on: Path) -> None:
    listed = booklets.load()
    coast = booklets.coast_asins(listed)
    for f in (on / "states").rglob("index.html"):
        page = f.read_text(encoding="utf-8")
        ids = re.findall(
            r'href="/stations/([0-9A-Z]{7})/"', "".join(re.findall(r'<ul class="stations">(.*?)</ul>', page, re.S))
        )
        due = {b.asin for sid in ids for b in listed.get(sid, ()) if b.asin in coast}
        assert set(re.findall(r'data-hub-book="([^"]+)"', page)) == due, f
    assert "data-hub-book" in read(on, "states/ca/monterey-bay/index.html")
    assert any(
        "data-hub-book" not in read(on, p.relative_to(on).as_posix()) for p in (on / "states/ca").glob("*/index.html")
    )


def test_town_booklets_stay_on_station_pages(on: Path) -> None:
    town = {b.asin for books in booklets.load().values() for b in books} - booklets.coast_asins(booklets.load())
    assert town
    for rel in hub_pages(on):
        assert not set(re.findall(r'data-hub-book="([^"]+)"', read(on, rel))) & town


def test_privacy_names_state_and_region_pages(on: Path) -> None:
    _, body = PRIVACY_BOOKS.findall(read(on, "privacy/index.html"))[0]
    assert htmllib.unescape(body).startswith("Some station pages, some state and region pages, and ")


def test_hub_books_dedupes_in_order_and_needs_two_stations() -> None:
    a = booklets.Booklet("B0HSKQZKBP", 2027, "2027 Tide Tables: Northern California Coast")
    b = booklets.Booklet("B0HV3Y2Q7D", 2027, "2027 Tide Tables: Southern California Coast")
    town = booklets.Booklet("B0HRJ4XF7W", 2027, "2027 Tide Tables: Half Moon Bay")
    listed = {"1": (town, a), "2": (a,), "3": (b,), "4": (b,)}
    coast = booklets.coast_asins(listed)
    assert coast == {a.asin, b.asin}
    assert booklets.hub_books(["3", "1", "2", "4"], listed, coast) == (b, a)
    assert booklets.hub_books(["1"], {"1": ()}, coast) == ()


def test_check_site_passes_the_built_pages(on: Path, off: Path, check_site: Any) -> None:
    for rel in hub_pages(on):
        assert problems(check_site, on, rel) == [], rel
    assert (
        check_site._check_book_notice(
            on,
            check_site.booklet_pages(on, booklets.load())[0],
            False,
            "the tide calendars and posters page",
            True,
        )
        == []
    )


@pytest.mark.parametrize(
    ("sabotage", "expect"),
    [
        (lambda p: p.replace("tag=tidehours-20", "tag=other-20", 1), "is not the coast book's address"),
        (lambda p: p.replace(DISCLOSURE, "", 1), "disclosure is not once"),
        (lambda p: HUB_BOOK_P.sub("", p, count=1), "coast book sentences, exactly 3 expected"),
        (lambda p: p.replace('rel="sponsored nofollow noopener"', 'rel="noopener"', 1), "rel is"),
        (lambda p: p.replace("is sold on Amazon as", "is on sale at Amazon as", 1), "sentence reads"),
    ],
)
def test_check_site_catches_a_bad_sentence(on: Path, check_site: Any, sabotage: Any, expect: str) -> None:
    rel = "states/ca/index.html"
    before = read(on, rel)
    after = sabotage(before)
    assert after != before
    assert any(expect in p for p in problems(check_site, on, rel, after))


def test_check_site_catches_a_sentence_on_a_page_due_none(on: Path, check_site: Any) -> None:
    rel = next(
        p.relative_to(on).as_posix()
        for p in sorted((on / "states/ca").glob("*/index.html"))
        if "data-hub-book" not in p.read_text()
    )
    block = HUB_BOOK_P.findall(read(on, "states/ca/index.html"))[0]
    before = read(on, rel)
    after = before.replace("</main>", block + "\n" + DISCLOSURE + "</main>", 1)
    assert after != before
    found = problems(check_site, on, rel, after)
    assert any("on a page that is due none" in p for p in found)
