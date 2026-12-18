"""The tide clock's build check (docs/DECISIONS.md 0082,
src/tidehours/tideclockcheck.py) on small hand-built sites: a site that
keeps every rule passes, with the switch on and off, and each rule fails
when the site is sabotaged. Every sabotage asserts that the text it
replaces was there, so one that no longer applies fails here and cannot
read as a pass.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tidehours import site, tideclock, tideclockcheck
from tidehours.catalog import Catalog, Station

HARBOR, COVE, BAYOU, UNMEASURED, UNBUILT = "9000001", "9000002", "9000003", "9000004", "9000005"
# Clock highs, within 30 minutes, within 60: 95% close, 30% no, 72% rough.
COUNTS = {HARBOR: (200, 121, 190), BAYOU: (200, 10, 60), UNBUILT: (200, 100, 144)}
LINK = '<a href="/tide-clock/">Do tide clocks work here?</a>'
FOOT = f'<footer><p><a href="/about/">About</a> · {LINK}</p></footer>'
STATION_SCRIPT = "<script>var tidehoursClock = 1;</script>"


def station(station_id: str, state: str, reference_id: str | None = None) -> Station:
    return Station(station_id, f"Place {station_id}", state, 37.0, -122.0, "America/Los_Angeles", reference_id, None)


STATIONS = [
    station(HARBOR, "CA"),
    station(COVE, "CA", HARBOR),
    station(BAYOU, "TX"),
    station(UNMEASURED, "OR"),
    station(UNBUILT, "WA"),
]
BUILT = STATIONS[:4]


def catalog() -> Catalog:
    return Catalog(STATIONS, "2026-12-01", "NOAA CO-OPS", [], {s.id: s for s in STATIONS}, {}, {}, {})


def english(body: str, foot: str = FOOT) -> str:
    return f'<!doctype html>\n<html lang="en">\n<body>\n<main>\n{body}\n</main>\n{foot}\n</body>\n</html>\n'


def section(key: str, within: str, short: str, sixty: int, thirty: int, at_reference: bool = False) -> str:
    return (
        f'<section class="tide-clock" aria-labelledby="clock" data-tide-clock="{key}" data-within="{within}"'
        f"{' data-at-reference' if at_reference else ''}>\n"
        f'  <h2 id="clock">Does a tide clock work here?</h2>\n'
        f"  <p><strong>{short}</strong> It points to high tide within an hour of a predicted high "
        f"{sixty}% of the time, and within half an hour {thirty}% of the time.</p>\n"
        f'  <p><a href="/tide-clock/">Tide clocks by state</a>.</p>\n'
        f'  <figure class="clock-face" id="tide-clock" hidden data-high="{{until}} until the next high tide.">\n'
        f'    <figcaption><span id="tide-clock-text"></span></figcaption>\n'
        f"  </figure>\n"
        f"</section>"
    )


def row(code: str, clock: str, verdict: str) -> str:
    return f'<tr data-state="{code}" data-clock="{clock}" data-verdict="{verdict}"><th scope="row">{code}</th></tr>'


CA_ROW = row("CA", "95 95 95 1", "close")
TX_ROW = row("TX", "30 30 30 1", "no")
WA_ROW = row("WA", "72 72 72 1", "rough")
HUB = (
    "<h1>Do tide clocks work where I live?</h1>\n"
    '<table class="events clock-states">\n<thead><tr><th scope="col">State</th></tr></thead>\n<tbody>\n'
    f"{CA_ROW}\n{TX_ROW}\n</tbody>\n</table>"
)
SITEMAP = (
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset>\n<url><loc>https://tidehours.com/</loc></url>\n'
    "<url><loc>https://tidehours.com/tide-clock/</loc></url>\n</urlset>\n"
)


def put(root: Path, rel: str, text: str) -> None:
    f = root / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")


def table_file(root: Path) -> Path:
    f = root.parent / f"{root.name}-tideclock.json"
    raw = {
        "schema": 1,
        "year": 2027,
        "cycleSeconds": tideclock.CYCLE,
        "computed": "2026-12-17",
        "stationsSha256": "0" * 64,
        "stations": {sid: list(row) for sid, row in COUNTS.items()},
    }
    f.write_text(json.dumps(raw), encoding="utf-8")
    return f


def build(root: Path, on: bool = True) -> Path:
    """A site that keeps every rule; returns its tide clock file."""
    foot = FOOT if on else '<footer><p><a href="/about/">About</a></p></footer>'
    close = section("close", "95 60", tideclock.CLOSE.short, 95, 60)
    close_at = section("close", "95 60", tideclock.CLOSE.short, 95, 60, at_reference=True)
    no = section("no", "30 5", tideclock.NO.short, 30, 5)
    pages = {HARBOR: close, COVE: close_at, BAYOU: no, UNMEASURED: ""}
    for sid, part in pages.items():
        clock = part + STATION_SCRIPT if on and part else ""
        put(root, f"stations/{sid}/index.html", english(f"<h1>Tides at {sid}</h1>\n{clock}", foot))
    put(root, "index.html", english("<h1>Tide Hours</h1>", foot))
    put(root, "404.html", english("<h1>Not found</h1>", foot))
    put(root, "es/index.html", '<!doctype html>\n<html lang="es">\n<body><h1>Mareas</h1></body>\n</html>\n')
    sitemap = SITEMAP
    if on:
        put(root, "tide-clock/index.html", english(HUB, foot))
    else:
        sitemap = sitemap.replace("<url><loc>https://tidehours.com/tide-clock/</loc></url>\n", "")
    put(root, "sitemap.xml", sitemap)
    return table_file(root)


def problems(root: Path, table: Path, on: bool = True, states: list[site.State] | None = None) -> list[str]:
    return tideclockcheck.check(root, catalog(), on, table, states)


def sabotage(root: Path, rel: str, old: str, new: str) -> None:
    f = root / rel
    text = f.read_text(encoding="utf-8")
    assert old in text, f"the sabotage of {rel} no longer applies: {old!r} is not there"
    changed = text.replace(old, new)
    assert changed != text
    f.write_text(changed, encoding="utf-8")


def test_the_fixture_is_what_tideclock_gives() -> None:
    """The hand-built pages carry the numbers tideclock.py computes, so a
    pass below is a pass against the real functions."""
    table = tideclock.Table(2027, "", "", {sid: tideclock.Measured(*row) for sid, row in COUNTS.items()})
    harbor = tideclock.shown(table, HARBOR, None)
    assert harbor is not None
    assert (harbor.measured.percent_60, harbor.measured.percent_30, harbor.measured.verdict) == (
        95,
        60,
        tideclock.CLOSE,
    )
    bayou = tideclock.shown(table, BAYOU, None)
    assert bayou is not None
    assert (bayou.measured.percent_60, bayou.measured.percent_30, bayou.measured.verdict) == (30, 5, tideclock.NO)
    rows = site.tide_clock_rows(table, site.group(STATIONS))
    assert [(r.code, r.typical, r.verdict.key) for r in rows] == [
        ("CA", 95, "close"),
        ("TX", 30, "no"),
        ("WA", 72, "rough"),
    ]


def test_a_site_that_keeps_every_rule_passes(tmp_path: Path) -> None:
    table = build(tmp_path / "site")
    assert problems(tmp_path / "site", table) == []


def test_with_the_switch_off_a_site_with_no_trace_passes(tmp_path: Path) -> None:
    table = build(tmp_path / "site", on=False)
    assert problems(tmp_path / "site", table, on=False) == []
    # Off, the tide clock file is not read at all.
    assert tideclockcheck.check(tmp_path / "site", catalog(), False, tmp_path / "missing.json") == []


def test_only_stations_with_a_page_are_expected(tmp_path: Path) -> None:
    """A partial build: the station without a page is not asked for, and
    its state has no row on the hub page."""
    root = tmp_path / "site"
    build(root)
    assert tideclockcheck.built_stations(root, catalog()) == BUILT


def test_given_states_are_the_ones_the_hub_page_must_list(tmp_path: Path) -> None:
    root = tmp_path / "site"
    table = build(root)
    found = problems(root, table, states=site.group(STATIONS))
    assert len(found) == 1 and "2 state rows, 3 expected" in found[0] and "'WA'" in found[0]
    sabotage(root, "tide-clock/index.html", TX_ROW, f"{TX_ROW}\n{WA_ROW}")
    assert problems(root, table, states=site.group(STATIONS)) == []


ON_SABOTAGES = [
    pytest.param(
        f"stations/{HARBOR}/index.html",
        'data-tide-clock="close"',
        'data-tide-clock="rough"',
        "the tide clock section opens",
        id="wrong verdict key",
    ),
    pytest.param(
        f"stations/{HARBOR}/index.html",
        'data-within="95 60"',
        'data-within="94 60"',
        "the tide clock section opens",
        id="wrong percents in the stamp",
    ),
    pytest.param(
        f"stations/{HARBOR}/index.html",
        'data-within="95 60"',
        'data-within="95 600"',
        "the tide clock section opens",
        id="a longer stamp that starts the same",
    ),
    pytest.param(
        f"stations/{HARBOR}/index.html",
        "predicted high 95% of the time",
        "predicted high 195% of the time",
        "does not say 95%",
        id="wrong percent within an hour in the words",
    ),
    pytest.param(
        f"stations/{BAYOU}/index.html",
        "half an hour 5% of the time",
        "half an hour 15% of the time",
        "does not say 5%",
        id="wrong percent within half an hour in the words",
    ),
    pytest.param(
        f"stations/{BAYOU}/index.html",
        tideclock.NO.short,
        tideclock.POOR.short,
        "does not say 'A tide clock does not follow the tide here.'",
        id="another verdict's sentence",
    ),
    pytest.param(
        f"stations/{HARBOR}/index.html",
        'id="tide-clock" hidden',
        'id="tide-clock"',
        "the clock face is not hidden",
        id="missing hidden",
    ),
    pytest.param(
        f"stations/{HARBOR}/index.html",
        'id="tide-clock" hidden',
        'id="tide-clock" data-hidden',
        "the clock face is not hidden",
        id="hidden only in another attribute's name",
    ),
    pytest.param(
        f"stations/{HARBOR}/index.html",
        '<figure class="clock-face" id="tide-clock" hidden',
        '<figure class="clock-face" hidden',
        "0 clock faces",
        id="no clock face",
    ),
    pytest.param(
        f"stations/{HARBOR}/index.html",
        "<h1>",
        '<p id="tide-clock"></p><h1>',
        '2 elements with id="tide-clock"',
        id="the clock face's id twice",
    ),
    pytest.param(
        f"stations/{COVE}/index.html",
        " data-at-reference>",
        ">",
        "data-at-reference is wrong for a subordinate station",
        id="a subordinate station not marked",
    ),
    pytest.param(
        f"stations/{HARBOR}/index.html",
        'data-within="95 60">',
        'data-within="95 60" data-at-reference>',
        "data-at-reference is wrong for a harmonic station",
        id="a harmonic station marked as its reference's",
    ),
    pytest.param(
        f"stations/{HARBOR}/index.html",
        '<section class="tide-clock" aria-labelledby="clock" data-tide-clock="close" data-within="95 60">',
        '<section class="tide-clock">',
        "0 tide clock sections",
        id="section missing its stamp",
    ),
    pytest.param(
        f"stations/{UNMEASURED}/index.html",
        "<h1>",
        '<section data-tide-clock="no"></section><h1>',
        "'data-tide-clock' on a page that is due no tide clock",
        id="section on a station that was not measured",
    ),
    pytest.param(
        f"stations/{UNMEASURED}/index.html",
        "</main>",
        f"</main>{STATION_SCRIPT}",
        "'tidehoursClock' on a page that is due no tide clock",
        id="script on a station that was not measured",
    ),
    pytest.param(
        "index.html",
        "<h1>",
        '<figure id="tide-clock" hidden></figure><h1>',
        "'id=\"tide-clock\"' on a page that is not a station's",
        id="clock face on the home page",
    ),
    pytest.param(
        "index.html",
        "<h1>",
        f'<table class="events clock-states"><tbody>{CA_ROW}</tbody></table><h1>',
        "the tide clock page's table on another page",
        id="the table of states on the home page",
    ),
    pytest.param("tide-clock/index.html", f"{TX_ROW}\n", "", "1 state rows, 2 expected", id="missing hub row"),
    pytest.param(
        "tide-clock/index.html",
        TX_ROW,
        f"{TX_ROW}\n{WA_ROW}",
        "3 state rows, 2 expected",
        id="extra hub row",
    ),
    pytest.param(
        "tide-clock/index.html",
        f"{CA_ROW}\n{TX_ROW}",
        f"{TX_ROW}\n{CA_ROW}",
        "out of order",
        id="hub rows out of order",
    ),
    pytest.param(
        "tide-clock/index.html",
        'data-clock="95 95 95 1"',
        'data-clock="95 95 95 2"',
        "missing or wrong [('CA', '95 95 95 1', 'close')]",
        id="wrong numbers on a hub row",
    ),
    pytest.param(
        "tide-clock/index.html",
        'data-clock="30 30 30 1" data-verdict="no"',
        'data-clock="30 30 30 1" data-verdict="poor"',
        "missing or wrong [('TX', '30 30 30 1', 'no')]",
        id="wrong verdict on a hub row",
    ),
    pytest.param(
        "tide-clock/index.html",
        "<h1>",
        '<p data-state="CA" data-clock="95 95 95 1" data-verdict="close"></p><h1>',
        "outside the rows of the table of states",
        id="data-state outside the table",
    ),
    pytest.param(
        "tide-clock/index.html",
        '<table class="events clock-states">',
        '<table class="events">',
        "0 tables of states",
        id="no table of states",
    ),
    pytest.param("index.html", f" · {LINK}", "", "index.html: 0 footer links", id="footer link missing"),
    pytest.param(
        f"stations/{HARBOR}/index.html",
        f" · {LINK}",
        "",
        f"stations/{HARBOR}/index.html: 0 footer links",
        id="footer link missing on a station page",
    ),
    pytest.param(
        "index.html",
        LINK,
        '<a href="/tide-clock/">Tide clocks</a>',
        "index.html: 0 footer links",
        id="footer link with other words",
    ),
    pytest.param("index.html", LINK, f"{LINK} · {LINK}", "index.html: 2 footer links", id="footer link twice"),
    pytest.param("404.html", LINK, f"{LINK} · {LINK}", "404.html: 2 footer links", id="footer link twice on 404"),
    pytest.param(
        "es/index.html",
        "<h1>",
        f"{LINK}<h1>",
        "es/index.html: 1 footer links to tide-clock/, exactly 0 expected",
        id="footer link on a Spanish page",
    ),
    pytest.param(
        "sitemap.xml",
        "<url><loc>https://tidehours.com/tide-clock/</loc></url>\n",
        "",
        "sitemap.xml: does not list tide-clock/",
        id="not in the sitemap",
    ),
]


@pytest.mark.parametrize(("rel", "old", "new", "expect"), ON_SABOTAGES)
def test_each_rule_fails_when_sabotaged(tmp_path: Path, rel: str, old: str, new: str, expect: str) -> None:
    root = tmp_path / "site"
    table = build(root)
    assert problems(root, table) == []
    sabotage(root, rel, old, new)
    found = problems(root, table)
    assert any(expect in p for p in found), found


def test_404_may_go_without_the_footer_link(tmp_path: Path) -> None:
    root = tmp_path / "site"
    table = build(root)
    sabotage(root, "404.html", f" · {LINK}", "")
    assert problems(root, table) == []


def test_a_missing_hub_page_or_sitemap_fails(tmp_path: Path) -> None:
    root = tmp_path / "site"
    table = build(root)
    assert (root / "tide-clock/index.html").is_file() and (root / "sitemap.xml").is_file()
    (root / "tide-clock/index.html").unlink()
    (root / "sitemap.xml").unlink()
    assert problems(root, table) == [
        "tide-clock/index.html: no tide clock page",
        "sitemap.xml: does not list tide-clock/",
    ]


def test_a_table_measured_differently_fails_the_same_pages(tmp_path: Path) -> None:
    """The expectation comes from the tide clock file, not from the page."""
    root = tmp_path / "site"
    table = build(root)
    sabotage(table.parent, table.name, "[200, 121, 190]", "[200, 121, 150]")
    found = problems(root, table)
    assert any(f"stations/{HARBOR}: the tide clock section opens" in p for p in found), found
    assert any(f"stations/{COVE}: the tide clock section opens" in p for p in found), found
    assert any("tide-clock/index.html: 2 state rows, 2 expected" in p for p in found), found


OFF_SABOTAGES = [
    pytest.param(
        f"stations/{HARBOR}/index.html",
        "<h1>",
        section("close", "95 60", tideclock.CLOSE.short, 95, 60) + "<h1>",
        f"stations/{HARBOR}/index.html: 'tide-clock' with the tide clock off",
        id="section on a page when off",
    ),
    pytest.param(
        f"stations/{HARBOR}/index.html",
        "</main>",
        f"</main>{STATION_SCRIPT}",
        "'tidehoursClock' with the tide clock off",
        id="script on a page when off",
    ),
    pytest.param(
        "index.html",
        '<a href="/about/">About</a>',
        f'<a href="/about/">About</a> · {LINK}',
        "index.html: 'tide-clock' with the tide clock off",
        id="footer link when off",
    ),
    pytest.param(
        "index.html",
        "<h1>",
        '<table class="events clock-states"></table><h1>',
        "'clock-states' with the tide clock off",
        id="table of states when off",
    ),
    pytest.param(
        "index.html",
        "<h1>",
        '<figure class="clock-face"></figure><h1>',
        "'clock-face' with the tide clock off",
        id="clock face when off",
    ),
    pytest.param(
        "sitemap.xml",
        "</urlset>",
        "<url><loc>https://tidehours.com/tide-clock/</loc></url>\n</urlset>",
        "sitemap.xml: lists a tide clock page with the tide clock off",
        id="in the sitemap when off",
    ),
]


@pytest.mark.parametrize(("rel", "old", "new", "expect"), OFF_SABOTAGES)
def test_each_trace_fails_with_the_switch_off(tmp_path: Path, rel: str, old: str, new: str, expect: str) -> None:
    root = tmp_path / "site"
    table = build(root, on=False)
    assert problems(root, table, on=False) == []
    sabotage(root, rel, old, new)
    found = problems(root, table, on=False)
    assert any(expect in p for p in found), found


def test_a_hub_page_fails_with_the_switch_off(tmp_path: Path) -> None:
    root = tmp_path / "site"
    table = build(root, on=False)
    assert not (root / "tide-clock").exists()
    put(root, "tide-clock/index.html", "<h1>Clocks</h1>")
    put(root, "tide-clock/data.json", "{}")
    assert problems(root, table, on=False) == [
        "tide-clock/data.json: there with the tide clock off",
        "tide-clock/index.html: there with the tide clock off",
    ]


def test_a_site_built_with_the_switch_on_fails_checked_with_it_off(tmp_path: Path) -> None:
    root = tmp_path / "site"
    table = build(root)
    found = problems(root, table, on=False)
    assert "tide-clock/index.html: there with the tide clock off" in found
    assert "sitemap.xml: lists a tide clock page with the tide clock off" in found
    assert f"stations/{UNMEASURED}/index.html: 'tide-clock' with the tide clock off" in found


def test_off_without_a_sitemap_checks_the_pages_only(tmp_path: Path) -> None:
    root = tmp_path / "site"
    table = build(root, on=False)
    (root / "sitemap.xml").unlink()
    assert problems(root, table, on=False) == []


@pytest.mark.parametrize(
    ("words", "percent", "said"),
    [("95% of the time", 95, True), ("95% of the time", 5, False), ("5% of", 5, True), ("about 50 percent", 50, False)],
)
def test_a_percent_is_not_found_inside_a_longer_one(words: str, percent: int, said: bool) -> None:
    assert tideclockcheck.says_percent(words, percent) is said


def test_plain_reads_text_as_a_reader_sees_it() -> None:
    assert tideclockcheck.plain("<p>High  &amp;\n <strong>low</strong></p>") == "High & low"
