"""The tide calendars page says it has printed tide tables
(docs/DECISIONS.md 0086): while a state shows a book, its title and
description name them, and one sentence before the first state says so,
with Amazon's disclosure right after it. With no book, the page is as
before. Negative controls prove each new check_site rule can fail, each
asserting its sabotage changed the build."""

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
HUB = "tide-calendars/index.html"
TITLE = "<title>2027 tide tables, tide calendars and posters | Tide Hours</title>"
OLD_TITLE = "<title>Printable 2027 tide calendars and posters | Tide Hours</title>"
DESCRIPTION = (
    "Printed 2027 tide tables by coast, and printable tide calendars and posters for one town each, listed by state "
    "with links to each town's tide times."
)
OLD_DESCRIPTION = (
    "Printable 2027 tide calendars and posters from Tide Hours, one town each, listed by state, with links to each "
    "town's tide times and its Etsy listing."
)
INTRO = (
    '<p class="state-books-intro">Tide Hours also sells printed 2027 tide tables as books on Amazon, each named '
    "under its state below.</p>"
)
DISCLOSURE = '<p class="state-book-disclosure">As an Amazon Associate I earn from qualifying purchases.</p>'
META_DESCRIPTION = re.compile(r'<meta name="description" content="([^"]*)">')
FORBIDDEN = re.compile(r"\b(best|top|only|first|cheap|deals?|rated|official|sale|now|today)\b|[$%★]", re.I)


def build(out: Path, *extra: str) -> Path:
    assert cli.main(["--out", str(out), "--now", NOW, "--states", "ME,WA", "--print-shop-url", SHOP, *extra]) == 0
    return out


@functools.cache
def the_catalog() -> catalog.Catalog:
    return catalog.load()


@pytest.fixture(scope="module")
def check_site() -> Any:
    path = Path(__file__).resolve().parent.parent / "scripts" / "check_site.py"
    spec = importlib.util.spec_from_file_location("check_site_for_calendar_books_intro", path)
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


def problems(check_site: Any, root: Path, state_books: Path | None = None) -> list[str]:
    cat = the_catalog()
    want_books, undated = check_site.booklet_pages(root, booklets.load())
    cal, more = check_site.calendar_pages(root, calendars.load())
    pos, most = check_site.poster_pages(root, posters.load())
    due, last = check_site.state_book_sections(root, cat, booklets.load_states(state_books), cal, pos)
    html = sorted(root.rglob("*.html"))
    found: list[str] = undated + more + most + last
    found += check_site.check_affiliate(root, html, "", want_books, False, due)
    found += check_site.check_printables(root, html, cat, cal, pos, None, due)
    return found


def test_the_page_says_it_has_printed_tide_tables(committed: Path, check_site: Any) -> None:
    text = read(committed, HUB)
    assert text.count(TITLE) == 1
    assert [htmllib.unescape(d) for d in META_DESCRIPTION.findall(text)] == [DESCRIPTION]
    assert text.count(INTRO) == 1 and text.count(DISCLOSURE) == 1
    # The disclosure sits right after the sentence, before the first state.
    assert text.index(INTRO) + len(INTRO) + 1 == text.index(DISCLOSURE)
    assert text.index(DISCLOSURE) < text.index('<section aria-labelledby="p-')
    # Amazon is named in the sentence, not in the title or description (0075).
    assert "amazon" not in text.split("<main", 1)[0].lower()
    # The lengths a search shows (as tests/test_printables.py holds).
    assert len(TITLE) - len("<title></title>") <= 60 and len(DESCRIPTION) <= 155
    for words in (TITLE, DESCRIPTION, INTRO):
        assert not FORBIDDEN.search(words), words
    assert problems(check_site, committed) == []


def test_with_no_book_the_page_is_as_before(tmp_path: Path, empty_list: Path, check_site: Any) -> None:
    root = build(tmp_path / "none", "--state-books", str(empty_list))
    text = read(root, HUB)
    assert OLD_TITLE in text and [htmllib.unescape(d) for d in META_DESCRIPTION.findall(text)] == [OLD_DESCRIPTION]
    assert "state-books-intro" not in text and "state-book-disclosure" not in text
    assert problems(check_site, root, empty_list) == []


def test_books_of_two_years_name_no_year() -> None:
    two = [
        booklets.Booklet("B0TESTTEST", 2027, "2027 Tide Tables: A"),
        booklets.Booklet("B0TESTTES2", 2028, "2028 Tide Tables: B"),
    ]
    assert booklets.state_intro(two) == (
        "Tide Hours also sells printed tide tables as books on Amazon, each named under its state below."
    )
    assert booklets.state_intro([]) is None


def attr(words: str) -> str:
    return htmllib.escape(words).replace("&#x27;", "&#39;")


Sabotage = Callable[[str], str]
BROKEN: dict[str, tuple[str, Sabotage, str]] = {
    "the old title": (HUB, lambda t: t.replace(TITLE, OLD_TITLE, 1), "title"),
    "the old description": (
        HUB,
        lambda t: t.replace(attr(DESCRIPTION), attr(OLD_DESCRIPTION), 1),
        "description",
    ),
    "no sentence": (HUB, lambda t: t.replace(INTRO, "", 1), "opening sentence is not once"),
    "other words": (HUB, lambda t: t.replace(INTRO, INTRO.replace("also sells", "sells"), 1), "opening sentence"),
    "the sentence twice": (HUB, lambda t: t.replace(INTRO, INTRO + "\n" + INTRO, 1), "opening sentence is not once"),
    "the disclosure apart from it": (
        HUB,
        lambda t: t.replace(INTRO + "\n" + DISCLOSURE, DISCLOSURE + "\n" + INTRO, 1),
        "not right after the state books' opening sentence",
    ),
    "the sentence on another page": (
        "about/index.html",
        lambda t: t.replace("</main>", INTRO + "</main>", 1),
        "opening sentence off the tide calendars page",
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
