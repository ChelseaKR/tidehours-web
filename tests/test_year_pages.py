"""A station's year at a glance (docs/DECISIONS.md 0087).

The months are found again here day by day, from the same days a station
page shows, so a year page cannot disagree with its station page. What
check_site enforces on a built site (src/tidehours/yearcheck.py, and the
book and calendar sentences under check_site's own rules) is run on a
California build, and every rule has a sabotage that must make it fail.
"""

from __future__ import annotations

import datetime as dt
import html as htmllib
import importlib.util
import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from tidehours import booklets, calendars, catalog, cli, yearcheck, yearpage
from tidehours.days import station_day

NOW = "2026-12-19T11:20:00Z"
HALF_MOON_BAY = "9414131"  # harmonic; two books and a calendar
SAN_FRANCISCO = "9414290"  # no book or calendar
ROW = re.compile(r'<tr data-month="(\d+)">(.*?)</tr>', re.S)
NAV = re.compile(r'<nav class="crumbs" aria-label="Breadcrumb">(.*?)</nav>', re.S)
LINK = re.compile(r'<a href="([^"]*)">(.*?)</a>', re.S)
LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)


def crumbs_match(page: str) -> bool:
    """The BreadcrumbList lists the visible trail, as tests/test_breadcrumbs.py
    holds every other page to."""
    nav = NAV.search(page)
    assert nav is not None
    trail = [
        (htmllib.unescape(n).strip(), "https://tidehours.com/" + h.lstrip("/")) for h, n in LINK.findall(nav.group(1))
    ]
    lists = [n for n in map(json.loads, LD.findall(page)) if n.get("@type") == "BreadcrumbList"]
    return len(lists) == 1 and [(i["name"], i["item"]) for i in lists[0]["itemListElement"]] == trail


