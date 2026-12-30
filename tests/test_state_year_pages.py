"""A state's year at a glance (docs/DECISIONS.md 0090).

What check_site enforces (src/tidehours/stateyearcheck.py) is run on a
California and New Hampshire build: California has twelve year pages, New
Hampshire one, so only California gets a state year page. Every rule has a
sabotage that must make it fail.
"""

from __future__ import annotations

import importlib.util
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from tidehours import booklets, calendars, catalog, cli, stateyear, stateyearcheck, yearpage

NOW = "2026-12-19T11:20:00Z"
CA = stateyear.path("CA")
HALF_MOON_BAY = "9414131"  # two books and a calendar
ROW = re.compile(r'<tr data-station="([0-9A-Z]{7})">(.*?)</tr>', re.S)


@pytest.fixture(scope="module")
def on(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("state-year-on")
    args = ["--out", str(out), "--now", NOW, "--states", "CA,NH", "--year-pages", "--state-year-pages"]
    assert cli.main(args) == 0
    return out


@pytest.fixture(scope="module")
def off(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("state-year-off")
    assert cli.main(["--out", str(out), "--now", NOW, "--states", "CA,NH", "--year-pages"]) == 0
    return out


@pytest.fixture(scope="module")
def check_site() -> Any:
    path = Path(__file__).resolve().parent.parent / "scripts" / "check_site.py"
    spec = importlib.util.spec_from_file_location("check_site_for_state_year_pages", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def problems(check_site: Any, root: Path, on: bool = True) -> list[str]:
    books, _ = check_site.booklet_pages(root, booklets.load())
    cals, _ = check_site.calendar_pages(root, calendars.load())
    found: list[str] = stateyearcheck.check(root, catalog.load(), on, check_site.year_due(books, cals))
    html = sorted(root.rglob("*.html"))
    # No Amazon or Etsy link of its own: the town's year page carries them.
    found += [
        p
        for p in check_site.check_affiliate(root, html, "", check_site.with_year_pages(root, books))
        if p.startswith("states/")
    ]
    found += [
        p
        for p in check_site.check_print_shop(root, html, "", check_site.with_year_pages(root, cals))
        if p.startswith("states/")
    ]
    return found


def copy_of(root: Path, tmp_path: Path) -> Path:
    dest = tmp_path / "site"
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(root, dest)
    return dest


def test_needs_year_pages() -> None:
    with pytest.raises(SystemExit, match="needs --year-pages"):
        cli.main(["--out", "unused", "--states", "CA", "--state-year-pages"])


def test_off_by_default_leaves_no_trace(off: Path, check_site: Any) -> None:
    assert not (off / CA).exists()
    assert not any("state-year-link" in f.read_text(encoding="utf-8") for f in off.rglob("*.html"))
    assert problems(check_site, off, on=False) == []


def test_on_one_page_for_a_state_with_two_or_more_year_pages(on: Path, check_site: Any) -> None:
    assert (on / CA / "index.html").is_file()
    assert not (on / stateyear.path("NH")).exists()
    assert problems(check_site, on) == []
    page = (on / CA / "index.html").read_text(encoding="utf-8")
    ca = {s.id for s in catalog.load().stations if s.state == "CA"}
    year_pages = sorted(p.parent.name for p in (on / "stations").glob("*/2027") if p.parent.name in ca)
    assert sorted(sid for sid, _ in ROW.findall(page)) == year_pages
    assert "amazon." not in page and "etsy.com" not in page
    year = (on / yearpage.path(HALF_MOON_BAY) / "index.html").read_text(encoding="utf-8")
    assert year.count(f'href="/{CA}"') == 1
    rows = dict(ROW.findall(page))
    assert "2 books and a calendar" in rows[HALF_MOON_BAY]


def test_the_page_says_what_every_page_must(on: Path, check_site: Any) -> None:
    f = on / CA / "index.html"
    assert [p for p in check_site.check_page(on, f) if "broken link" not in p] == []
    html = f.read_text(encoding="utf-8")
    title = re.search(r"<title>(.*?)</title>", html)
    assert title is not None and len(title.group(1)) <= 60 and "2027" in title.group(1)
    assert f'<link rel="canonical" href="https://tidehours.com/{CA}">' in html
    sitemap = (on / "sitemap.xml").read_text(encoding="utf-8")
    assert f"<loc>https://tidehours.com/{CA}</loc>" in sitemap


def test_sabotage_is_caught(on: Path, check_site: Any, tmp_path: Path) -> None:
    rel = f"{CA}index.html"
    # A height that is not the year page's.
    site = copy_of(on, tmp_path)
    page = (site / rel).read_text(encoding="utf-8")
    row = ROW.search(page)
    assert row is not None
    bad = row.group(0).replace("<strong>", "<strong>9", 1)
    (site / rel).write_text(page.replace(row.group(0), bad), encoding="utf-8")
    assert any("high" in p and "its year page says" in p for p in problems(check_site, site))
    # A town left out.
    site = copy_of(on, tmp_path)
    page = (site / rel).read_text(encoding="utf-8")
    cut = ROW.sub("", page, count=1)
    assert cut != page
    (site / rel).write_text(cut, encoding="utf-8")
    assert any("rows" in p for p in problems(check_site, site))
    # A year page's link removed.
    site = copy_of(on, tmp_path)
    year = site / yearpage.path(HALF_MOON_BAY) / "index.html"
    text = year.read_text(encoding="utf-8")
    cut = re.sub(r'<p class="state-year-link">.*?</p>', "", text)
    assert cut != text
    year.write_text(cut, encoding="utf-8")
    assert any("no link to its state year page" in p for p in problems(check_site, site))
    # The page gone, and a page for a state due none.
    site = copy_of(on, tmp_path)
    shutil.move(str(site / CA), str(site / stateyear.path("NH")))
    found = problems(check_site, site)
    assert any("no state year page" in p for p in found)
    assert any("due none" in p for p in found)
    # An Amazon book link of its own.
    site = copy_of(on, tmp_path)
    page = (site / rel).read_text(encoding="utf-8")
    book = booklets.book_url(next(iter(booklets.load()[HALF_MOON_BAY])).asin)
    sneaked = page.replace("</table>", f'</table><p><a href="{book}">Book</a></p>', 1)
    (site / rel).write_text(sneaked, encoding="utf-8")
    assert any(p.startswith(rel) for p in problems(check_site, site))
    # The switch off, with the pages still there.
    assert any("with the state year pages off" in p for p in problems(check_site, on, on=False))


def test_printed_names_what_the_year_page_links_to() -> None:
    y = yearpage.Year(2027, ())
    s = catalog.load().station(HALF_MOON_BAY)
    assert s is not None

    def town(books: int, cal: bool) -> stateyear.Town:
        return stateyear.Town(s, "Half Moon Bay", None, y, books, cal)

    assert town(1, False).printed == "Book"
    assert town(2, False).printed == "2 books"
    assert town(0, True).printed == "Calendar"
    assert town(1, True).printed == "Book and calendar"
    assert town(2, True).printed == "2 books and a calendar"


def test_titles_and_descriptions_fit() -> None:
    assert stateyear.title("California") == "California tides 2027: highest and lowest by town"
    assert len(stateyear.title("District of Columbia and Virginia")) <= 60
    s = catalog.load().station(HALF_MOON_BAY)
    assert s is not None
    y = yearpage.Year(2027, ())
    towns = [stateyear.Town(s, name, None, y, 1, False) for name in ("Crescent City, CA", "La Jolla, CA")]
    d = stateyear.description("California", towns)
    assert d == (
        "California tides in 2027: the highest and lowest predicted tide at 2 towns, from Crescent City, CA to La Jolla, CA."
    )
    assert len(d) <= stateyear.DESCRIPTION_MAX
