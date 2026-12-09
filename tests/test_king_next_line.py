"""The Next line on the West Coast king-tide calendars (docs/DECISIONS.md
0055).

The "When are the king tides" box on the Washington, Oregon and California
calendars gains one line at its top, written by the page's script: "Next:
Dec 20–30, 2026, highest Dec 23–26 depending on the place." before a
stretch of king-tide days, "Under way: …" during one, and nothing after the
last. The build writes no words for it. It writes the calendar's runs as
stretches of consecutive days (kingtides.stretches), each with its dates
and the rest of the sentence, and the script picks the first stretch not
yet over on the state's clock. These tests run the page's real inline
script under Node with a pinned clock and a small stand-in for the line's
element, as tests/test_today.py does for the station pages, and read the
built pages back with htmlq.

The dates expected here are the ones checked against NOAA's published
predictions on 2026-11-21 (growth/king-tides-january-2027, section 1).
"""

from __future__ import annotations

import importlib.util
import itertools
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from tidehours import cli, htmlq, kingtides

NOW = "2026-12-17T11:20:00Z"  # the day the line ships
WEST = {"WA": "washington", "OR": "oregon", "CA": "california"}
EAST = {"ME": "maine", "MA": "massachusetts"}
SCRIPT = re.compile(r"<script>\s*(// The Next line \(docs/DECISIONS\.md 0055\).*?)</script>", re.S)
# The standing wording rules for tide copy, and no urgency or claim.
BANNED = re.compile(
    r"\b(fish\w*|boat\w*|surf\w*|clam\w*|tide[ -]?pool\w*|swim\w*|div(e|es|ed|ing)|snorkel\w*|kayak\w*|"
    r"hurry|today only|last chance|limited|don't miss|act fast|safe\w*|danger\w*|best|official)\b|[$%★!]",
    re.I,
)

# Builds the line's element from the built page's attributes, runs the
# page's script against it with `new Date()` pinned, and prints the line.
HARNESS = r"""
const vm = require("node:vm");
const input = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
const RealDate = Date;
const pinned = RealDate.parse(input.now);
class PinnedDate extends RealDate {
  constructor(...a) { if (a.length === 0) super(pinned); else super(...a); }
  static now() { return pinned; }
}
const text = (n) => (typeof n === "string" ? n : n.textContent);
function element(tag) {
  return {
    tag, children: [], _text: "",
    get textContent() { return this.children.length ? this.children.map(text).join("") : this._text; },
    set textContent(v) { this.children = []; this._text = v; },
    append(...nodes) { this._text = ""; this.children.push(...nodes); },
  };
}
const line = Object.assign(element("p"), { hidden: true, attrs: input.attrs });
line.getAttribute = (n) => (n in line.attrs ? line.attrs[n] : null);
const document = {
  querySelector: (q) => (q === "[data-kt-next-line]" && input.present ? line : null),
  createElement: element,
};
vm.runInNewContext(input.script, { document, Date: PinnedDate, Intl, JSON });
const bold = line.children.find((c) => typeof c !== "string" && c.tag === "b");
process.stdout.write(JSON.stringify({
  hidden: line.hidden, text: line.textContent, bold: bold ? bold.textContent : null,
}));
"""


def node() -> str:
    # Not a skip: a missing Node would make every test here pass silently.
    found = shutil.which("node")
    assert found, "these tests need Node on PATH (Node 22+, see tools/site-checks/.nvmrc)"
    return found


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("next-line")
    assert cli.main(["--out", str(out), "--now", NOW, "--states", ",".join([*WEST, *EAST])]) == 0
    return out


