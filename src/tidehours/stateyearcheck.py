"""What scripts/check_site.py holds a build to for the state year pages
(docs/DECISIONS.md 0090). Every expectation is worked out again from the
stations due a year page and the catalog, not read from the build:

- With the switch on, each state with at least stateyear.MIN_TOWNS
  indexable stations due a year page has a page at stateyear.path, with
  no noindex and its own canonical. No other state has one.
- Its rows are exactly those stations. Each row links to the station's
  year page, and its highest high and lowest low (minute and height) are
  the ones that year page states as the year's.
- Each year page of such a state links to the state page exactly once; no
  other page has that link.

With the switch off, no state year page and no link to one may be in the
build.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import site, stateyear, yearpage
from .catalog import Catalog

PAGE = re.compile(r"states/([a-z]{2})/([0-9]{4})/index\.html")
LINK = re.compile(r'<p class="state-year-link"><a href="/(states/[a-z]{2}/[0-9]{4}/)">')
ROW = re.compile(r'<tr data-station="([0-9A-Z]{7})">(.*?)</tr>', re.S)
CELL = re.compile(r'<td class="ev-(high|low)">(.*?)</td>', re.S)
SHOWN = re.compile(r'<strong>([^<]*)</strong> <time datetime="([^"]+)">')
STATED = re.compile(r'<strong>([^<]*)</strong> on <time datetime="([^"]+)">')
ANSWER = re.compile(r'<p class="year-answer" id="year-answer">(.*?)</p>', re.S)
CANONICAL = re.compile(r'<link rel="canonical" href="https://[^/"]+/([^"]*)">')
NOINDEX = '<meta name="robots" content="noindex,follow">'


def _built(root: Path) -> list[str]:
    states = root / "states"
    if not states.is_dir():
        return []
    rels = (f.relative_to(root).as_posix() for f in states.glob("*/*/index.html"))
    return sorted(rel for rel in rels if PAGE.fullmatch(rel))


def _links(root: Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for f in sorted(root.rglob("*.html")):
        found = LINK.findall(f.read_text(encoding="utf-8"))
        if found:
            out[f.relative_to(root).as_posix()] = found
    return out


def _year_of(root: Path, station_id: str) -> tuple[tuple[str, str], tuple[str, str]] | None:
    """(height, iso) of the year's highest and lowest, as the station's
    year page states them; None when it states none."""
    f = root / yearpage.path(station_id) / "index.html"
    if not f.is_file():
        return None
    answer = ANSWER.search(f.read_text(encoding="utf-8"))
    shown = STATED.findall(answer.group(1)) if answer else []
    return (shown[0], shown[1]) if len(shown) == 2 else None


def _check_page(root: Path, rel: str, want_ids: set[str]) -> list[str]:
    text = (root / rel).read_text(encoding="utf-8")
    problems: list[str] = []
    canonical = CANONICAL.search(text)
    own = rel.removesuffix("index.html")
    if NOINDEX in text or canonical is None or canonical.group(1) != own:
        problems.append(f"{rel}: needs no noindex and canonical {own}")
    rows = ROW.findall(text)
    ids = [sid for sid, _ in rows]
    if sorted(ids) != sorted(want_ids):
        problems.append(f"{rel}: rows {sorted(ids)}, expected {sorted(want_ids)}")
    for sid, body in rows:
        if f'<a href="/{yearpage.path(sid)}">' not in body:
            problems.append(f"{rel}: row {sid} does not link to its year page")
        stated = _year_of(root, sid)
        cells = dict(CELL.findall(body))
        for i, kind in enumerate(("high", "low")):
            found = SHOWN.search(cells.get(kind, ""))
            got = (found.group(1), found.group(2)) if found else None
            want = stated[i] if stated else None
            if got != want:
                problems.append(f"{rel}: row {sid} {kind} {got}, its year page says {want}")
    return problems


def check(root: Path, cat: Catalog, on: bool, due: set[str]) -> list[str]:
    """The problems with a build's state year pages, or with their traces
    when the switch is off. `due` is the station ids due a year page's book
    or calendar sentences (check_site.year_due)."""
    built = _built(root)
    links = _links(root)
    if not on:
        problems = [f"{rel}: a state year page with the state year pages off" for rel in built]
        return problems + [f"{rel}: a link to a state year page with the state year pages off" for rel in links]
    by_state: dict[str, set[str]] = {}
    for sid in due:
        s = cat.station(sid)
        if s is not None and site.indexable(s) and s.state:
            by_state.setdefault(s.state, set()).add(sid)
    want = {
        f"{stateyear.path(code)}index.html": ids for code, ids in by_state.items() if len(ids) >= stateyear.MIN_TOWNS
    }
    problems = [f"{rel}: a state year page for a state that is due none" for rel in built if rel not in want]
    for rel, ids in sorted(want.items()):
        if rel not in built:
            problems.append(f"{rel}: no state year page for {len(ids)} towns with a year page")
            continue
        problems += _check_page(root, rel, ids)
    # Each year page of a due state links to its state page once; nothing else links to one.
    owner = {
        f"{yearpage.path(sid)}index.html": rel.removesuffix("index.html") for rel, ids in want.items() for sid in ids
    }
    for rel, found in sorted(links.items()):
        if owner.get(rel) is None or found != [owner[rel]]:
            problems.append(f"{rel}: state year page links {found}, expected none or its state's once")
    problems += [f"{rel}: no link to its state year page" for rel in sorted(owner) if rel not in links]
    return problems
