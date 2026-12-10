"""The owner's wording set of 2026-11-17 (docs/DECISIONS.md 0052): one
sentence on the English king-tide page naming its places with a printable
calendar or poster, the tide gifts page's shorter description, the home
page's title and its list of places. The set's Prints section on the state
calendars shipped with 0051 (tests/test_king_shop_link.py), and the state
calendars carry no sentence of this set's: their Prints section names their
calendar towns.

Pages are read back with tidehours.htmlq (the standard library's HTML
parser), never by matching markup with a regular expression."""

from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from tidehours import cli, gifts, htmlq, kingprint, kingtides, site
from tidehours.calendars import Calendar
from tidehours.catalog import load
from tidehours.posters import Poster

NOW = "2026-11-17T11:20:00Z"
SHOP = "https://www.etsy.com/shop/TideHours"
COMMITTED_GIFTS = Path(gifts.__file__).parent / "copy" / "gifts.json"
CALENDARS = ("king-tides/washington/", "king-tides/oregon/", "king-tides/california/")

# The hub's sentence as the owner approved it on 2026-11-17, word for word.
# Her sentences for the state calendars are not built: with 0051's
# calendar-towns sentence live there, this one is the hub's only (her
# default of 2026-11-19).
HUB = "king-tides/"
SENTENCE = (
    "Half Moon Bay, La Jolla, Monterey, Garibaldi, Newport, Olympia, Eureka and San Francisco each have a "
    "printable 2027 tide calendar or poster. It is listed on that place's tide page."
)
LINKS = [
    ("/stations/9414131/", "Half Moon Bay"),
    ("/stations/9410230/", "La Jolla"),
    ("/stations/9413450/", "Monterey"),
    ("/stations/9437540/", "Garibaldi"),
    ("/stations/9435380/", "Newport"),
    ("/stations/9446807/", "Olympia"),
    ("/stations/9418767/", "Eureka"),
    ("/stations/9414290/", "San Francisco"),
]
GIFTS_DESCRIPTION = (
    "Gifts from Tide Hours, listed by kind and by town: custom tide chart prints, tide posters, 2027 tide "
    "calendars, tide art prints and 19 more kinds."
)
HOME_TITLE = "Tide Hours: tide times today for every US tide station"
# The home list in the full site, by the name each station's page leads
# with: the twelve places of the December search plan's fix 7, then the
# eight the owner added on 2026-11-17 (W7).
HOME_PLACES = [
    ("/stations/1612340/", "Oʻahu (Honolulu, HI)"),
    ("/stations/1615680/", "Maui (Kahului, HI)"),
    ("/stations/1611400/", "Kauaʻi (Nāwiliwili, HI)"),
    ("/stations/8771450/", "Galveston, Galveston Channel, TX"),
    ("/stations/9411340/", "Santa Barbara, CA"),
    ("/stations/8443970/", "Boston, MA"),
    ("/stations/8665530/", "Charleston (Customhouse Wharf), SC"),
    ("/stations/8413320/", "Bar Harbor, ME"),
    ("/stations/9455920/", "Anchorage, Knik Arm, AK"),
    ("/stations/9413450/", "Monterey, Monterey Bay, CA"),
    ("/stations/8465233/", "Branford, Branford River, CT"),
    ("/stations/8677344/", "St. Simons Island (St. Simons Light, GA)"),
    ("/stations/9414131/", "Pillar Point Harbor, Half Moon Bay, CA"),
    ("/stations/9410230/", "La Jolla (Scripps Institution Wharf), CA"),
    ("/stations/8410140/", "Eastport, ME"),
    ("/stations/8418150/", "Portland, ME"),
    ("/stations/9437540/", "Garibaldi, OR"),
    ("/stations/9435380/", "Southbeach, OR"),
    ("/stations/8418911/", "Kennebunkport, ME"),
    ("/stations/9455558/", "Homer, Coal Point, Kachemak Bay, AK"),
]


def build(out: Path, *args: str, states: str = "WA,OR,CA") -> Path:
    assert cli.main(["--out", str(out), "--now", NOW, "--states", states, *args]) == 0
    return out