@pytest.fixture(scope="module")
def on(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("year-on")
    assert cli.main(["--out", str(out), "--now", NOW, "--states", "CA", "--year-pages"]) == 0
    return out


@pytest.fixture(scope="module")
def off(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("year-off")
    assert cli.main(["--out", str(out), "--now", NOW, "--states", "CA"]) == 0
    return out


@pytest.fixture(scope="module")
def check_site() -> Any:
    path = Path(__file__).resolve().parent.parent / "scripts" / "check_site.py"
    spec = importlib.util.spec_from_file_location("check_site_for_year_pages", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(root: Path, rel: str) -> str:
    return (root / rel / "index.html").read_text(encoding="utf-8")


def year_problems(check_site: Any, root: Path, on: bool = True) -> list[str]:
    """What check_site's main does for the year pages and their book and
    calendar sentences."""
    books, undated = check_site.booklet_pages(root, booklets.load())
    cals, more = check_site.calendar_pages(root, calendars.load())
    html = sorted(root.rglob("*.html"))
    found: list[str] = undated + more
    found += yearcheck.check(root, catalog.load(), on, check_site.year_due(books, cals))
    # The Amazon rules on station and year pages, and the Etsy rules on year
    # pages: the other pages, and the station pages' other Etsy sentences,
    # are held to them by their own tests.
    found += [
        p
        for p in check_site.check_affiliate(root, html, "", check_site.with_year_pages(root, books))
        if p.startswith("stations/")
    ]
    found += [
        p
        for p in check_site.check_print_shop(root, html, "", check_site.with_year_pages(root, cals))
        if re.match(r"stations/[^/]+/2027/", p)
    ]
    return found


def copy_of(root: Path, tmp_path: Path) -> Path:
    dest = tmp_path / "site"
    shutil.copytree(root, dest)
    return dest


def test_off_by_default_leaves_no_trace(off: Path, check_site: Any) -> None:
    assert not list((off / "stations").glob("*/2027"))
    assert not any("year-link" in f.read_text(encoding="utf-8") for f in (off / "stations").rglob("index.html"))
    assert year_problems(check_site, off, on=False) == []


def test_on_a_page_for_each_station_with_a_book_or_calendar(on: Path, check_site: Any) -> None:
    built = sorted(p.parent.name for p in (on / "stations").glob("*/2027"))
    listed = set(booklets.load()) | set(calendars.load())
    ca = {s.id for s in catalog.load().stations if s.state == "CA"}
    assert built and set(built) <= listed & ca
    assert HALF_MOON_BAY in built and SAN_FRANCISCO not in built
    assert year_problems(check_site, on) == []
    station = read(on, f"stations/{HALF_MOON_BAY}")
    assert station.count(f'href="/stations/{HALF_MOON_BAY}/2027/"') == 1
    assert 'class="year-link"' not in read(on, f"stations/{SAN_FRANCISCO}")


def test_months_match_the_days_a_station_page_shows(on: Path) -> None:
    """Each month's highest high and lowest low, found again from every
    day of the month as station pages compute them."""
    cat = catalog.load()
    s = cat.station(HALF_MOON_BAY)
    assert s is not None
    rows = dict(ROW.findall(read(on, yearpage.path(HALF_MOON_BAY))))
    assert sorted(int(n) for n in rows) == list(range(1, 13))
    predictor = cat.predictor(s.id)
    for month in (1, 6, 12):
        d = dt.date(2027, month, 1)
        events = []
        while d.month == month:
            events += station_day(s, predictor, d).events
            d += dt.timedelta(days=1)
        high = max((e for e in events if e.kind == "High"), key=lambda e: e.raw_height)
        low = min((e for e in events if e.kind == "Low"), key=lambda e: e.raw_height)
        row = rows[str(month)]
        assert f'<strong>{high.height_ft}</strong> <time datetime="{high.iso}">' in row
        assert f'<strong>{low.height_ft}</strong> <time datetime="{low.iso}">' in row


def test_the_page_says_what_every_page_must(on: Path, check_site: Any) -> None:
    rel = yearpage.path(HALF_MOON_BAY)
    f = on / rel / "index.html"
    assert [p for p in check_site.check_page(on, f) if "broken link" not in p] == []
    html = f.read_text(encoding="utf-8")
    assert crumbs_match(html)
    title = re.search(r"<title>(.*?)</title>", html)
    assert title is not None and len(title.group(1)) <= 60 and "2027" in title.group(1)
    assert f'<link rel="canonical" href="https://tidehours.com/{rel}">' in html
    # The books and the calendar of the station page, and nothing else.
    station = read(on, f"stations/{HALF_MOON_BAY}")
    for cls in ("booklet", "calendar", "booklet-disclosure"):
        assert re.findall(rf'<p class="{cls}".*?</p>', html) == re.findall(rf'<p class="{cls}".*?</p>', station)
    assert 'class="poster"' not in html and 'class="custom' not in html


def test_sabotage_is_caught(on: Path, check_site: Any, tmp_path: Path) -> None:
    rel = yearpage.path(HALF_MOON_BAY) + "index.html"
    # A height that is not the month's.
    site = copy_of(on, tmp_path)
    page = (site / rel).read_text(encoding="utf-8")
    row = ROW.search(page)
    assert row is not None
    bad = row.group(0).replace("<strong>", "<strong>9", 1)
    (site / rel).write_text(page.replace(row.group(0), bad), encoding="utf-8")
    assert any("month 1 high" in p for p in year_problems(check_site, site))
    # The station page's link removed.
    shutil.rmtree(site)
    site = copy_of(on, tmp_path)
    station = site / f"stations/{HALF_MOON_BAY}/index.html"
    text = station.read_text(encoding="utf-8")
    cut = re.sub(r'<p class="year-link">.*?</p>', "", text)
    assert cut != text
    station.write_text(cut, encoding="utf-8")
    assert any("no link to its year page" in p for p in year_problems(check_site, site))
    # A year page that is missing, and one for a station due none.
    shutil.rmtree(site)
    site = copy_of(on, tmp_path)
    shutil.move(str(site / yearpage.path(HALF_MOON_BAY)), str(site / yearpage.path(SAN_FRANCISCO)))
    found = year_problems(check_site, site)
    assert any("no year page" in p for p in found)
    assert any("due none" in p for p in found)
    # A book link on the year page that is not the book's.
    shutil.rmtree(site)
    site = copy_of(on, tmp_path)
    page = (site / rel).read_text(encoding="utf-8")
    bad_book = page.replace("tag=tidehours-20", "tag=someone-else-20", 1)
    assert bad_book != page
    (site / rel).write_text(bad_book, encoding="utf-8")
    assert any(p.startswith(rel) and "booklet's address" in p for p in year_problems(check_site, site))
    # The switch off, with the pages still there.
    assert any("with the year pages off" in p for p in year_problems(check_site, on, on=False))


def test_a_month_without_a_tide_says_so() -> None:
    empty = yearpage.Month(2, None, None, (), ())
    y = yearpage.Year(2027, (empty,))
    assert y.highest is None and y.lowest is None and empty.range_ft is None
    assert yearpage.description("Somewhere", y) == "Somewhere tides in 2027: the highest and lowest tide of each month."
    assert yearpage.day_list(()) == "none"


def test_moon_phases_are_local_to_the_station() -> None:
    # 2027's first full moon is Jan 22 in California; new moon Jan 7.
    assert yearpage.phase_dates("America/Los_Angeles", 2027, 2)[1] == (dt.date(2027, 1, 22),)
    assert yearpage.phase_dates("America/Los_Angeles", 2027, 0)[1] == (dt.date(2027, 1, 7),)
    # Every month of 2027 has a full moon somewhere in its days in Guam and
    # in American Samoa, the zones furthest from the mainland's.
    for tz in ("Pacific/Guam", "Pacific/Pago_Pago"):
        assert sorted(yearpage.phase_dates(tz, 2027, 2)) == list(range(1, 13))


def test_titles_fit() -> None:
    assert yearpage.title("Monterey") == "Monterey tides 2027: highest and lowest each month"
    long = "Pillar Point Harbor, Half Moon Bay, CA"
    assert len(yearpage.title(long)) <= 60 and "2027" in yearpage.title(long)
