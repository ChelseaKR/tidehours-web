"""tidehours build: computes and renders the site.

    tidehours --out site [--now 2026-11-01T11:20:00Z] [--states CA,OR,WA]
              [--base-url https://tidehours.com/] [--ga4-id G-...]
              [--app-store-url https://apps.apple.com/...]
              [--amazon-tag tidehours-20]
              [--print-shop-url https://www.etsy.com/shop/...]
              [--booklets booklets.json] [--calendars calendars.json]
              [--posters posters.json] [--gifts gifts.json]
              [--state-books state_books.json] [--king-feeds]
              [--tide-clock] [--tide-clock-links] [--tide-clock-data tideclock.json]
              [--year-pages] [--state-year-pages] [--hub-books]

`--now` pins the clock (tests and reproducible builds); without it the
build uses the current time. `--amazon-tag` turns on the Amazon links on
the English king-tide page (docs/DECISIONS.md 0016); empty, the default,
leaves them off. `--print-shop-url` turns on the link to the Tide Hours
shop on Etsy on the About page and the English king-tide page
(docs/DECISIONS.md 0029); empty, the default, leaves it off. `--booklets`
names a list of printed booklets to use in place of the committed one,
src/tidehours/copy/booklets.json (docs/DECISIONS.md 0030); it is for tests.
`--calendars` does the same for the printable calendars on Etsy,
src/tidehours/copy/calendars.json (docs/DECISIONS.md 0035), and `--posters`
for the printable posters there, src/tidehours/copy/posters.json (0037),
and `--gifts` for the other products the tide gifts page lists,
src/tidehours/copy/gifts.json (0041), and `--state-books` for the book
the tide calendars page names under each state,
src/tidehours/copy/state_books.json (0075). `--king-feeds` turns on the
king-tide calendar feeds and their sentences (0081); without it, the
default, there are none. `--tide-clock` turns on the tide clock page and
the tide clock section on station pages (0082); without it, the default,
there is neither. `--tide-clock-data` names a tide clock file to use in
place of the committed one, src/tidehours/data/tideclock.json; it is for
tests. `--year-pages` turns on a year page for each station whose page links
to a book or calendar for that year, and the station page's link to it
(0087); without it, the default, there are none. `--state-year-pages`, with
`--year-pages`, adds a page per state with two or more of them, and each
year page's link to it (0090); without it, the default, there are none.
`--hub-books` turns on the sentences on state and region pages that name the
coast books of the stations they list (0091); without it, the default, there
are none.
Each station's "today" is its own local date at that instant. Nothing is fetched: the NOAA data is committed in
src/tidehours/data/ (scripts/refresh_data.py refreshes it).
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
import time
from pathlib import Path

from . import affiliate, booklets, calendars, catalog, custom, gifts, posters, printshop, site


def parse_now(text: str | None) -> dt.datetime:
    if not text:
        return dt.datetime.now(dt.UTC)
    now = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    if now.tzinfo is None:
        raise SystemExit("--now needs a time zone, e.g. 2026-11-01T11:20:00Z")
    return now


def _states(text: str | None) -> set[str] | None:
    """The state codes `--states` names, or None for every state."""
    if not text:
        return None
    return {s.strip().upper() if s.strip() != "other" else "other" for s in text.split(",")}


def _needs(args: argparse.Namespace) -> None:
    """Switches that only work with another one."""
    if args.state_year_pages and not args.year_pages:
        raise SystemExit("--state-year-pages needs --year-pages")
    if args.live_water and not args.flood:
        raise SystemExit("--live-water needs --flood")
    if args.tide_clock_links and not args.tide_clock:
        raise SystemExit("--tide-clock-links needs --tide-clock")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="tidehours")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--now")
    ap.add_argument("--states", help="comma-separated state codes ('other' for stations without one)")
    ap.add_argument("--base-url", default=site.DEFAULT_BASE_URL)
    ap.add_argument("--ga4-id", default="")
    ap.add_argument("--app-store-url", default="")
    ap.add_argument("--amazon-tag", default="")
    ap.add_argument("--print-shop-url", default="")
    ap.add_argument("--booklets", type=Path, help="a booklet list to use in place of copy/booklets.json (tests)")
    ap.add_argument("--calendars", type=Path, help="a calendar list to use in place of copy/calendars.json (tests)")
    ap.add_argument("--posters", type=Path, help="a poster list to use in place of copy/posters.json (tests)")
    ap.add_argument("--gifts", type=Path, help="a gift list to use in place of copy/gifts.json (tests)")
    ap.add_argument(
        "--custom-calendar",
        type=Path,
        help="a made-to-order calendar file to use in place of copy/custom_calendar.json (tests)",
    )
    ap.add_argument(
        "--state-books", type=Path, help="a state book list to use in place of copy/state_books.json (tests)"
    )
    ap.add_argument("--king-feeds", action="store_true", help="write the king-tide calendar feeds (.ics)")
    ap.add_argument("--flood", action="store_true", help="flood levels on station pages (DECISIONS 0079)")
    ap.add_argument("--live-water", action="store_true", help="the live gauge reading; needs --flood")
    ap.add_argument("--flood-data", type=Path, help="a flood file to use in place of data/flood.json (tests)")
    ap.add_argument(
        "--tide-clock", action="store_true", help="the tide clock page and station sections (DECISIONS 0082)"
    )
    ap.add_argument(
        "--tide-clock-links",
        action="store_true",
        help="Amazon searches for tide clocks on the tide clock page; needs --tide-clock (0093)",
    )
    ap.add_argument(
        "--tide-clock-data", type=Path, help="a tide clock file to use in place of data/tideclock.json (tests)"
    )
    ap.add_argument(
        "--year-pages", action="store_true", help="a year page for each station with a book or calendar (0087)"
    )
    ap.add_argument("--hub-books", action="store_true", help="state and region pages name their coast books (0091)")
    ap.add_argument(
        "--state-year-pages",
        action="store_true",
        help="a page per state for its year pages; needs --year-pages (0090)",
    )
    ap.add_argument(
        "--previous",
        type=Path,
        help="directory holding the live sitemap.xml and lastmod.json: unchanged pages keep their lastmod",
    )
    args = ap.parse_args(argv)
    _needs(args)
    if args.ga4_id and not args.ga4_id.startswith("G-"):
        raise SystemExit("--ga4-id must look like G-XXXXXXX")
    if args.app_store_url and not args.app_store_url.startswith("https://apps.apple.com/"):
        raise SystemExit("--app-store-url must be an https://apps.apple.com/ link")
    if args.amazon_tag and not affiliate.valid_tag(args.amazon_tag):
        raise SystemExit("--amazon-tag must be an Associates tracking ID like tidehours-20")
    if args.print_shop_url and not printshop.valid_url(args.print_shop_url):
        raise SystemExit("--print-shop-url must be an Etsy shop address like https://www.etsy.com/shop/TideHours")
    try:
        booklets.load(args.booklets)
    except (OSError, ValueError) as err:
        raise SystemExit(f"booklets: {err}") from err
    try:
        booklets.load_states(args.state_books, args.booklets, tuple(catalog.STATE_NAMES))
    except (OSError, ValueError) as err:
        raise SystemExit(f"state books: {err}") from err
    try:
        calendars.load(args.calendars)
    except (OSError, ValueError) as err:
        raise SystemExit(f"calendars: {err}") from err
    try:
        posters.load(args.posters)
    except (OSError, ValueError) as err:
        raise SystemExit(f"posters: {err}") from err
    try:
        gifts.load(args.gifts)
    except (OSError, ValueError) as err:
        raise SystemExit(f"gifts: {err}") from err
    try:
        custom.load(args.custom_calendar)
    except (OSError, ValueError) as err:
        raise SystemExit(f"custom calendar: {err}") from err
    started = time.monotonic()
    cat = catalog.load()
    cfg = site.Config(
        args.base_url,
        args.ga4_id,
        args.app_store_url,
        _states(args.states),
        args.amazon_tag,
        args.print_shop_url,
        args.booklets,
        args.calendars,
        args.posters,
        args.gifts,
        state_books_file=args.state_books,
        custom_calendar_file=args.custom_calendar,
        king_feeds=args.king_feeds,
        flood=args.flood,
        live_water=args.live_water,
        flood_file=args.flood_data,
        tide_clock=args.tide_clock,
        tide_clock_file=args.tide_clock_data,
        tide_clock_links=args.tide_clock_links,
        year_pages=args.year_pages,
        state_year_pages=args.state_year_pages,
        hub_books=args.hub_books,
    )
    n = site.write(cat, cfg, parse_now(args.now), args.out, args.previous)
    print(f"tidehours: {n} pages in {time.monotonic() - started:.1f}s -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
