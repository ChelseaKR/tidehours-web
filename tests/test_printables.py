"""The page that lists every printable calendar and poster a build links to,
tide-calendars/ (docs/DECISIONS.md 0037): it is built from the two lists the
station pages use; it lists each town by state and town with a link to its
station page and the station page's own plain link to each Etsy listing; it
is in the sitemap; every English page's footer links to it and the Spanish
page's does not; its words name what the build has (calendars and posters,
calendars alone, posters alone); and a build with nothing to list has no
page and no link. Negative controls prove each check_site rule for the page
can fail, each asserting its sabotage changed the build.

The Guam listing ids below are made up. They live only in lists a test
writes to a temporary directory; the committed lists hold the real ones."""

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

from tidehours import calendars, catalog, cli, htmlq, posters, printables

NOW = "2026-11-01T11:20:00Z"
SHOP = "https://www.etsy.com/shop/TideHours"
# The states of the committed lists' stations.
STATES = "ME,CA,OR,MA,GA,MD,WA,FL,NH,NC,AK,SC,NJ,DE"
HUB = "tide-calendars/index.html"
# Every English footer ends with the moon calendar page (DECISIONS 0069).
MOON_FOOTER = ' · <a href="/moon-calendar/">Moon calendar 2027</a>'
FOOTER = ' · <a href="/tide-calendars/">Tide calendars and posters</a>'
# The title and description a search shows (0053), as the owner approved
# them on 2026-11-19; the counts are the committed lists'.
TITLE = "2027 tide calendars and tide charts by town | Tide Hours"
DESCRIPTION = (
    "Every predicted high and low tide of 2027 at one town, a month to a page: printable tide calendars for 40 "
    "towns in 14 states, and 8 year-of-tides posters."
)
HEADING = "Printable 2027 tide calendars and posters"
# What a calendar holds, under the intro (0053): the owner's approved
# sentence, word for word. It was the gifts page's calendars sentence (0041)
# when approved; 0061 has since lengthened that one, and the owner chose on
# 2026-12-09 to keep this sentence as approved, so it is pinned here.
ABOUT = (
    "Every predicted high and low tide of the year at one town, a month to a page, with the lowest tides of each "
    "month marked. Printable PDFs in US Letter and A4."
)
INTRO = (
    "Tide Hours sells printable 2027 tide calendars and year-of-tides posters, one town each, as digital downloads "
    "in the Tide Hours shop on Etsy. Each calendar shows sunrise and sunset on every day, with new and full moons "
    "in bold, in US Letter and A4, as a 12-month edition and a 14-month edition that adds the December before and "
    "the January after."
)
HOW = (
    "They are listed here by state. Each town's name links to its tide times on this site, and each calendar or "
    "poster links to its listing on Etsy."
)
# The committed lists as the page shows them: state -> town -> station id.
LISTED = {
    "Alaska": {"Homer": "9455558", "Seward": "9455090"},
    "California": {
        "Eureka": "9418767",
        "Fort Bragg": "9417426",
        "Half Moon Bay": "9414131",
        "La Jolla": "9410230",
        "Monterey": "9413450",
        "San Francisco": "9414290",
    },
    "Delaware": {"Lewes": "8557380"},
    "Florida": {"Fernandina Beach": "8720030", "New Smyrna Beach": "8721164", "St. Augustine": "8720587"},
    "Georgia": {"St. Simons Island": "8677344", "Tybee Island": "8670870"},
    "Maine": {
        "Bar Harbor": "8413320",
        "Eastport": "8410140",
        "Kennebunkport": "8418911",
        "Ogunquit": "8419317",
        "Old Orchard Beach": "8418445",
        "Portland": "8418150",
    },
    "Maryland": {"Ocean City": "8570283"},
    "Massachusetts": {
        "Brewster Flats": "8447241",
        "Duxbury": "8446166",
        "Gloucester": "8441841",
        "Hull": "8444351",
        "Newburyport": "8440466",
        "Plymouth": "8446493",
        "Provincetown": "8446121",
    },
    "New Hampshire": {"Portsmouth": "8423898"},
    "New Jersey": {"Cape May": "8536110"},
    "North Carolina": {"Atlantic Beach": "8656590", "Hatteras Island": "8654400", "Wrightsville Beach": "8658163"},
    "Oregon": {"Garibaldi": "9437540", "Newport": "9435380"},
    "South Carolina": {"Myrtle Beach": "8661070"},
    "Washington": {
        "Hood Canal": "9445478",
        "La Push": "9442396",
        "Long Beach": "9440581",
        "Olympia": "9446807",
        "Westport": "9441102",
    },
}
WITH_POSTER = {
    "Bar Harbor", "Eastport", "Homer", "Provincetown", "La Jolla", "Monterey", "San Francisco", "Half Moon Bay",
}  # fmt: skip
# San Francisco has a poster and no calendar.
POSTER_ONLY = {"San Francisco"}
BAR_HARBOR = (
    '<li data-printable="8413320"><a href="/stations/8413320/">Bar Harbor</a>: '
    '<a href="https://www.etsy.com/listing/4614956632" rel="noopener">2027 Tide Calendar: Bar Harbor</a>, '
    '<a href="https://www.etsy.com/listing/4616234122" rel="noopener">2027 Tide Poster: Bar Harbor</a></li>'
)
SAN_FRANCISCO = (
    '<li data-printable="9414290"><a href="/stations/9414290/">San Francisco</a>: '
    '<a href="https://www.etsy.com/listing/4617418953" rel="noopener">2027 Tide Poster: San Francisco</a></li>'
)
SEWARD = (
    '<li data-printable="9455090"><a href="/stations/9455090/">Seward</a>: '
    '<a href="https://www.etsy.com/listing/4616144439" rel="noopener">2027 Tide Calendar: Seward</a></li>'
)
# Guam, for the builds with one kind only.
STATION = "1630000"  # Apra Harbor
OTHER_STATION = "1631428"
CALENDAR = {"listing": "1234567890", "year": 2027, "title": "2027 Tide Calendar: Apra Harbor"}
POSTER = {"listing": "1234567891", "year": 2027, "title": "2027 Tide Poster: Apra Harbor"}

