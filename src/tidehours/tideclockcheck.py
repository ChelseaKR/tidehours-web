"""What scripts/check_site.py holds a build to for the tide clock
(docs/DECISIONS.md 0082). It lives here, beside tideclock.py, so that
check_site.py only has to call it.

Every expectation is worked out again from the tide clock file and the
catalog, not read from the build:

- A station page has the tide clock section exactly when the station, or
  its reference station for a subordinate one, was measured, and only with
  the switch on. The section is stamped with the verdict and the two
  shares tideclock.py gives, says the verdict's sentence and both shares
  as percents, and says it is the reference station's answer exactly on a
  subordinate station's page.
- The build never draws the clock. The clock face is in the page once,
  hidden, for the page's script to show.
- tide-clock/ is there exactly with the switch on, in the sitemap, with
  one row for each state that has a measured station among the stations
  built, in the page's order, each stamped with that state's numbers.
- Every English page's footer links to it once; no other page does.

With the switch off, no trace of the feature may be anywhere in the build.
"""

from __future__ import annotations

import html as htmllib
import re
from pathlib import Path

from . import site, tideclock
from .catalog import Catalog, Station

SCRIPT = re.compile(r"<script.*?</script>", re.S)
TAG = re.compile(r"<[^>]+>")
SECTION = re.compile(r"(<section\b[^>]*\bdata-tide-clock\b[^>]*>)(.*?)</section>", re.S)
SECTION_START = '<section class="tide-clock" aria-labelledby="clock" data-tide-clock="{key}" data-within="{within}"'
AT_REFERENCE = re.compile(r"\sdata-at-reference(?=[\s>])")
FACE = re.compile(r'<figure class="clock-face" id="tide-clock"([^>]*)>')
HIDDEN = re.compile(r"\shidden(?=[\s>]|$)")
FACE_ID = 'id="tide-clock"'
STAMP = "data-tide-clock"
# What marks the section, its clock face and its script: on no page that is
# due none.
TRACES = (STAMP, FACE_ID, "tidehoursClock")
# With the switch off, none of these is anywhere in a page.
OFF_TRACES = ("tide-clock", "tidehoursClock", "clock-face", "clock-states")
HUB_TABLE = '<table class="events clock-states">'
STATE_TAG = re.compile(r"<(\w+)\b([^>]*\bdata-state=[^>]*)>")
ATTR = re.compile(r'\b(data-state|data-clock|data-verdict)="([^"]*)"')
ENGLISH = '<html lang="en">'
FOOTER_LINK = f'<a href="/{tideclock.PATH}">{htmllib.escape(tideclock.LINK["label"])}</a>'
LOC = re.compile(rf"<loc>[^<]*/{re.escape(tideclock.PATH)}</loc>")
NOT_FOUND = "404.html"


def plain(fragment: str) -> str:
    return " ".join(htmllib.unescape(TAG.sub("", fragment)).split())


def says_percent(words: str, percent: int) -> bool:
    """Whether the words give this share as a percent: "5%" is not in "95%"."""
    return re.search(rf"(?<!\d){percent}%", words) is not None


def _check_section(where: str, text: str, want: tideclock.Shown | None) -> list[str]:
    """One station page against what tideclock.shown gives its station."""
    if want is None:
        return [f"{where}: {t!r} on a page that is due no tide clock" for t in TRACES if t in text]
    body = SCRIPT.sub("", text)
    found = SECTION.findall(body)
    if len(found) != 1:
        return [f"{where}: {len(found)} tide clock sections, exactly 1 expected"]
    tag, inner = found[0]
    m = want.measured
    problems = []
    start = SECTION_START.format(key=m.verdict.key, within=f"{m.percent_60} {m.percent_30}")
    if not tag.startswith(start) or tag[len(start) : len(start) + 1] not in (" ", ">"):
        problems.append(f"{where}: the tide clock section opens {tag!r}, expected {start!r}")
    if (AT_REFERENCE.search(tag) is not None) != want.at_reference:
        which = "a subordinate" if want.at_reference else "a harmonic"
        problems.append(f"{where}: data-at-reference is wrong for {which} station")
    faces = FACE.findall(inner)
    if len(faces) != 1 or body.count(FACE_ID) != 1:
        problems.append(
            f"{where}: {len(faces)} clock faces in the tide clock section and "
            f"{body.count(FACE_ID)} elements with {FACE_ID}, exactly 1 of each expected"
        )
    elif HIDDEN.search(faces[0]) is None:
        problems.append(f"{where}: the clock face is not hidden, as the build must leave it")
    words = plain(inner)
    if m.verdict.short not in words:
        problems.append(f"{where}: the tide clock section does not say {m.verdict.short!r}")
    for percent in (m.percent_60, m.percent_30):
        if not says_percent(words, percent):
            problems.append(f"{where}: the tide clock section does not say {percent}%")
    return problems


