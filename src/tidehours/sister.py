"""A station page's one link to the same water's page on Lake Notice, another
site by the maker of Tide Hours (docs/DECISIONS.md 0088).

lakenotice.com has a page for each water body in a state's toxic-algae
records. A few of those waters are tidal and have NOAA tide stations on
them. `copy/sister_links.json` lists those stations by hand: the station,
the display name the entry is pinned to, the water as Lake Notice names it,
that page's path, and which of the two link texts it takes.

An entry counts only while the station's display name is still the one it
is pinned to and the water's name (or `match`, where Lake Notice's name is
longer than NOAA's) is in the station's name or its NOAA region, compared
without case or spaces. So a link never points from a tide station to a
water its own name does not carry. Anything else in the file is refused.

The page carries one sentence with one plain link, after every book,
calendar and print sentence and after the page's other sections, just
before "What these numbers are". No query string, no image, no claim and
no click event. `problems` is the check on a built site that
scripts/check_site.py runs.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from html import escape
from pathlib import Path
from typing import Any

from .catalog import Catalog, Station

LIST = Path(__file__).parent / "copy" / "sister_links.json"
PREFIX = "https://lakenotice.com/"
KEYS = {"before", "after", "text", "links"}
ENTRY_KEYS = {"station", "pinned", "water", "path", "kind"}
PATH_PATTERN = re.compile(r"(water|state/[a-z]{2})/[a-z0-9-]+/")
SENTENCE = re.compile(r'<p class="sister-link"[^>]*>.*?</p>', re.S)


@dataclass(frozen=True)
class Link:
    station: str
    pinned: str
    water: str
    match: str
    path: str
    text: str

    @property
    def url(self) -> str:
        return PREFIX + self.path


@dataclass(frozen=True)
class Links:
    before: str
    after: str
    by_station: dict[str, Link]


def _plain(words: object) -> bool:
    return isinstance(words, str) and "http" not in words and "<" not in words


def load(path: Path | None = None) -> Links:
    """The committed list (or `path`, for tests)."""
    source = path or LIST
    raw = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or set(raw) != KEYS or not _plain(raw["before"]) or not _plain(raw["after"]):
        raise ValueError(f"{source.name}: expected exactly before, after, text and links, in plain words")
    texts = raw["text"]
    out: dict[str, Link] = {}
    for e in raw["links"]:
        if not isinstance(e, dict) or not ENTRY_KEYS <= set(e) <= ENTRY_KEYS | {"match"}:
            raise ValueError(f"{source.name}: {e!r} is not station, pinned, water, path, kind and an optional match")
        if e["station"] in out:
            raise ValueError(f"{source.name}: station {e['station']} is listed twice")
        named = e["match"] if "match" in e else e["water"]
        if (
            not PATH_PATTERN.fullmatch(e["path"])
            or e["kind"] not in texts
            or not _plain(e["water"])
            or not _plain(named)
        ):
            raise ValueError(f"{source.name}: {e!r} has a path, kind or water name that is not allowed")
        text = texts[e["kind"]].replace("{water}", e["water"])
        if not _plain(text) or "Lake Notice" not in text:
            raise ValueError(f"{source.name}: the link text {text!r} must be plain words that name Lake Notice")
        out[e["station"]] = Link(e["station"], e["pinned"], e["water"], named, e["path"], text)
    return Links(raw["before"], raw["after"], out)


def _squash(words: str) -> str:
    return re.sub(r"[^a-z0-9]", "", words.lower())


def for_station(links: Links, station: Station) -> Link | None:
    """The station's link while its entry still applies, else None."""
    link = links.by_station.get(station.id)
    if link is None or station.display_name != link.pinned:
        return None
    named = _squash(f"{station.display_name} {station.region or ''}")
    return link if _squash(link.match) in named else None


def block(links: Links, link: Link | None) -> dict[str, Any] | None:
    """What the station template needs for the sentence, or None."""
    if link is None:
        return None
    return {"station": link.station, "url": link.url, "text": link.text, "before": links.before, "after": links.after}


def sentence(links: Links, link: Link) -> str:
    """The sentence exactly as templates/_sister.html.jinja writes it."""
    return (
        f'<p class="sister-link" data-sister="{link.station}">{escape(links.before)}'
        f'<a href="{link.url}">{escape(link.text)}</a>{escape(links.after)}</p>'
    )


def problems(root: Path, cat: Catalog, path: Path | None = None) -> list[str]:
    """What is wrong with the Lake Notice links of the built site at `root`:
    each listed station's page has its sentence once, exactly, before "What
    these numbers are"; no other page links to lakenotice.com at all."""
    links = load(path)
    want = {s.id: link for s in cat.stations if (link := for_station(links, s)) is not None}
    out = []
    for f in sorted(root.rglob("*.html")):
        rel = f.relative_to(root).as_posix()
        text = f.read_text(encoding="utf-8")
        parts = rel.split("/")
        link = want.get(parts[1]) if len(parts) == 3 and parts[0] == "stations" else None
        found = SENTENCE.findall(text)
        if link is None:
            if found or "lakenotice.com" in text:
                out.append(f"{rel}: a Lake Notice link on a page that is not listed for one")
            continue
        if found != [sentence(links, link)] or text.count("lakenotice.com") != 1:
            out.append(f"{rel}: expected the Lake Notice sentence once, exactly as copy/sister_links.json gives it")
        elif text.index(found[0]) > text.index('<section class="about-numbers"'):
            out.append(f"{rel}: the Lake Notice sentence must come before 'What these numbers are'")
    return out
