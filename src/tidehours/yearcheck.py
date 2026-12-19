"""What scripts/check_site.py holds a build to for the year pages
(docs/DECISIONS.md 0087). It lives here, beside yearpage.py, so that
check_site.py only has to call it.

Every expectation is worked out again from the book and calendar lists and
the catalog, not read from the build:

- With the switch on, a station page that is due a book or calendar
  sentence for yearpage.YEAR (check_site's booklet_pages and
  calendar_pages) has a year page, unless the station is a twin, and links
  to it exactly once. No other station has one, and no other page links
  to one.
- A year page has twelve month rows, in order, each stamped with its month.
  Each row's highest high and lowest low are found again month by month,
  one call to the predictor per local month, and their minute and height
  must be the page's. The year page and its station page are a separate
  call over the whole year, so a month boundary handled differently shows.
- A year page carries noindex never, its own canonical, and is listed in
  the sitemap (check_indexing holds the sitemap to every indexable page).

With the switch off, no year page and no link to one may be in the build.
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from zoneinfo import ZoneInfo

from . import site, yearpage
from .catalog import Catalog
from .days import _event, local_midnight

YEAR_DIR = re.compile(r"stations/([0-9A-Z]{7})/([0-9]{4})/index\.html")
LINK = re.compile(r'<p class="year-link"><a href="/stations/([0-9A-Z]{7})/([0-9]{4})/">')
ROW = re.compile(r'<tr data-month="(\d+)">(.*?)</tr>', re.S)
CELL = re.compile(r'<td class="ev-(high|low)">(.*?)</td>', re.S)
SHOWN = re.compile(r'<strong>([^<]*)</strong> <time datetime="([^"]+)">')
CANONICAL = re.compile(r'<link rel="canonical" href="https://[^/"]+/([^"]*)">')
STATION_PAGE = re.compile(r"stations/([0-9A-Z]{7})/index\.html")
NOINDEX = '<meta name="robots" content="noindex,follow">'


def _year_pages(root: Path) -> dict[str, str]:
    """Year page path -> its station id, as built."""
    out: dict[str, str] = {}
    for f in (root / "stations").glob("*/*/index.html"):
        rel = f.relative_to(root).as_posix()
        m = YEAR_DIR.fullmatch(rel)
        if m is not None:
            out[rel] = m.group(1)
    return out


def _month_extremes(cat: Catalog, station_id: str, year: int, month: int) -> dict[str, tuple[str, str] | None]:
    """'high' and 'low' -> (local ISO minute, height text) of the month's
    highest high and lowest low, found with one predictor call for the
    month; None for a month without one."""
    s = cat.station(station_id)
    if s is None:
        raise ValueError(f"no station {station_id} in the catalog")
    zone = ZoneInfo(s.tz)
    first = dt.date(year, month, 1)
    after = dt.date(year + (month == 12), month % 12 + 1, 1)
    events = [
        _event(e, zone)
        for e in cat.predictor(station_id).events(local_midnight(first, zone), local_midnight(after, zone))
    ]
    out: dict[str, tuple[str, str] | None] = {}
    for kind, sign in (("high", 1.0), ("low", -1.0)):
        these = [e for e in events if e.kind.lower() == kind]
        best = max(these, key=lambda e: sign * e.raw_height, default=None)
        out[kind] = (best.iso, best.height_ft) if best is not None else None
    return out


def _check_page(rel: str, text: str, cat: Catalog, station_id: str, year: int) -> list[str]:
    problems: list[str] = []
    canonical = CANONICAL.search(text)
    want_path = yearpage.path(station_id, year)
    if NOINDEX in text or canonical is None or canonical.group(1) != want_path:
        problems.append(f"{rel}: needs no noindex and canonical {want_path}")
    rows = ROW.findall(text)
    if [int(n) for n, _ in rows] != list(range(1, 13)):
        return [*problems, f"{rel}: month rows {[n for n, _ in rows]}, expected 1 to 12"]
    for n, body in rows:
        want = _month_extremes(cat, station_id, year, int(n))
        cells = dict(CELL.findall(body))
        for kind in ("high", "low"):
            found = SHOWN.search(cells.get(kind, ""))
            got = (found.group(2), found.group(1)) if found else None
            if got != want[kind]:
                problems.append(f"{rel}: month {n} {kind} {got}, expected {want[kind]}")
    return problems


def _links(root: Path) -> dict[str, list[tuple[str, str]]]:
    """Page path -> the year pages its year-link sentences name, for every
    page that has one."""
    links: dict[str, list[tuple[str, str]]] = {}
    for f in sorted(root.rglob("*.html")):
        found = LINK.findall(f.read_text(encoding="utf-8"))
        if found:
            links[f.relative_to(root).as_posix()] = found
    return links


def _check_links(links: dict[str, list[tuple[str, str]]], want: dict[str, str]) -> list[str]:
    """Each station page due a year page links to it once; no other page
    links to one."""
    problems: list[str] = []
    for rel, found in sorted(links.items()):
        m = STATION_PAGE.fullmatch(rel)
        own = m is not None and found == [(m.group(1), str(yearpage.YEAR))]
        if not own or f"stations/{found[0][0]}/{yearpage.YEAR}/index.html" not in want:
            problems.append(f"{rel}: year page links {found}, expected none or its own once")
    for sid in sorted(want.values()):
        if f"stations/{sid}/index.html" not in links:
            problems.append(f"stations/{sid}/index.html: no link to its year page")
    return problems


def check(root: Path, cat: Catalog, on: bool, due: set[str]) -> list[str]:
    """The problems with a build's year pages, or with their traces when the
    switch is off. `due` is the station ids whose station page is due a
    book or calendar sentence for yearpage.YEAR in this build."""
    built = _year_pages(root)
    links = _links(root)
    if not on:
        problems = [f"{rel}: a year page with the year pages off" for rel in sorted(built)]
        return problems + [f"{rel}: a link to a year page with the year pages off" for rel in sorted(links)]
    want = {
        f"stations/{sid}/{yearpage.YEAR}/index.html": sid
        for sid in sorted(due)
        if (s := cat.station(sid)) is not None and site.indexable(s)
    }
    problems = [f"{rel}: a year page for a station that is due none" for rel in sorted(set(built) - set(want))]
    for rel, sid in sorted(want.items()):
        if rel not in built:
            problems.append(f"{rel}: no year page for a station with a {yearpage.YEAR} book or calendar")
            continue
        problems += _check_page(rel, (root / rel).read_text(encoding="utf-8"), cat, sid, yearpage.YEAR)
    return problems + _check_links(links, want)