def _check_hub(rel: str, text: str, rows: list[tideclock.StateRow]) -> list[str]:
    """The hub page's table against the rows site.tide_clock_rows gives."""
    problems = []
    if text.count(HUB_TABLE) != 1:
        return [f"{rel}: {text.count(HUB_TABLE)} tables of states, exactly 1 expected"]
    start = text.index(HUB_TABLE)
    end = text.find("</table>", start)
    found = []
    for tag in STATE_TAG.finditer(text):
        name, attrs = tag.group(1), dict(ATTR.findall(tag.group(2)))
        if name != "tr" or not start < tag.start() < end:
            problems.append(f"{rel}: data-state={attrs.get('data-state')!r} outside the rows of the table of states")
        found.append((attrs.get("data-state"), attrs.get("data-clock"), attrs.get("data-verdict")))
    want = [(r.code, f"{r.typical} {r.low} {r.high} {r.stations}", r.verdict.key) for r in rows]
    if found != want:
        missing = [w for w in want if w not in found]
        extra = [f for f in found if f not in want]
        problems.append(
            f"{rel}: {len(found)} state rows, {len(want)} expected"
            f" (missing or wrong {missing[:5]}, not expected {extra[:5]}"
            f"{', out of order' if not missing and not extra else ''})"
        )
    return problems


def _check_footer(rel: str, text: str) -> list[str]:
    """Every English page links to the hub page once in its footer; the
    Spanish one not. 404.html may go without it."""
    count = 1 if ENGLISH in text else 0
    shown = text.count(FOOTER_LINK)
    if shown == count or (rel == NOT_FOUND and shown == 0):
        return []
    return [f"{rel}: {shown} footer links to {tideclock.PATH}, exactly {count} expected"]


def _check_off(root: Path) -> list[str]:
    problems = []
    hub = root / tideclock.PATH
    if hub.exists():
        files = sorted(f.relative_to(root).as_posix() for f in hub.rglob("*") if f.is_file())
        problems += [f"{f}: there with the tide clock off" for f in files]
    for f in sorted(root.rglob("*.html")):
        text = f.read_text(encoding="utf-8")
        rel = f.relative_to(root).as_posix()
        problems += [f"{rel}: {t!r} with the tide clock off" for t in OFF_TRACES if t in text]
    sitemap = root / "sitemap.xml"
    if sitemap.is_file() and "tide-clock" in sitemap.read_text(encoding="utf-8"):
        problems.append("sitemap.xml: lists a tide clock page with the tide clock off")
    return problems


def built_stations(root: Path, cat: Catalog) -> list[Station]:
    """The catalog's stations that have a page in this build: all of them
    in a full build, some states' in a partial one."""
    return [s for s in cat.stations if (root / "stations" / s.id / "index.html").exists()]


def check(
    root: Path,
    cat: Catalog,
    on: bool,
    table_file: Path | None = None,
    states: list[site.State] | None = None,
) -> list[str]:
    """The problems with a build's tide clock, or with its traces when the
    switch is off. `table_file` is the tide clock file the site was built
    with, when not the committed one. `states` is the states the hub page
    lists; when not given, the states of the stations that have a page."""
    if not on:
        return _check_off(root)
    table = tideclock.load(table_file)
    built = built_stations(root, cat)
    problems: list[str] = []
    station_pages = set()
    for s in built:
        f = root / "stations" / s.id / "index.html"
        station_pages.add(f)
        text = f.read_text(encoding="utf-8")
        problems += _check_section(f"stations/{s.id}", text, tideclock.shown(table, s.id, s.reference_id))
    hub_rel = tideclock.PATH + "index.html"
    for f in sorted(root.rglob("*.html")):
        rel = f.relative_to(root).as_posix()
        text = f.read_text(encoding="utf-8")
        if f not in station_pages:
            problems += [f"{rel}: {t!r} on a page that is not a station's" for t in TRACES if t in text]
        if rel != hub_rel and (HUB_TABLE in text or STATE_TAG.search(text) is not None):
            problems.append(f"{rel}: the tide clock page's table on another page")
        problems += _check_footer(rel, text)
    hub = root / hub_rel
    if not hub.is_file():
        problems.append(f"{hub_rel}: no tide clock page")
    else:
        rows = site.tide_clock_rows(table, site.group(built) if states is None else states)
        problems += _check_hub(hub_rel, hub.read_text(encoding="utf-8"), rows)
    sitemap = root / "sitemap.xml"
    if not sitemap.is_file() or LOC.search(sitemap.read_text(encoding="utf-8")) is None:
        problems.append(f"sitemap.xml: does not list {tideclock.PATH}")
    return problems
