"""Amazon searches for tide clocks on the tide clock page (docs/DECISIONS.md 0093).

Off unless the build is given `--tide-clock-links` (which needs
`--tide-clock`). Off, the build is the same as before this module existed.
On, `/tide-clock/` carries up to three plain Amazon searches after its
method section, so the page's answer, its table and its method come first,
with Amazon's required disclosure right before them, and the privacy page
says so.

The links are searches, never named products: no brand, price, rating or
image. Each carries Tide Hours' committed Associates tag, the one the book
links use (0076), whether or not the king-tide switch (0016) is on.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import affiliate, booklets, tideclock

COPY = Path(__file__).parent / "copy" / "tide_clock_links.json"
ASSOCIATE_TAG = booklets.ASSOCIATE_TAG
PAGE = tideclock.PATH
MAX_LINKS = 3
# Marks the section, so check_site can find it and nothing else can pass for it.
MARK = 'data-affiliate="amazon-tide-clock"'
PRIVACY_ID = "tide-clock-links"
# The pages that may name Amazon in words, without a link, while the links show.
MENTION_PAGES = booklets.MENTION_PAGES


def copy() -> dict[str, Any]:
    text: dict[str, Any] = json.loads(COPY.read_text(encoding="utf-8"))
    return text


def block(on: bool) -> dict[str, Any] | None:
    """The tide clock page's link section, or None when the switch is off."""
    if not on:
        return None
    text = copy()
    links = [
        affiliate.Link(item["label"], affiliate.amazon_search_url(item["terms"], ASSOCIATE_TAG))
        for item in text["links"]
    ]
    if not 0 < len(links) <= MAX_LINKS:
        raise ValueError(f"tide clock link copy lists {len(links)} links; 1 to {MAX_LINKS} allowed")
    return {"text": text, "links": links, "disclosure": affiliate.DISCLOSURE, "rel": affiliate.REL}


def notice(on: bool) -> dict[str, str] | None:
    """The privacy page's paragraph, or None when the switch is off."""
    if not on:
        return None
    text = copy()
    return {"id": PRIVACY_ID, "heading": text["privacyHeading"], "body": text["privacy"]}
