"""The West Coast king-tide pages name each state's printed tide table on
Amazon (docs/DECISIONS.md 0084): the tide calendars page's sentence (0075)
on the California, Oregon and Washington calendars and on each state line
of the English king-tide page, with Tide Hours' Associates tag and rel
(0076), and Amazon's disclosure once on each page; not on the Spanish page,
the Maine or Massachusetts calendars, or the king-tide page while the
affiliate block is on. An empty list leaves them as before. Negative
controls prove each new check_site rule can fail, each asserting its
sabotage changed the build."""

from __future__ import annotations

import functools
import importlib.util
import json
import re
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from tidehours import booklets, catalog, cli

NOW = "2026-11-01T11:20:00Z"
NORCAL = ("B0HSKQZKBP", "2027 Tide Tables: Northern California Coast")
WA_OR = ("B0HRTYK4FR", "2027 Tide Tables: Washington and Oregon Coast")
BOOK_OF = {"california": NORCAL, "oregon": WA_OR, "washington": WA_OR}
HUB = "king-tides/index.html"
REL = "sponsored nofollow noopener"
DISCLOSURE = "As an Amazon Associate I earn from qualifying purchases."
KING_DISCLOSURE = f'<p class="king-book-disclosure">{DISCLOSURE}</p>'
FORBIDDEN = re.compile(r"\b(best|top|only|first|cheap|deals?|rated|official|sale|now|today)\b|[$%★]", re.I)


def sentence(tag: str, asin: str, title: str) -> str:
    return (
        f'<{tag} class="king-book" data-king-book="{asin}">A printed 2027 tide table for this coast is sold on '
        f'Amazon as <a href="https://www.amazon.com/dp/{asin}?tag=tidehours-20" rel="{REL}">{title}</a>.</{tag}>'
    )


def build(out: Path, *extra: str) -> Path:
    assert cli.main(["--out", str(out), "--now", NOW, "--states", "GU", *extra]) == 0
    return out


@functools.cache
def the_catalog() -> catalog.Catalog:
    return catalog.load()