# The home page's line to the page (0053), as the owner approved it.
HOME_LINE = "Printable 2027 tide calendars for 40 towns are listed by state."
HOME_LABEL = "Printable 2027 tide calendars"
# Words the site's copy never uses (the owner's wording rules): no water
# sports or harvest words, no urgency, and never "no tracking".
BANNED = re.compile(
    r"fish|boat|surf|clam|tide[- ]?pool|swim|div(e|ing)\b|hurry|last chance|don.t miss|limited|deadline|"
    r"\bsoon\b|\bnow\b|today only|in time|order by|no tracking",
    re.I,
)

ETSY_A = re.compile(r'<a\b[^>]*href="(https?://[^"]*etsy\.[^"]*)"[^>]*>', re.I)
LI = re.compile(r'<li data-printable="[^"]*">.*?</li>', re.S)
H2 = re.compile(r"<h2[^>]*>(.*?)</h2>", re.S)
# The words and signs test_print_shop.py refuses (no claim, price or rating).
FORBIDDEN = re.compile(r"\b(best|top|only|first|cheap|deals?|rated|official)\b|[$%★]", re.I)


def write_list(path: Path, key: str, entries: Any) -> Path:
    path.write_text(json.dumps({key: entries}), encoding="utf-8")
    return path


def build(out: Path, *extra: str, now: str = NOW, states: str = "GU") -> Path:
    assert cli.main(["--out", str(out), "--now", now, "--states", states, *extra]) == 0
    return out