@pytest.fixture(scope="module")
def published(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The West Coast states with every committed list and the shop on."""
    return build(tmp_path_factory.mktemp("published"), "--print-shop-url", SHOP, "--gifts", str(COMMITTED_GIFTS))


@pytest.fixture(scope="module")
def empty_lists(tmp_path_factory: pytest.TempPathFactory) -> dict[str, str]:
    d = tmp_path_factory.mktemp("lists")
    out = {}
    for name in ("booklets", "calendars", "posters"):
        (d / f"{name}.json").write_text(json.dumps({name: {}}), encoding="utf-8")
        out[name] = str(d / f"{name}.json")
    return out


@pytest.fixture(scope="module")
def bare(tmp_path_factory: pytest.TempPathFactory, empty_lists: dict[str, str]) -> Path:
    """No shop address and no calendar, poster or booklet listed."""
    args = [arg for name, path in empty_lists.items() for arg in (f"--{name}", path)]
    return build(tmp_path_factory.mktemp("bare"), *args)


@pytest.fixture(scope="module")
def check_site() -> Any:
    spec = importlib.util.spec_from_file_location("check_site", Path(__file__).parent.parent / "scripts/check_site.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def page(root: Path, rel: str) -> list[htmlq.Element]:
    return htmlq.read((root / rel / "index.html").read_text(encoding="utf-8"))


def write(root: Path, rel: str, old: str, new: str) -> None:
    f = root / rel / "index.html"
    text = f.read_text(encoding="utf-8")
    assert old in text  # the sabotage applies
    f.write_text(text.replace(old, new, 1), encoding="utf-8")


# The sentence naming places with a printable calendar or poster (W6, part 2, on the hub only)


def test_the_hub_names_its_places_with_a_printable(published: Path) -> None:
    found = htmlq.marked(page(published, HUB), "data-kt-printables")
    assert [el.tag for el in found] == ["p"]
    assert found[0].text == SENTENCE
    assert found[0].links == LINKS  # each name to its own tide page, and no link to a shop
    for rel in ("es/king-tides/", *CALENDARS):
        assert htmlq.marked(page(published, rel), "data-kt-printables") == [], rel


def test_the_state_calendars_keep_one_prints_section(published: Path) -> None:
    """The calendars name their towns in 0051's Prints section, once; this
    set adds no second section and no sentence of its own."""
    for rel in CALENDARS:
        elements = page(published, rel)
        assert len(htmlq.marked(elements, "data-print-shop")) == 1, rel
        assert len(htmlq.marked(elements, "data-shop-towns")) == 1, rel


def test_the_sentence_sits_under_the_next_king_tides(published: Path) -> None:
    """On the hub, after the table of the next king tides by place and
    before "What is a king tide?". Since 0067 the Prints section sits right
    after the state lines, above that table, so it comes first."""
    marks = ("kt-next", "print-shop", "kt-definition")
    order = [
        el.attrs.get("id") or "sentence"
        for el in page(published, HUB)
        if "data-kt-printables" in el.attrs or el.attrs.get("id") in marks
    ]
    assert order == ["kt-next", "print-shop", "sentence", "kt-definition"]


def test_no_sentence_without_a_calendar_or_poster(bare: Path) -> None:
    for rel in (HUB, *CALENDARS):
        assert htmlq.marked(page(bare, rel), "data-kt-printables") == [], rel


def _season(state: str, sid: str) -> kingtides.StationSeason:
    return kingtides.StationSeason(state, sid, "place", "noaa", 1.0, [])


def test_sentence_words_follow_what_is_listed() -> None:
    seasons = [_season("CA", "1"), _season("CA", "2"), _season("OR", "3"), _season("WA", "4")]
    cal = {"1": Calendar("1000000001", 2027, "2027 Tide Calendar: Alpha Bay")}
    post = {"2": Poster("1000000002", 2027, "2027 Tide Poster: Beta Point")}
    one = kingprint.sentence(seasons, cal, {})
    assert one is not None
    assert kingprint.text_of(one) == "Alpha Bay has a printable 2027 tide calendar. It is listed on its tide page."
    assert one["towns"] == [("Alpha Bay", "stations/1/", "")]
    poster_only = kingprint.sentence(seasons, {}, post)
    assert poster_only is not None
    assert (
        kingprint.text_of(poster_only) == "Beta Point has a printable 2027 tide poster. It is listed on its tide page."
    )
    both = kingprint.sentence(seasons, cal, post)
    assert both is not None
    assert kingprint.text_of(both) == (
        "Alpha Bay and Beta Point each have a printable 2027 tide calendar or poster. "
        "It is listed on that place's tide page."
    )
    assert kingprint.sentence(seasons, {}, {}) is None
    # A place with a calendar that is not a king-tide place is not named.
    assert kingprint.sentence(seasons, {"99": cal["1"]}, {}) is None
    # Two years at once: no sentence, rather than a year that is wrong for one of them.
    mixed = {"1": cal["1"], "3": Calendar("1000000003", 2028, "2028 Tide Calendar: Gamma")}
    assert kingprint.sentence(seasons, mixed, {}) is None


def test_the_owners_order_names_only_king_tide_stations() -> None:
    order = json.loads(kingprint.COPY.read_text(encoding="utf-8"))["order"]
    assert len(order) == len(set(order)) == 8
    assert set(order) <= {sid for _, sid, _ in kingtides.STATIONS}


def test_check_site_catches_a_wrong_sentence(tmp_path: Path, published: Path, check_site: Any) -> None:
    """Negative control: the gate passes on the build and fails once the
    sentence names another place, links somewhere else, goes missing, or
    appears on the Spanish page or a state calendar."""
    cat = load()
    calendar_links, _ = check_site.calendar_pages(published, check_site.calendars.load(None))
    poster_links, _ = check_site.poster_pages(published, check_site.posters.load(None))

    def problems(change: str) -> list[str]:
        root = tmp_path / change
        for rel in (HUB, "es/king-tides/", *CALENDARS):
            (root / rel).mkdir(parents=True)
            shutil.copyfile(published / rel / "index.html", root / rel / "index.html")
        if change == "name":
            write(root, HUB, ">Garibaldi</a>", ">Astoria</a>")
        elif change == "link":
            write(root, HUB, 'href="/stations/9446807/">Olympia', 'href="/king-tides/">Olympia')
        elif change == "missing":
            write(root, HUB, "<p data-kt-printables>", "<p>")
        elif change == "spanish":
            write(root, "es/king-tides/", "</main>", "<p data-kt-printables>Olympia</p></main>")
        elif change == "calendar":
            write(root, "king-tides/oregon/", "</main>", "<p data-kt-printables>Garibaldi</p></main>")
        found: list[str] = check_site.check_king_printables(root, cat, calendar_links, poster_links)
        return found

    wrong = "the sentence naming places with a printable calendar or poster is not this build's"
    assert problems("none") == []
    for change in ("name", "link", "missing"):
        assert problems(change) == [f"king-tides/: {wrong}"], change
    due_none = "names places with a printable calendar or poster, and is due no such sentence"
    assert problems("spanish") == [f"es/king-tides/: {due_none}"]
    assert problems("calendar") == [f"king-tides/oregon/: {due_none}"]


# The tide gifts page's description (W4)


def test_gifts_description_names_four_kinds_and_counts_the_rest(published: Path) -> None:
    elements = page(published, "tide-gifts/")
    description = htmlq.meta(elements, "description")
    assert description == GIFTS_DESCRIPTION
    assert description is not None and len(description) == 146 <= site.DESCRIPTION_MAX
    # The count is the build's: the page's sections, less the four named.
    sections = [el for el in elements if el.tag == "section" and el.attrs.get("aria-labelledby", "").startswith("g-")]
    assert len(sections) == 4 + 19
    og = [el.attrs.get("content") for el in elements if el.attrs.get("property") == "og:description"]
    assert og == [GIFTS_DESCRIPTION]


def test_gifts_description_kinds() -> None:
    text = {
        "descriptionKinds": ["custom", "posters", "calendars", "rings"],
        "moreKinds": "{count} more kinds",
        "moreKind": "1 more kind",
    }
    short = {"custom": "custom prints", "moon": "moon calendars", "posters": "tide posters", "sky": "sky prints"}
    assert gifts._kinds(short, text) == "custom prints, tide posters and 2 more kinds"
    del short["sky"]
    assert gifts._kinds(short, text) == "custom prints, tide posters and 1 more kind"
    del short["moon"]
    assert gifts._kinds(short, text) == "custom prints and tide posters"
    # A page with none of the four names every kind it has.
    assert gifts._kinds({"moon": "moon calendars", "sky": "sky prints"}, text) == "moon calendars and sky prints"


# The home page (W5, W7)


def test_home_title_leads_with_the_name(published: Path) -> None:
    elements = page(published, "")
    assert [el.text for el in htmlq.tagged(elements, "title")] == [HOME_TITLE]
    assert len(HOME_TITLE) <= site.TITLE_MAX
    assert [el.attrs.get("content") for el in elements if el.attrs.get("property") == "og:title"] == [HOME_TITLE]


def test_home_lists_places_by_the_name_each_page_leads_with(published: Path) -> None:
    """In a West Coast build, the places of the list that the build has."""
    elements = page(published, "")
    found = htmlq.marked(elements, "data-home-places")
    assert len(found) == 1
    assert [el.text for el in elements if el.tag == "h2" and el.attrs.get("id") == "places"] == [
        "Places people look up"
    ]
    west = [(href, name) for href, name in HOME_PLACES if name.endswith((", CA", ", OR", ", WA"))]
    assert found[0].links == west and len(west) == 6
    for href, name in west:
        h1 = htmlq.tagged(page(published, href.strip("/")), "h1")
        assert [el.text for el in h1] == [f"{name} tides today"], href
    # Under the states and above the king tides.
    order = [el.attrs.get("aria-labelledby") for el in elements if el.tag == "section"]
    assert order.index("places") == order.index("states") + 1 == order.index("kt") - 1


def test_home_places_in_the_full_site() -> None:
    cat = load()
    by_id = {s.id: s for s in cat.stations}
    listed = site.home_places(by_id, site.place_names())
    assert listed is not None and listed["heading"] == "Places people look up"
    assert [("/" + path, name) for name, path in listed["places"]] == HOME_PLACES
    # Every station of the list is in the catalog and open to search engines.
    ids = json.loads(site.HOME_PLACES_FILE.read_text(encoding="utf-8"))["stations"]
    assert len(ids) == len(set(ids)) == 20
    assert all(sid in by_id and site.indexable(by_id[sid]) for sid in ids)
    # The eight the owner added on 2026-11-17 are the last eight, in her order.
    assert ids[12:] == ["9414131", "9410230", "8410140", "8418150", "9437540", "9435380", "8418911", "9455558"]
    # A build with none of them shows no heading over nothing.
    assert site.home_places({}, site.place_names()) is None
    one = site.home_places({"8410140": by_id["8410140"]}, site.place_names())
    assert one is not None and one["places"] == [("Eastport, ME", "stations/8410140/")]


def test_check_site_catches_a_wrong_home_list(tmp_path: Path, published: Path, check_site: Any) -> None:
    """Negative control: the gate passes on the build and fails once the
    list names a place wrongly, drops one, or loses its heading."""
    cat = load()

    def problems(change: str) -> list[str]:
        root = tmp_path / change
        shutil.copytree(published, root)
        if change == "name":
            write(root, "", ">Garibaldi, OR</a>", ">Garibaldi</a>")
        elif change == "dropped":
            write(root, "", '<li><a href="/stations/9437540/">Garibaldi, OR</a></li>', "")
        elif change == "heading":
            write(root, "", ">Places people look up</h2>", ">Popular places</h2>")
        found: list[str] = check_site.check_home_places(root, cat)
        return found

    assert problems("none") == []
    for change in ("name", "dropped", "heading"):
        assert problems(change) == ["home page: the list of places is not this build's"], change