@pytest.fixture(scope="module", autouse=True)
def king_books_on() -> Iterator[None]:
    """tests/conftest.py turns the king-tide books off for other tests."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(booklets, "KING_STATES", ("WA", "OR", "CA"))
        yield


@pytest.fixture(scope="module")
def check_site() -> Any:
    path = Path(__file__).resolve().parent.parent / "scripts" / "check_site.py"
    spec = importlib.util.spec_from_file_location("check_site_for_king_books", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def committed(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build(tmp_path_factory.mktemp("committed"))


@pytest.fixture(scope="module")
def empty_list(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("lists") / "empty.json"
    path.write_text(json.dumps({"books": {}}), encoding="utf-8")
    return path


def read(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8")


def problems(check_site: Any, root: Path, state_books: Path | None = None, tag: str = "") -> list[str]:
    king, found = check_site.king_book_pages(root, the_catalog(), booklets.load_states(state_books), tag)
    html = sorted(root.rglob("*.html"))
    want, undated = check_site.booklet_pages(root, booklets.load())
    found += undated + check_site.check_affiliate(root, html, tag, want, False, {}, king)
    return list(found)


def test_each_west_coast_calendar_names_its_book_once(committed: Path, check_site: Any) -> None:
    for state, (asin, title) in BOOK_OF.items():
        text = read(committed, f"king-tides/{state}/index.html")
        want = sentence("p", asin, title)
        assert text.count(want) == 1, state
        assert text.count(DISCLOSURE) == 1 and text.index(want) + len(want) + 1 == text.index(KING_DISCLOSURE)
        assert text.index('id="kt-safety"') < text.index(want) < text.index("data-kt-cal-month=")
        assert "data-ga" not in want and not FORBIDDEN.search(want)
    for state in ("maine", "massachusetts"):
        assert "amazon" not in read(committed, f"king-tides/{state}/index.html").lower(), state
    assert problems(check_site, committed) == []


def test_each_state_line_on_the_king_tide_page_names_its_book(committed: Path) -> None:
    text = read(committed, HUB)
    lines = dict(re.findall(r'<li><a href="#kt-(WA|OR|CA)">(.*?)</li>', text, re.S))
    assert set(lines) == {"WA", "OR", "CA"}
    for code, (asin, title) in {"WA": WA_OR, "OR": WA_OR, "CA": NORCAL}.items():
        assert lines[code].count(sentence("span", asin, title)) == 1, code
    assert text.count(DISCLOSURE) == 1 and text.count(KING_DISCLOSURE) == 1
    assert re.search(r"</li>\s*</ul>\s*" + re.escape(KING_DISCLOSURE), text)
    assert "amazon" not in text.split("<main", 1)[0].lower()  # not in the title, description or JSON-LD
    assert "amazon" not in read(committed, "es/king-tides/index.html").lower()
    for name in ("sitemap.xml", "robots.txt", "llms.txt"):
        assert "amazon" not in read(committed, name).lower(), name


def test_with_the_affiliate_block_the_king_tide_page_has_no_book(tmp_path: Path, check_site: Any) -> None:
    root = build(tmp_path / "on", "--amazon-tag", "tidehours-20")
    text = read(root, HUB)
    assert "king-book" not in text and text.count(DISCLOSURE) == 1
    assert read(root, "king-tides/oregon/index.html").count(sentence("p", *WA_OR)) == 1
    assert problems(check_site, root, tag="tidehours-20") == []


def test_an_empty_list_leaves_the_pages_as_before(tmp_path: Path, empty_list: Path, check_site: Any) -> None:
    root = build(tmp_path / "none", "--state-books", str(empty_list))
    for rel in (HUB, *(f"king-tides/{s}/index.html" for s in BOOK_OF)):
        text = read(root, rel)
        assert "king-book" not in text and "amazon" not in text.lower(), rel
    assert problems(check_site, root, empty_list) == []


Sabotage = Callable[[str], str]
CA = "king-tides/california/index.html"
CA_SENTENCE = sentence("p", *NORCAL)
CA_LINK = f'<a href="https://www.amazon.com/dp/{NORCAL[0]}?tag=tidehours-20" rel="{REL}">'
NOT_ONCE = "Amazon's disclosure is not once, word for word, with the king-tide book"
BROKEN: dict[str, tuple[str, Sabotage, str]] = {
    "no sentence": (CA, lambda t: t.replace(CA_SENTENCE, "", 1), "exactly 1 expected"),
    "other words": (CA, lambda t: t.replace("for this coast", "for the best coast", 1), "reads"),
    "an untagged address": (
        CA,
        lambda t: t.replace(CA_LINK, CA_LINK.replace("?tag=tidehours-20", ""), 1),
        "is not the book's address",
    ),
    "a plain rel": (CA, lambda t: t.replace(CA_LINK, CA_LINK.replace(REL, "noopener"), 1), "rel is"),
    "a click event": (CA, lambda t: t.replace(CA_LINK, CA_LINK.replace("<a ", '<a data-ga-event="x" '), 1), "click"),
    "no disclosure": (CA, lambda t: t.replace(KING_DISCLOSURE, "", 1), NOT_ONCE),
    "the disclosure twice": (CA, lambda t: t.replace(KING_DISCLOSURE, KING_DISCLOSURE * 2, 1), NOT_ONCE),
    "the disclosure apart": (
        CA,
        lambda t: t.replace(KING_DISCLOSURE, "", 1).replace("</main>", KING_DISCLOSURE + "</main>", 1),
        "not right after the sentence",
    ),
    "after the months": (
        CA,
        lambda t: t.replace(CA_SENTENCE + "\n" + KING_DISCLOSURE, "", 1).replace(
            "</main>", CA_SENTENCE + "\n" + KING_DISCLOSURE + "</main>", 1
        ),
        "not between the safety box and the months",
    ),
    "a line's sentence missing": (
        HUB,
        lambda t: t.replace("<br>" + sentence("span", *NORCAL), "", 1),
        "0 book sentences on the CA line",
    ),
    "a sentence outside the lines": (
        HUB,
        lambda t: t.replace(KING_DISCLOSURE, sentence("span", *NORCAL) + KING_DISCLOSURE, 1),
        "outside a state line",
    ),
    "on the Spanish page": (
        "es/king-tides/index.html",
        lambda t: t.replace("</main>", CA_SENTENCE + "</main>", 1),
        "on a page that is due none",
    ),
    "on the Maine calendar": (
        "king-tides/maine/index.html",
        lambda t: t.replace("</main>", CA_SENTENCE + KING_DISCLOSURE + "</main>", 1),
        "on a page that is due none",
    ),
}


@pytest.mark.parametrize("name", sorted(BROKEN))
def test_check_site_catches_it(name: str, committed: Path, tmp_path: Path, check_site: Any) -> None:
    rel, sabotage, expect = BROKEN[name]
    bad = tmp_path / "site"
    shutil.copytree(committed, bad)
    was = read(bad, rel)
    now = sabotage(was)
    assert now != was  # the sabotage applied
    (bad / rel).write_text(now, encoding="utf-8")
    found = problems(check_site, bad)
    assert any(expect in p for p in found), found