@pytest.fixture(scope="module")
def lists(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    d = tmp_path_factory.mktemp("lists")
    return {
        "no calendars": write_list(d / "no-calendars.json", "calendars", {}),
        "no posters": write_list(d / "no-posters.json", "posters", {}),
        "calendar": write_list(d / "calendar.json", "calendars", {STATION: CALENDAR}),
        "poster": write_list(d / "poster.json", "posters", {OTHER_STATION: POSTER}),
    }


@pytest.fixture(scope="module")
def committed(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The committed lists, in the states of their stations, with the print
    shop on: how the site is published."""
    return build(tmp_path_factory.mktemp("committed"), "--print-shop-url", SHOP, states=STATES)


@pytest.fixture(scope="module")
def none(tmp_path_factory: pytest.TempPathFactory, lists: dict[str, Path]) -> Path:
    return build(
        tmp_path_factory.mktemp("none"),
        "--calendars",
        str(lists["no calendars"]),
        "--posters",
        str(lists["no posters"]),
    )


@pytest.fixture(scope="module")
def calendars_only(tmp_path_factory: pytest.TempPathFactory, lists: dict[str, Path]) -> Path:
    return build(
        tmp_path_factory.mktemp("calendars"),
        "--calendars",
        str(lists["calendar"]),
        "--posters",
        str(lists["no posters"]),
    )


@pytest.fixture(scope="module")
def posters_only(tmp_path_factory: pytest.TempPathFactory, lists: dict[str, Path]) -> Path:
    return build(
        tmp_path_factory.mktemp("posters"), "--calendars", str(lists["no calendars"]), "--posters", str(lists["poster"])
    )


@pytest.fixture(scope="module")
def check_site() -> Any:
    path = Path(__file__).resolve().parent.parent / "scripts" / "check_site.py"
    spec = importlib.util.spec_from_file_location("check_site_for_printables", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def the_catalog() -> catalog.Catalog:
    return catalog.load()


def read(root: Path, rel: str) -> str:
    return (root / rel / "index.html").read_text(encoding="utf-8")


def plain(html: str) -> str:
    return htmllib.unescape(re.sub(r"<[^>]+>", "", html)).strip()


def pages(root: Path) -> list[Path]:
    return sorted(root.rglob("*.html"))


def main_of(html: str) -> str:
    return html[html.index("<main") : html.index("</main>")]


def problems(
    check_site: Any, root: Path, url: str = "", calendar_file: Path | None = None, poster_file: Path | None = None
) -> list[str]:
    """What check_site's main does for Etsy and for the page that lists the
    calendars and posters."""
    want_calendars, undated_calendars = check_site.calendar_pages(root, calendars.load(calendar_file))
    want_posters, undated_posters = check_site.poster_pages(root, posters.load(poster_file))
    found: list[str] = undated_calendars + undated_posters
    found += check_site.check_print_shop(root, pages(root), url, want_calendars, want_posters)
    found += check_site.check_printables(root, pages(root), the_catalog(), want_calendars, want_posters)
    return found


# The words


def test_kind_names_what_the_build_has() -> None:
    assert printables.kind(True, True) == "both"
    assert printables.kind(True, False) == "calendars"
    assert printables.kind(False, True) == "posters"
    assert printables.kind(False, False) is None
    assert printables.link(None) is None
    assert printables.link("both") == {"path": "tide-calendars/", "label": "Tide calendars and posters"}
    assert printables.link("calendars") == {"path": "tide-calendars/", "label": "Tide calendars"}
    assert printables.link("posters") == {"path": "tide-calendars/", "label": "Tide posters"}
    assert printables.block({}, {}, {}) is None
    assert printables.notice(None, None) is None


def test_the_copy_makes_no_claim_and_names_no_price() -> None:
    copy = json.loads(printables.COPY.read_text(encoding="utf-8"))
    prose = [v for v in copy.values() if isinstance(v, str)]
    prose += [word for words in copy["kinds"].values() for word in words.values()]
    assert len(prose) > 10
    for text in prose:
        assert FORBIDDEN.search(text) is None, text
        assert "track" not in text.lower(), text


def test_calendars_and_posters_of_two_years_name_no_year() -> None:
    cat = the_catalog()
    station, other = cat.station(STATION), cat.station(OTHER_STATION)
    assert station is not None and other is not None
    calendar = calendars.Calendar("1234567890", 2027, "2027 Tide Calendar: Apra Harbor")
    poster = posters.Poster("1234567891", 2028, "2028 Tide Poster: Pago Bay")
    one = printables.block({STATION: calendar}, {}, {STATION: station})
    two = printables.block({STATION: calendar}, {OTHER_STATION: poster}, {STATION: station, OTHER_STATION: other})
    assert one is not None and two is not None
    assert one["heading"] == "Printable 2027 tide calendars"
    assert one["title"] == "2027 tide calendars and tide charts by town"
    # Two years: no year anywhere, so the search title and description fall
    # back to 0037's words (0053).
    assert two["heading"] == two["title"] == "Printable tide calendars and posters"
    assert two["description"].startswith("Printable tide calendars and posters from Tide Hours, one town each")
    assert "20" not in two["intro"] and "  " not in two["intro"]
    # By town within the state; the calendar before the poster.
    (guam,) = two["states"]
    assert (guam.code, guam.name) == ("gu", "Guam")
    assert [t.name for t in guam.towns] == ["Apra Harbor", "Pago Bay"]
    both = printables.block({STATION: calendar}, {STATION: poster}, {STATION: station})
    assert both is not None
    assert [i.title for i in both["states"][0].towns[0].items] == [calendar.title, poster.title]


def test_a_station_without_a_state_is_listed_last() -> None:
    cat = the_catalog()
    stateless = next(s for s in cat.stations if not s.state)
    station = cat.station(STATION)
    assert station is not None
    calendar = calendars.Calendar("1234567890", 2027, "2027 Tide Calendar: Apra Harbor")
    poster = posters.Poster("1234567891", 2027, "2027 Tide Poster: Somewhere")
    found = printables.states({STATION: calendar}, {stateless.id: poster}, {STATION: station, stateless.id: stateless})
    assert [(s.code, s.name) for s in found] == [("gu", "Guam"), ("other", "Other places")]


# The page, as the site is published


def test_the_page_lists_the_committed_calendars_and_posters(committed: Path, check_site: Any) -> None:
    html = read(committed, "tide-calendars")
    assert f"<title>{TITLE}</title>" in html
    assert (
        f'<meta name="description" content="{htmllib.escape(DESCRIPTION, quote=True).replace("&#x27;", "&#39;")}">'
        in html
    )
    assert len(TITLE) <= 60 and len(DESCRIPTION) <= 155
    assert '<link rel="canonical" href="https://tidehours.com/tide-calendars/">' in html
    assert "noindex" not in html
    main = main_of(html)
    assert [plain(h) for h in re.findall(r"<h1>.*?</h1>", main, re.S)] == [HEADING]
    # The state book sentences (docs/DECISIONS.md 0075) and Amazon's
    # disclosure (0076) are test_calendar_books.py's.
    paragraphs = [p for p in re.findall(r"<p[ >].*?</p>", main, re.S) if 'class="state-book' not in p]
    assert [plain(p) for p in paragraphs] == [INTRO, ABOUT, HOW]
    # By state, then by town: each town once, with its station page first.
    assert [plain(h) for h in H2.findall(main)] == list(LISTED)
    want = [
        (station_id, town, 3 if town in WITH_POSTER - POSTER_ONLY else 2)
        for towns in LISTED.values()
        for town, station_id in towns.items()
    ]
    items = LI.findall(main)
    found = [
        (m.group(1), plain(m.group(2)), item.count("<a "))
        for item in items
        if (m := re.match(r'<li data-printable="(\d+)"><a href="/stations/\1/">(.*?)</a>: ', item))
    ]
    assert found == want and len(found) == 41
    assert BAR_HARBOR in main and SEWARD in main and SAN_FRANCISCO in main
    # Exactly the 48 listings the station pages link to, each once, plain.
    listed = [c.url for c in calendars.load().values()] + [p.url for p in posters.load().values()]
    assert len(listed) == 48
    assert sorted(ETSY_A.findall(html)) == sorted(listed)
    for a in re.findall(r"<a\b[^>]*etsy[^>]*>", html):
        assert re.fullmatch(r'<a href="https://www\.etsy\.com/listing/[1-9][0-9]{9}" rel="noopener">', a), a
    # The state books' tagged links and Amazon's disclosure (0075, 0076)
    # are test_calendar_books.py's; everything else on the page is plain.
    etsy_main = re.sub(r'<p class="state-book[^"]*"[^>]*>.*?</p>', "", main, flags=re.S)
    for unwanted in ("?", "utm_", "ref=shop", "data-ga", "sponsored", "nofollow", "<img", "$", "<script", "<table"):
        assert unwanted not in etsy_main, unwanted
    assert FORBIDDEN.search(plain(main)) is None
    # Each town's poster is the one its own station page links to.
    for towns in LISTED.values():
        for station_id in towns.values():
            page = read(committed, f"stations/{station_id}")
            item = next(i for i in items if f'data-printable="{station_id}"' in i)
            assert ETSY_A.findall(item) == ETSY_A.findall(page), station_id
    assert problems(check_site, committed, SHOP) == []


def test_the_page_keeps_the_promises_and_the_gates(committed: Path, check_site: Any) -> None:
    html = read(committed, "tide-calendars")
    assert check_site.check_page(committed, committed / HUB) == []
    assert len(html.encode()) < check_site.MAX_PAGE_BYTES
    for promise in ("Predictions, not observations. Not for navigation.", "not a NOAA product", "NOAA CO-OPS"):
        assert promise in html, promise
    # No structured data: nothing here is a product or an offer to a crawler.
    assert "application/ld+json" not in html
    assert '<meta name="dateModified" content="2026-11-01">' in html
    assert html.count("<h1>") == 1 and '<nav class="crumbs"' not in html
    ids = re.findall(r'\bid="([^"]*)"', html)
    assert len(ids) == len(set(ids))
    for labelled in re.findall(r'aria-labelledby="([^"]*)"', html):
        assert labelled in ids, labelled


def test_the_page_is_in_the_sitemap_and_llms_txt(committed: Path) -> None:
    sitemap = (committed / "sitemap.xml").read_text(encoding="utf-8")
    assert "<loc>https://tidehours.com/tide-calendars/</loc><lastmod>2026-11-01</lastmod>" in sitemap
    assert "/tide-calendars/" in json.loads((committed / "lastmod.json").read_text(encoding="utf-8"))["pages"]
    # llms.txt lists the page (docs/DECISIONS.md 0046) and still never names Etsy.
    llms_txt = (committed / "llms.txt").read_text(encoding="utf-8")
    assert (
        "- [Printable 2027 tide calendars and posters](https://tidehours.com/tide-calendars/): "
        "every printable calendar and poster, by state\n"
    ) in llms_txt
    assert "etsy" not in llms_txt.lower()
    robots = (committed / "robots.txt").read_text(encoding="utf-8")
    assert "tide-calendars" not in robots and "etsy" not in robots.lower()


def test_every_english_footer_links_to_the_page(committed: Path) -> None:
    files = [*pages(committed)]
    assert committed / "404.html" in files and len(files) > 1_000
    for f in files:
        html = f.read_text(encoding="utf-8")
        rel = f.relative_to(committed).as_posix()
        if rel == "es/king-tides/index.html":
            assert "tide-calendars" not in html
            continue
        # The home page links to it twice: its line to the page, then the
        # footer (0053).
        assert html.count('href="/tide-calendars/"') == (2 if rel == "index.html" else 1), rel
        footer = html[html.index('<footer class="site-footer">') :]
        assert (
            '<p><a href="/privacy/">Privacy</a> · <a href="/terms/">Terms</a> · <a href="/about/">About</a>'
            f"{FOOTER}{MOON_FOOTER}</p>" in footer
        ), rel


def test_the_sample_for_the_accessibility_checks_has_the_page(committed: Path, none: Path) -> None:
    path = Path(__file__).resolve().parent.parent / "scripts" / "site_sample.py"
    spec = importlib.util.spec_from_file_location("site_sample_for_printables", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sample = module.sample(committed)
    assert sample.count("tide-calendars/") == 1
    for station_id in posters.load():
        assert f"stations/{station_id}/" in sample
    assert "tide-calendars/" not in module.sample(none)


# What the build has decides the words, and whether there is a page


def test_nothing_to_list_leaves_no_page_and_no_link(none: Path, lists: dict[str, Path], check_site: Any) -> None:
    assert not (none / "tide-calendars").exists()
    for f in sorted(none.rglob("*")):
        if f.is_file() and f.suffix in (".html", ".xml", ".txt", ".json"):
            assert "tide-calendars" not in f.read_text(encoding="utf-8"), f
    assert problems(check_site, none, "", lists["no calendars"], lists["no posters"]) == []


@pytest.mark.parametrize(
    ("fixture", "title", "heading", "footer", "intro", "how", "privacy"),
    [
        (
            "calendars_only",
            "2027 tide calendars and tide charts by town",
            "Printable 2027 tide calendars",
            "Tide calendars",
            "Tide Hours sells printable 2027 tide calendars, one town each, as digital downloads in the Tide Hours "
            "shop on Etsy. Each calendar shows sunrise and sunset on every day, with new and full moons in bold, in "
            "US Letter and A4, as a 12-month edition and a 14-month edition that adds the December before and the "
            "January after.",
            "They are listed here by state. Each town's name links to its tide times on this site, and each calendar "
            "links to its listing on Etsy.",
            "The tide calendars page, and the station pages of towns with a printable calendar, link to those "
            "calendars in the Tide Hours shop on Etsy.",
        ),
        (
            "posters_only",
            "Printable 2027 tide posters",
            "Printable 2027 tide posters",
            "Tide posters",
            "Tide Hours sells printable 2027 year-of-tides posters, one town each, as digital downloads in the Tide "
            "Hours shop on Etsy.",
            "They are listed here by state. Each town's name links to its tide times on this site, and each poster "
            "links to its listing on Etsy.",
            "The tide posters page, and the station pages of towns with a printable poster, link to those posters "
            "in the Tide Hours shop on Etsy.",
        ),
    ],
)
def test_the_words_name_only_what_the_build_has(
    request: pytest.FixtureRequest,
    lists: dict[str, Path],
    check_site: Any,
    fixture: str,
    title: str,
    heading: str,
    footer: str,
    intro: str,
    how: str,
    privacy: str,
) -> None:
    root: Path = request.getfixturevalue(fixture)
    html = read(root, "tide-calendars")
    main = main_of(html)
    assert f"<title>{title} | Tide Hours</title>" in html
    assert [plain(h) for h in re.findall(r"<h1>.*?</h1>", main, re.S)] == [heading]
    about = [ABOUT] if fixture == "calendars_only" else []
    assert [plain(p) for p in re.findall(r"<p[ >].*?</p>", main, re.S)] == [intro, *about, how]
    assert [plain(h) for h in H2.findall(main)] == ["Guam"]
    assert len(LI.findall(main)) == 1 and len(ETSY_A.findall(html)) == 1
    assert f' · <a href="/tide-calendars/">{footer}</a>{MOON_FOOTER}</p>' in read(root, "")
    assert privacy in plain(read(root, "privacy"))
    other = "poster" if fixture == "calendars_only" else "calendar"
    # The footer's "Moon calendar 2027" (DECISIONS 0069) is not a tide calendar.
    privacy_text = plain(read(root, "privacy")).lower().replace("moon calendar 2027", "")
    assert other not in plain(main).lower() and other not in privacy_text
    calendar_file = lists["calendar" if fixture == "calendars_only" else "no calendars"]
    poster_file = lists["poster" if fixture == "posters_only" else "no posters"]
    assert problems(check_site, root, "", calendar_file, poster_file) == []


def test_the_page_leaves_with_the_links_on_january_1_2028(tmp_path: Path, check_site: Any) -> None:
    after = build(tmp_path / "2028", "--print-shop-url", SHOP, now="2028-01-01T11:20:00Z", states="ME,NH")
    assert not (after / "tide-calendars").exists()
    assert not any("tide-calendars" in f.read_text(encoding="utf-8") for f in pages(after))
    assert "tide-calendars" not in (after / "sitemap.xml").read_text(encoding="utf-8")
    assert problems(check_site, after, SHOP) == []


# The title, description, sentence and home line a search sees (0053),
# read back with htmlq


def els(root: Path, rel: str) -> list[htmlq.Element]:
    return htmlq.read(read(root, rel))


def one_text(elements: list[htmlq.Element], tag: str) -> list[str]:
    return [el.text for el in htmlq.tagged(elements, tag)]


def test_the_search_title_and_description_count_the_build(committed: Path) -> None:
    page = els(committed, "tide-calendars")
    assert one_text(page, "title") == [TITLE]
    assert htmlq.meta(page, "description") == DESCRIPTION
    assert len(TITLE) <= 60 and len(DESCRIPTION) <= 155
    # The counts are the committed lists', recounted here: the towns with a
    # calendar, the states they are in, and the posters.
    listed = calendars.load()
    in_states = {s.state for sid in listed if (s := the_catalog().station(sid)) is not None and s.state}
    counts = (len(listed), len(in_states), len(posters.load()))
    assert counts == (40, 14, 8)
    assert DESCRIPTION.endswith(f"for {counts[0]} towns in {counts[1]} states, and {counts[2]} year-of-tides posters.")
    # The heading is unchanged; the approved sentence appears once, word for
    # word, after the intro.
    assert one_text(page, "h1") == [HEADING]
    about = htmlq.marked(page, "data-printables-about", "p")
    assert [p.text for p in about] == [ABOUT]
    assert [p.text for p in htmlq.tagged(page, "p")].count(ABOUT) == 1
    lead = [p for p in htmlq.tagged(page, "p") if p.attrs.get("class") == "lead"]
    assert [p.text for p in lead] == [INTRO] and page.index(lead[0]) < page.index(about[0])


def test_the_home_page_has_one_line_to_the_page(committed: Path) -> None:
    home = els(committed, "")
    line = htmlq.marked(home, "data-home-printables", "p")
    assert [(p.text, p.links) for p in line] == [(HOME_LINE, [("/tide-calendars/", HOME_LABEL)])]
    assert f"{HOME_LABEL} for {len(calendars.load())} towns are listed by state." == HOME_LINE
    # After the king tides section, before "What these numbers are".
    ids = {el.attrs.get("id"): i for i, el in enumerate(home) if el.tag == "h2"}
    assert ids["kt"] < home.index(line[0]) < ids["what"]


def test_one_calendar_reads_in_the_singular_and_posters_alone_keep_the_old_words(
    calendars_only: Path, posters_only: Path, none: Path
) -> None:
    page = els(calendars_only, "tide-calendars")
    assert htmlq.meta(page, "description") == (
        "Every predicted high and low tide of 2027 at one town, a month to a page: printable tide calendars for 1 "
        "town in 1 state."
    )
    line = htmlq.marked(els(calendars_only, ""), "data-home-printables", "p")
    assert [p.text for p in line] == ["Printable 2027 tide calendar for 1 town is listed by state."]
    # Posters alone: no calendar to describe, so the title, description and
    # heading are 0037's, with no sentence and no home line.
    page = els(posters_only, "tide-calendars")
    assert one_text(page, "title") == ["Printable 2027 tide posters | Tide Hours"]
    assert htmlq.meta(page, "description") == (
        "Printable 2027 tide posters from Tide Hours, one town each, listed by state, with links to each town's "
        "tide times and its Etsy listing."
    )
    assert htmlq.marked(page, "data-printables-about") == []
    for root in (posters_only, none):
        assert htmlq.marked(els(root, ""), "data-home-printables") == []


def test_the_new_words_keep_the_wording_rules(committed: Path) -> None:
    copy = json.loads(printables.COPY.read_text(encoding="utf-8"))
    new = [copy[k] for k in ("searchTitle", "searchDescription", "searchPosters", "about", "homeLabel", "homeAfter")]
    new += [copy["homeLabelOne"], copy["homeAfterOne"], TITLE, DESCRIPTION, ABOUT, HOME_LINE]
    for text in new:
        assert BANNED.search(text) is None, text
        assert FORBIDDEN.search(text) is None, text
    page = els(committed, "tide-calendars")
    shown = [*one_text(page, "title"), htmlq.meta(page, "description") or ""]
    shown += [p.text for p in htmlq.marked(page, "data-printables-about")]
    shown += [p.text for p in htmlq.marked(els(committed, ""), "data-home-printables")]
    for text in shown:
        assert BANNED.search(text) is None, text


# Negative controls for check_site

PAGE = f"stations/{STATION}/index.html"
URL = "https://www.etsy.com/listing/1234567890"
LINK = f'<a href="{URL}" rel="noopener">2027 Tide Calendar: Apra Harbor</a>'
ITEM = f'<li data-printable="{STATION}"><a href="/stations/{STATION}/">Apra Harbor</a>: {LINK}</li>'
DIFFER = f"{HUB}: the towns listed differ, or their order"
ONE_FOOTER = ' · <a href="/tide-calendars/">Tide calendars</a>'
HOME_ONE = '<p data-home-printables><a href="/tide-calendars/">Printable 2027 tide calendar</a> for 1 town is listed by state.</p>'
Sabotage = Callable[[str], str]


def swap(old: str, new: str) -> Sabotage:
    return lambda text: text.replace(old, new)


# name -> (the file to break, how, the problem check_site must report), on a
# build with one calendar, no poster and the print shop off.
BROKEN: dict[str, tuple[str, Sabotage, str]] = {
    "town missing": (HUB, swap(ITEM, ""), DIFFER),
    "town twice": (HUB, swap(ITEM, ITEM + ITEM), DIFFER),
    "another station's page": (HUB, swap(f'href="/stations/{STATION}/"', f'href="/stations/{OTHER_STATION}/"'), DIFFER),
    "another town's name": (HUB, swap(">Apra Harbor</a>: ", ">Agana</a>: "), DIFFER),
    "another listing": (HUB, swap(URL, "https://www.etsy.com/listing/9999999999"), DIFFER),
    "slug": (HUB, swap(f'"{URL}"', f'"{URL}/2027-tide-calendar-apra-harbor"'), DIFFER),
    "query string": (HUB, swap(f'"{URL}"', f'"{URL}?ref=tidehours"'), DIFFER),
    "tracking parameter": (HUB, swap(f'"{URL}"', f'"{URL}?utm_source=tidehours"'), DIFFER),
    "another title": (HUB, swap(">2027 Tide Calendar: Apra Harbor<", ">Buy the calendar<"), DIFFER),
    "sponsored rel": (
        HUB,
        swap(f'href="{URL}" rel="noopener"', f'href="{URL}" rel="sponsored nofollow noopener"'),
        f"{HUB}: {URL} rel is ['nofollow', 'noopener', 'sponsored']",
    ),
    "click event": (
        HUB,
        swap(f'href="{URL}" rel="noopener"', f'href="{URL}" rel="noopener" data-ga-event="calendar_click"'),
        f"{HUB}: a listing link carries a click event",
    ),
    "the shop too": (
        HUB,
        swap("</main>", '<p><a href="https://www.etsy.com/shop/TideHours" rel="noopener">The shop</a></p></main>'),
        f"{HUB}: 2 etsy links, one for each listing expected",
    ),
    "json-ld": (
        HUB,
        swap("</head>", f'<script type="application/ld+json">{{"@type": "Product", "url": "{URL}"}}</script></head>'),
        f"{HUB}: etsy in JSON-LD",
    ),
    "another title tag": (
        HUB,
        swap("<title>2027 tide calendars and tide charts by town |", "<title>Tide calendars from $8 |"),
        f"{HUB}: title ['Tide calendars from $8 | Tide Hours']",
    ),
    "a price in the words": (
        HUB,
        swap("one town each, as digital", "one town each, $8, as digital"),
        f"{HUB}: the heading and the paragraphs are",
    ),
    "an extra paragraph": (
        HUB,
        swap("</main>", "<p>Rated five stars.</p></main>"),
        f"{HUB}: the heading and the paragraphs are",
    ),
    "no page": (HUB, lambda text: "", f"{HUB}: no page, though station pages link to a calendar or poster"),
    "another description": (
        HUB,
        swap("calendars for 1 town in 1 state.", "calendars for 2 towns in 1 state."),
        f"{HUB}: description",
    ),
    "the sentence on what a calendar holds dropped": (
        HUB,
        swap(f"<p data-printables-about>{ABOUT}</p>", ""),
        f"{HUB}: the heading and the paragraphs are",
    ),
    "home line missing": (
        "index.html",
        swap(HOME_ONE, ""),
        "index.html: the line to tide-calendars/ is []",
    ),
    "home line miscounted": (
        "index.html",
        swap("for 1 town is listed", "for 40 towns are listed"),
        "index.html: the line to tide-calendars/ is",
    ),
    "home line twice": (
        "index.html",
        swap(HOME_ONE, HOME_ONE + HOME_ONE),
        "index.html: 3 links to tide-calendars/, exactly 2 expected",
    ),
    "footer link missing": (
        "about/index.html",
        swap(ONE_FOOTER, ""),
        "about/index.html: 0 links to tide-calendars/, exactly 1 expected",
    ),
    "footer link twice": (
        PAGE,
        swap(ONE_FOOTER, ONE_FOOTER + ONE_FOOTER),
        f"{PAGE}: 2 links to tide-calendars/, exactly 1 expected",
    ),
    "on the spanish page": (
        "es/king-tides/index.html",
        swap("</footer>", '<p><a href="/tide-calendars/">Calendarios</a></p></footer>'),
        "es/king-tides/index.html: 1 links to tide-calendars/, exactly 0 expected",
    ),
}


@pytest.mark.parametrize("name", sorted(BROKEN))
def test_check_site_catches_a_broken_list_page(
    calendars_only: Path, lists: dict[str, Path], tmp_path: Path, check_site: Any, name: str
) -> None:
    """Negative controls: each sabotage must change the build and be reported."""
    rel, sabotage, expect = BROKEN[name]
    bad = tmp_path / "bad"
    shutil.copytree(calendars_only, bad)
    assert problems(check_site, bad, "", lists["calendar"], lists["no posters"]) == []
    target = bad / rel
    was = target.read_text(encoding="utf-8")
    now = sabotage(was)
    assert now != was  # the sabotage applied
    if now:
        target.write_text(now, encoding="utf-8")
    else:
        target.unlink()
    found = problems(check_site, bad, "", lists["calendar"], lists["no posters"])
    assert any(p.startswith(expect) for p in found), found


def test_check_site_catches_a_list_page_in_a_build_with_nothing_to_list(
    none: Path, calendars_only: Path, lists: dict[str, Path], tmp_path: Path, check_site: Any
) -> None:
    """Negative control: the page, copied into a build whose lists are empty."""
    bad = tmp_path / "bad"
    shutil.copytree(none, bad)
    assert problems(check_site, bad, "", lists["no calendars"], lists["no posters"]) == []
    shutil.copytree(calendars_only / "tide-calendars", bad / "tide-calendars")
    assert (bad / HUB).is_file()  # the sabotage applied
    found = problems(check_site, bad, "", lists["no calendars"], lists["no posters"])
    assert f"{HUB}: a list of calendars and posters in a build with none to list" in found
    assert f"{HUB}: mentions etsy with no shop address set" in found
    assert f"{HUB}: 1 links to tide-calendars/, exactly 0 expected" in found
