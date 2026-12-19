"""The tide clock page and each station's tide clock section
(docs/DECISIONS.md 0082).

The measurement: a clock on a fixed 12 h 25 min 14 s cycle against a
station's own predicted highs. The committed counts are recomputed here from
the raw constants at a sample of stations, and a station's counts must not
be another's (the negative control). The tide clock page's opening
sentences are held to the table. The clock face is the page's real script,
run under Node with a pinned clock and a stand-in for the page's rows.
What check_site enforces on a built site is in tests/test_tide_clock_check.py.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from tidehours import catalog, cli, site, tideclock
from tidehours.tideclock import CYCLE, Measured

NOW = "2026-12-17T11:20:00Z"
SF, ANO_NUEVO, GALVESTON, BOSTON = "9414290", "9413878", "8771450", "8443970"


def _year_start() -> float:
    return dt.datetime(tideclock.YEAR, 1, 1, tzinfo=dt.UTC).timestamp()


def _every(step: float) -> list[float]:
    start = _year_start() - 86_400.0
    return [start + i * step for i in range(int(368 * 86_400.0 / step) + 1)]


def test_verdict_thresholds() -> None:
    assert tideclock.classify(100) is tideclock.CLOSE
    assert tideclock.classify(90) is tideclock.CLOSE
    assert tideclock.classify(89) is tideclock.ROUGH
    assert tideclock.classify(70) is tideclock.ROUGH
    assert tideclock.classify(69) is tideclock.POOR
    assert tideclock.classify(50) is tideclock.POOR
    assert tideclock.classify(49) is tideclock.NO
    assert tideclock.classify(0) is tideclock.NO
    with pytest.raises(ValueError, match="not a percent"):
        tideclock.classify(-1)
    assert len({v.key for v in tideclock.VERDICTS}) == 4
    # The label is from the percent as shown, so they cannot disagree.
    assert Measured(1000, 0, 895).percent_60 == 90 and Measured(1000, 0, 895).verdict is tideclock.CLOSE
    assert Measured(1000, 0, 894).percent_60 == 89 and Measured(1000, 0, 894).verdict is tideclock.ROUGH


def test_a_tide_on_the_clocks_own_cycle_is_always_close() -> None:
    m = tideclock.count(_every(CYCLE))
    assert m is not None and 700 <= m.clock_highs <= 710
    assert m.within_30 == m.within_60 == m.clock_highs and m.verdict is tideclock.CLOSE


def test_one_high_a_day_is_half_missed() -> None:
    # Highs two cycles apart: every other clock high is a whole cycle from
    # the nearest real one.
    m = tideclock.count(_every(2 * CYCLE))
    assert m is not None
    assert abs(m.within_60 - m.clock_highs / 2) <= 6 and m.within_30 == m.within_60
    assert m.verdict in (tideclock.POOR, tideclock.NO)


def test_a_steady_tide_on_another_cycle_drifts() -> None:
    # Highs 12 hours apart drift 25 minutes a turn against the clock.
    m = tideclock.count(_every(12 * 3_600.0))
    assert m is not None and m.percent_60 < 50


def test_a_month_with_no_high_is_not_measured() -> None:
    # No high in February.
    highs = [t for t in _every(CYCLE) if not (_year_start() + 30 * 86_400.0 < t < _year_start() + 60 * 86_400.0)]
    assert tideclock.count(highs) is None


def test_best_setting_is_the_highs_own_phase() -> None:
    highs = [1_000.0 + i * CYCLE for i in range(20)]
    assert tideclock.best_setting(highs) == pytest.approx(1_000.0, abs=1e-3)


def test_the_committed_file_is_this_catalogs() -> None:
    table = tideclock.load()
    cat = catalog.load()
    assert table.year == tideclock.YEAR
    assert table.source_sha256 == tideclock.stations_sha256(), "run scripts/refresh_tide_clock.py"
    harmonic = {s.id for s in cat.stations if not s.is_subordinate}
    assert set(table.by_id) == harmonic and len(harmonic) == 1232
    assert all(700 <= m.clock_highs <= 710 for m in table.by_id.values())


def test_the_committed_counts_are_recomputed_from_the_constants() -> None:
    table = tideclock.load()
    cat = catalog.load()
    # The named stations of DECISIONS 0082, and the 6 with the smallest
    # SHA-256 of their id.
    by_hash = sorted(table.by_id, key=lambda i: hashlib.sha256(i.encode()).hexdigest())[:6]
    for sid in [SF, GALVESTON, BOSTON, *by_hash]:
        assert tideclock.measure(cat.harmonic(sid)) == table.by_id[sid], sid
    # Negative control: one station's constants do not give another's counts.
    assert tideclock.measure(cat.harmonic(GALVESTON)) != table.by_id[BOSTON]
    assert table.by_id[BOSTON].verdict is tideclock.CLOSE
    assert table.by_id[SF].verdict is tideclock.POOR
    assert table.by_id[GALVESTON].verdict is tideclock.NO


def _file(tmp_path: Path, **change: Any) -> Path:
    raw = json.loads(tideclock.FILE.read_text(encoding="utf-8"))
    raw["stations"] = {BOSTON: raw["stations"][BOSTON]}
    raw.update(change)
    f = tmp_path / "tideclock.json"
    f.write_text(json.dumps(raw), encoding="utf-8")
    return f


def test_load_refuses_a_file_it_cannot_stand_behind(tmp_path: Path) -> None:
    assert list(tideclock.load(_file(tmp_path)).by_id) == [BOSTON]
    with pytest.raises(ValueError, match="schema"):
        tideclock.load(_file(tmp_path, schema=2))
    with pytest.raises(ValueError, match="another clock"):
        tideclock.load(_file(tmp_path, cycleSeconds=43_200.0))
    with pytest.raises(ValueError, match="impossible counts"):
        tideclock.load(_file(tmp_path, stations={BOSTON: [705, 700, 600]}))
    with pytest.raises(ValueError, match="impossible counts"):
        tideclock.load(_file(tmp_path, stations={BOSTON: [0, 0, 0]}))


def test_a_subordinate_station_shows_its_reference_stations() -> None:
    table = tideclock.load()
    own = tideclock.shown(table, SF, None)
    assert own is not None and not own.at_reference and own.measured == table.by_id[SF]
    sub = tideclock.shown(table, ANO_NUEVO, SF)
    assert sub is not None and sub.at_reference and sub.measured == table.by_id[SF]
    assert tideclock.shown(table, "0000000", None) is None
    assert tideclock.shown(table, ANO_NUEVO, "0000000") is None


def test_state_rows() -> None:
    table = tideclock.Table(2027, "2026-12-17", "", {"a": Measured(100, 0, 40), "b": Measured(100, 0, 95)})
    row = tideclock.state_row(table, "XX", "Xx", "states/xx/", ["a", "b", "not-measured"])
    assert row is not None and (row.stations, row.low, row.typical, row.high) == (2, 40, 40, 95)
    assert row.verdict is tideclock.NO
    assert tideclock.state_row(table, "XX", "Xx", "states/xx/", ["not-measured"]) is None


def test_the_pages_opening_sentences_are_the_tables() -> None:
    """templates/tide_clock.html.jinja says: close from Maine to Georgia; a
    rough guide in Oregon, often more than an hour off in Washington and
    California; no station from Alabama to Texas; Florida from the best to
    the worst."""
    cat = catalog.load()
    rows = {r.code: r for r in site.tide_clock_rows(tideclock.load(), site.group(cat.stations))}
    for code in ("ME", "NH", "MA", "RI", "CT", "NY", "NJ", "PA", "DE", "MD", "DC", "VA", "NC", "SC", "GA"):
        assert rows[code].verdict is tideclock.CLOSE, code
    assert rows["OR"].verdict is tideclock.ROUGH
    assert rows["WA"].verdict is tideclock.POOR and rows["CA"].verdict is tideclock.POOR
    for code in ("AL", "MS", "LA", "TX"):
        assert rows[code].high < tideclock.POOR.floor, code
    assert rows["FL"].high == 100 and rows["FL"].low == min(r.low for r in rows.values())
    lead = (Path(site.__file__).parent / "templates" / "tide_clock.html.jinja").read_text(encoding="utf-8")
    for said in (
        "from Maine to Georgia, yes",
        "a rough guide in Oregon and often more than an hour off in Washington and California",
        "from Alabama to Texas it does not follow the tide at any station",
        "its stations run from the best to the worst",
    ):
        assert said in lead
    assert [r.code for r in site.tide_clock_rows(tideclock.load(), site.group(cat.stations))][-1] == site.OTHER


def test_the_tide_before_the_first_day() -> None:
    cat = catalog.load()
    zone = dt.timezone(dt.timedelta(hours=-8))
    midnight = dt.datetime(2026, 12, 17, tzinfo=zone).timestamp()
    said = tideclock.before(cat.predictor(SF), midnight, zone)
    assert said is not None
    m = re.fullmatch(r"(2026-12-16T\d\d:\d\d-08:00) (high|low)", said)
    assert m is not None
    # It is the last of that station's tides before midnight, and the
    # first of the day is the other kind.
    after = cat.predictor(SF).events(midnight, midnight + 86_400.0)[0]
    assert (after.kind == "H") == (m[2] == "low")

    class Still:
        def events(self, start: float, end: float) -> list[object]:
            return []

    assert tideclock.before(Still(), midnight, zone) is None


@pytest.fixture(scope="module")
def on(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("clock-on")
    assert cli.main(["--out", str(out), "--now", NOW, "--states", "CA,TX", "--tide-clock"]) == 0
    return out


@pytest.fixture(scope="module")
def off(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("clock-off")
    assert cli.main(["--out", str(out), "--now", NOW, "--states", "CA,TX"]) == 0
    return out


def _page(root: Path, rel: str) -> str:
    return (root / rel / "index.html").read_text(encoding="utf-8")


def test_station_pages_say_their_own_answer(on: Path) -> None:
    sf = _page(on, f"stations/{SF}")
    assert sf.count('data-tide-clock="poor" data-within="63 34">') == 1
    assert "<strong>A tide clock is often more than an hour off here.</strong>" in sf
    assert "this station's predicted high tides for 2027" in sf
    assert "within an hour of a predicted high 63% of the time, and within half an hour 34% of the time." in sf
    # After the type of tide, and the dial is hidden as built.
    assert sf.index('class="tide-type"') < sf.index('class="tide-clock"')
    assert sf.count('<figure class="clock-face" id="tide-clock" hidden data-before="2026-12-16T') == 1
    assert sf.count("var tidehoursClock") == 1 and sf.index("var tidehoursNext") < sf.index("var tidehoursClock")
    sub = _page(on, f"stations/{ANO_NUEVO}")
    assert 'data-tide-clock="poor" data-within="63 34" data-at-reference>' in sub
    assert "at San Francisco (Golden Gate), CA, the station NOAA predicts this one from" in sub
    assert "so the answer is the same here." in sub
    tx = _page(on, f"stations/{GALVESTON}")
    assert 'data-tide-clock="no"' in tx and "<strong>A tide clock does not follow the tide here.</strong>" in tx


def test_the_tide_clock_page(on: Path) -> None:
    hub = _page(on, "tide-clock")
    assert "<title>Tide clock: do tide clocks work where I live? | Tide Hours</title>" in hub
    assert hub.count("<h1>") == 1 and "<h1>Tide clock: do tide clocks work where I live?</h1>" in hub
    # The next step and the station page links (0085): the find box, and
    # the tide calendars page right after the opening.
    assert hub.count('<a href="/#find-anchor">station page</a>') == 2 and 'href="/"' not in hub.split("<main", 1)[1]
    nxt = (
        '<p data-tc-next>To have the predicted times on paper, see the <a href="/tide-calendars/">'
        "tide calendars and printed tide tables</a>.</p>"
    )
    assert hub.count(nxt) == 1 and hub.index("</p>", hub.index('class="lead"')) < hub.index(nxt)
    assert hub.index(nxt) < hub.index('id="tc-states"')
    rows = re.findall(r'<tr data-state="(\w+)" data-clock="([\d ]+)" data-verdict="(\w+)">', hub)
    assert rows == [("CA", "64 55 96 65", "poor"), ("TX", "24 16 40 69", "no")]
    assert "Not for navigation" in hub and "not for navigation" in hub
    assert "amazon" not in hub.lower() and "amzn" not in hub.lower()
    assert "<loc>https://tidehours.com/tide-clock/</loc>" in (on / "sitemap.xml").read_text(encoding="utf-8")
    link = '<a href="/tide-clock/">Do tide clocks work here?</a>'
    assert link in _page(on, "") and link in _page(on, f"stations/{SF}") and link in _page(on, "king-tides")
    assert link not in _page(on, "es/king-tides")


def test_no_next_step_without_a_tide_calendars_page(tmp_path: Path) -> None:
    empty = tmp_path / "empty.json"
    empty.write_text('{"calendars": {}}', encoding="utf-8")
    no_posters = tmp_path / "posters.json"
    no_posters.write_text('{"posters": {}}', encoding="utf-8")
    out = tmp_path / "site"
    args = ["--out", str(out), "--now", NOW, "--states", "CA,TX", "--tide-clock"]
    assert cli.main([*args, "--calendars", str(empty), "--posters", str(no_posters)]) == 0
    assert not (out / "tide-calendars").exists()
    hub = _page(out, "tide-clock")
    assert "data-tc-next" not in hub and "tide-calendars" not in hub


def test_off_by_default_there_is_none_of_it(off: Path) -> None:
    assert not (off / "tide-clock").exists()
    for f in off.rglob("*.html"):
        text = f.read_text(encoding="utf-8")
        assert "tide-clock" not in text and "tidehoursClock" not in text and "tide clock" not in text.lower(), f
    assert "tide-clock" not in (off / "sitemap.xml").read_text(encoding="utf-8")


# Runs the page's own tidehoursNext and tidehoursClock against stand-in rows.
# Reads {"scripts", "rows", "before", "times"} on stdin and prints, for each
# time, what show() returned and what it left on the dial.
HARNESS = r"""
const vm = require("node:vm");
const input = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
const rows = input.rows.map((r) => ({
  className: r.cls,
  querySelector: () => ({ getAttribute: () => r.iso, textContent: r.time }),
  cells: [null, null, { firstChild: { textContent: "1.0 ft" } }],
}));
const fig = {
  hidden: true,
  getAttribute: (n) => ({
    "data-before": input.before,
    "data-high": "{until} until the next predicted high tide.",
    "data-low": "{until} until the next predicted low tide.",
  }[n] ?? null),
};
const hand = { transform: null, setAttribute(n, v) { this[n] = v; } };
const text = { textContent: "" };
const doc = {
  getElementById: (id) => ({ "tide-clock": input.noFigure ? null : fig, "tide-clock-hand": hand, "tide-clock-text": text }[id] ?? null),
  querySelectorAll: () => rows,
};
const ctx = vm.createContext({ Date, Math, isFinite, Array });
vm.runInContext(input.scripts + "; this.clock = tidehoursClock;", ctx);
console.log(JSON.stringify(input.times.map((t) => {
  const p = ctx.clock.show(doc, Date.parse(t));
  return { p, hidden: fig.hidden, hand: hand.transform, text: text.textContent };
})));
"""
OBJECT = r"var {name} = \(function \(\) \{{.*?\n\}}\)\(\);"


def _scripts(page: str) -> str:
    found = [re.search(OBJECT.format(name=n), page, re.S) for n in ("tidehoursNext", "tidehoursClock")]
    assert all(found)
    return "\n".join(m[0] for m in found if m)


def _run(page: str, times: list[str], before: str | None, rows: list[dict[str, str]], **more: Any) -> list[Any]:
    node = shutil.which("node")
    assert node, "Node is needed to run the page's script (Makefile)"
    payload = {"scripts": _scripts(page), "rows": rows, "before": before, "times": times, **more}
    done = subprocess.run(  # noqa: S603
        [node, "-e", HARNESS], input=json.dumps(payload), capture_output=True, text=True, check=True, timeout=60
    )
    out: list[Any] = json.loads(done.stdout)
    return out


ROWS = [
    {"cls": "ev-high", "iso": "2026-12-17T06:00-08:00", "time": "6:00 AM"},
    {"cls": "ev-low", "iso": "2026-12-17T12:00-08:00", "time": "12:00 PM"},
    {"cls": "ev-high", "iso": "2026-12-17T20:00-08:00", "time": "8:00 PM"},
]


def test_the_clock_face_follows_the_pages_own_times(on: Path) -> None:
    page = _page(on, f"stations/{SF}")
    times = [
        "2026-12-17T03:00-08:00",  # halfway from the low before the day to the first high
        "2026-12-17T06:00-08:00",  # at a high: the top
        "2026-12-17T09:00-08:00",  # halfway down the falling side
        "2026-12-17T14:00-08:00",  # a quarter of the way up the rising side
        "2026-12-17T20:00-08:00",  # at the last tide on the page: nothing after it
    ]
    got = _run(page, times, "2026-12-17T00:00-08:00 low", ROWS)
    assert [g["p"] and (g["p"]["angle"], g["p"]["kind"]) for g in got] == [
        (270, "high"),
        (0, "low"),
        (90, "low"),
        (225, "high"),
        None,
    ]
    assert got[0]["hand"] == "rotate(270 100 100)" and not got[0]["hidden"]
    assert got[0]["text"] == "3\u00a0h until the next predicted high tide."
    assert got[2]["text"] == "3\u00a0h until the next predicted low tide."
    # Past the page's last tide the dial is hidden again, not left where it was.
    assert not got[3]["hidden"] and got[4]["hidden"]


def test_the_clock_face_stays_hidden_when_it_has_no_reading(on: Path) -> None:
    page = _page(on, f"stations/{SF}")
    early = ["2026-12-17T03:00-08:00"]
    # No tide before the day on the page, a tide before it that cannot be
    # read, and a high before a high: no reading, so no dial.
    for before in (None, "", "yesterday low", "2026-12-17T00:00-08:00 slack", "2026-12-17T00:00-08:00 high"):
        got = _run(page, early, before, ROWS)
        assert got == [{"p": None, "hidden": True, "hand": None, "text": ""}], before
    # A stale page: every tide on it has passed.
    assert _run(page, ["2026-12-19T09:00-08:00"], "2026-12-17T00:00-08:00 low", ROWS)[0]["hidden"]
    # A page with no dial at all.
    assert _run(page, early, None, ROWS, noFigure=True)[0]["p"] is None


def test_the_accessibility_sample_has_the_tide_clock_page(on: Path) -> None:
    import importlib.util

    root = Path(__file__).parent.parent
    spec = importlib.util.spec_from_file_location("site_sample", root / "scripts/site_sample.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert tideclock.PATH in mod.sample(on)
    build = next(
        x
        for x in (root / "tools/site-checks/run.sh").read_text(encoding="utf-8").splitlines()
        if "tidehours --out" in x
    )
    assert "--tide-clock" in build


def test_the_publish_workflow_builds_and_checks_with_the_tide_clock() -> None:
    """Both commands or neither: a build with the switch on and a check
    without it would fail every page, and the reverse would too."""
    workflow = (Path(__file__).parent.parent / ".github/workflows/publish.yml").read_text(encoding="utf-8")
    for command in ("uv run --frozen tidehours --out site", "uv run --frozen python scripts/check_site.py site"):
        assert workflow.count(command) == 1
        rest = workflow.split(command, 1)[1]
        assert "--tide-clock" in re.split(r"(?<!\\)\n", rest, maxsplit=1)[0], command