@pytest.fixture(scope="module")
def check_site() -> Any:
    path = Path(__file__).resolve().parent.parent / "scripts" / "check_site.py"
    spec = importlib.util.spec_from_file_location("check_site_for_next_line", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def page(site: Path, code: str) -> str:
    return (site / kingtides.calendar_path(code) / "index.html").read_text(encoding="utf-8")


def the_line(html: str) -> htmlq.Element:
    (line,) = htmlq.marked(htmlq.read(html), "data-kt-next-line")
    return line


def run(html: str, now: str, present: bool = True) -> dict[str, Any]:
    script = SCRIPT.search(html)
    assert script
    payload = {"script": script.group(1), "now": now, "present": present, "attrs": the_line(html).attrs}
    out = subprocess.run(  # noqa: S603 - our own harness, fixed arguments
        [node(), "-e", HARNESS], input=json.dumps(payload), capture_output=True, text=True, check=True, timeout=60
    )
    result: dict[str, Any] = json.loads(out.stdout)
    return result


def said(site: Path, code: str, now: str) -> str | None:
    result = run(page(site, code), now)
    return None if result["hidden"] else str(result["text"])


@pytest.mark.parametrize(
    ("code", "now", "expect"),
    [
        # Dec 17, the day it ships: Washington's December has two stretches,
        # Dec 8–16 (three stations, over) and Dec 20–30 (all ten).
        ("WA", NOW, "Next: Dec 20–30, 2026, highest Dec 23–26 depending on the place."),
        ("OR", NOW, "Next: Dec 21–26, 2026, highest on Dec 24."),
        ("CA", NOW, "Next: Dec 21–26, 2026, highest on Dec 24."),
        # During the December run, and its last day.
        ("WA", "2026-12-24T20:00:00Z", "Under way: Dec 20–30, 2026, highest Dec 23–26 depending on the place."),
        ("WA", "2026-12-31T07:59:00Z", "Under way: Dec 20–30, 2026, highest Dec 23–26 depending on the place."),
        # The day after it, and the January run.
        ("WA", "2026-12-31T08:00:00Z", "Next: Jan 18–27, 2027, highest Jan 20–25 depending on the place."),
        ("OR", "2026-12-29T20:00:00Z", "Next: Jan 19–24, 2027, highest on Jan 22."),
        ("CA", "2026-12-29T20:00:00Z", "Next: Jan 19–23, 2027, highest Jan 21–22 depending on the place."),
        ("WA", "2027-01-19T20:00:00Z", "Under way: Jan 18–27, 2027, highest Jan 20–25 depending on the place."),
        # February: four Washington stations and four Oregon ones; none in
        # California, whose line is gone after Jan 23.
        ("WA", "2027-01-28T20:00:00Z", "Next: Feb 19–24, 2027, highest Feb 20–22 depending on the place."),
        ("OR", "2027-01-28T20:00:00Z", "Next: Feb 18–21, 2027, highest on Feb 20."),
        ("CA", "2027-01-24T20:00:00Z", None),
        # After the calendar's last stretch there is no line.
        ("WA", "2027-02-25T20:00:00Z", None),
        ("OR", "2027-02-22T20:00:00Z", None),
    ],
)
def test_the_line_says_what_is_next_or_under_way(site: Path, code: str, now: str, expect: str | None) -> None:
    assert said(site, code, now) == expect


def test_the_day_turns_on_the_state_clock(site: Path) -> None:
    """11:30 PM on Dec 19 in Pacific time is still before the run; half
    past midnight on Dec 20 is in it, though both are Dec 20 in UTC."""
    assert said(site, "WA", "2026-12-20T07:30:00Z") == (
        "Next: Dec 20–30, 2026, highest Dec 23–26 depending on the place."
    )
    assert said(site, "WA", "2026-12-20T08:30:00Z") == (
        "Under way: Dec 20–30, 2026, highest Dec 23–26 depending on the place."
    )


def test_the_lead_is_bold(site: Path) -> None:
    result = run(page(site, "OR"), NOW)
    assert result["bold"] == "Next: Dec 21–26, 2026"
    assert result["text"] == "Next: Dec 21–26, 2026, highest on Dec 24."


def test_no_element_no_line(site: Path) -> None:
    result = run(page(site, "WA"), NOW, present=False)
    assert result["hidden"] is True and result["text"] == ""


@pytest.mark.parametrize("code", list(WEST))
def test_built_empty_and_hidden_at_the_top_of_the_box(site: Path, code: str) -> None:
    """The HTML has no words for the line: without the script there is none.
    It is the box's first element after its heading."""
    els = htmlq.read(page(site, code))
    (line,) = htmlq.marked(els, "data-kt-next-line")
    assert "hidden" in line.attrs and line.text == ""
    assert line.attrs["data-tz"] == "America/Los_Angeles"
    heading = next(i for i, el in enumerate(els) if el.attrs.get("id") == "kt-glance")
    assert els[heading + 1] is line
    assert els[heading + 2].tag == "ul"


@pytest.mark.parametrize("code", list(WEST))
def test_stretches_are_the_tables_runs_merged(site: Path, code: str) -> None:
    """Every run in the tables falls inside one stretch, each stretch's
    first and last days are a run's, and no two stretches touch."""
    html = page(site, code)
    stretches = json.loads(the_line(html).attrs["data-kt-stretches"])
    runs = [el.attrs["data-kt-cal"].split() for el in htmlq.marked(htmlq.read(html), "data-kt-cal", "tr")]
    assert runs
    for _sid, first, last, peak, _time in runs:
        (s,) = [s for s in stretches if s[0] <= first and last <= s[1]]
        assert s[0] <= peak <= s[1]
    assert {s[0] for s in stretches} <= {r[1] for r in runs}
    assert {s[1] for s in stretches} <= {r[2] for r in runs}
    for a, b in itertools.pairwise(stretches):
        assert a[1] < b[0]


@pytest.mark.parametrize("code", list(EAST))
def test_maine_and_massachusetts_have_no_line(site: Path, code: str) -> None:
    html = page(site, code)
    assert htmlq.marked(htmlq.read(html), "data-kt-next-line") == []
    assert "tidehoursKingNext" not in html


def test_the_words_break_no_wording_rule(site: Path) -> None:
    for code in WEST:
        line = the_line(page(site, code))
        words = [line.attrs["data-next"], line.attrs["data-during"]]
        words += [s[2] + s[3] for s in json.loads(line.attrs["data-kt-stretches"])]
        for w in words:
            assert BANNED.search(w) is None, w


def test_the_banned_words_check_can_fail() -> None:
    for bad in ("Next: a good day for tide pools", "Hurry!", "safe to visit", "best viewing"):
        assert BANNED.search(bad) is not None, bad


def test_stretches_merge_touching_runs_only() -> None:
    def run_of(first: str, last: str, peak: str) -> Any:
        return type("U", (), {"first": first, "last": last, "peak": type("P", (), {"date": peak})})

    runs: Any = [
        run_of("2026-12-24", "2026-12-30", "2026-12-26"),  # out of order: sorted first
        run_of("2026-12-08", "2026-12-16", "2026-12-10"),
        run_of("2026-12-17", "2026-12-18", "2026-12-17"),  # touches: merged
        run_of("2026-12-20", "2026-12-25", "2026-12-23"),  # a day between: its own
    ]
    assert kingtides.stretches([kingtides.CalendarMonth(2026, 12, runs)]) == [
        kingtides.Stretch("2026-12-08", "2026-12-18", "2026-12-10", "2026-12-17"),
        kingtides.Stretch("2026-12-20", "2026-12-30", "2026-12-23", "2026-12-26"),
    ]


def test_check_site_passes_the_build(site: Path, check_site: Any) -> None:
    problems = check_site.check_king_calendar(site, check_site.load())
    assert [p for p in problems if "Next line" in p] == []


@pytest.mark.parametrize(
    ("code", "sabotage", "expect"),
    [
        ("WA", lambda h: h.replace('"2026-12-20", "2026-12-30"', '"2026-12-21", "2026-12-30"', 1), "stretches"),
        ("OR", lambda h: h.replace(' data-tz="America/Los_Angeles"', ' data-tz="America/New_York"', 1), "zone"),
        ("CA", lambda h: h.replace("data-kt-stretches='", "data-x='", 1), "not JSON"),
        ("CA", lambda h: h.replace("tidehoursKingNext.show(document", "void(document", 1), "no script"),
        ("ME", lambda h: h.replace("<ul>", "<p data-kt-next-line hidden></p><ul>", 1), "without one"),
    ],
)
def test_check_site_catches_a_broken_line(
    site: Path, tmp_path: Path, check_site: Any, code: str, sabotage: Any, expect: str
) -> None:
    """Negative controls: wrong days, a missing attribute, no script, and a
    line on a calendar that has none are each reported."""
    bad = tmp_path / "bad"
    shutil.copytree(site, bad)
    target = bad / kingtides.calendar_path(code) / "index.html"
    before = target.read_text(encoding="utf-8")
    after = sabotage(before)
    assert after != before  # the sabotage applied
    target.write_text(after, encoding="utf-8")
    problems = check_site.check_king_calendar(bad, check_site.load())
    assert any(p.startswith(kingtides.calendar_path(code)) and expect in p for p in problems), problems
