"""Flood levels on station pages and the live gauge reading
(docs/DECISIONS.md 0079): the data, the sentences, the two switches, the
rules scripts/check_site.py holds a build to, and the page's script, run in
Node with NOAA's answers faked. Negative controls prove each rule can fail.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from tidehours import catalog, cli, flood, floodcheck, site

# San Francisco's predicted highs on December 23 and 24, 2026 print as
# 7.2 ft; the National Weather Service's minor level there prints as 7.0 ft.
NOW = "2026-12-23T11:20:00Z"
SF = "9414290"  # National Weather Service levels, minor only
ALAMEDA = "9414750"  # NOAA's own levels only
NO_GAUGE = "9410580"  # Newport Bay Entrance: harmonic, no gauge in the file
SUFFIXES = {".html", ".xml", ".txt", ".json", ".js", ".css"}
TRACES = (
    "data-flood",
    'class="flood',
    "live-water",
    "data-live",
    "tidehoursLive",
    "api.tidesandcurrents.noaa.gov/api/",
)


def build(out: Path, *extra: str, now: str = NOW, states: str = "CA") -> Path:
    assert cli.main(["--out", str(out), "--now", now, "--states", states, *extra]) == 0
    return out


@pytest.fixture(scope="module")
def off(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build(tmp_path_factory.mktemp("off"))


@pytest.fixture(scope="module")
def levels(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build(tmp_path_factory.mktemp("levels"), "--flood")


@pytest.fixture(scope="module")
def live(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build(tmp_path_factory.mktemp("live"), "--flood", "--live-water")


@pytest.fixture(scope="module")
def stations() -> list[catalog.Station]:
    return catalog.load().stations


def read(root: Path, rel: str) -> str:
    return (root / rel / "index.html").read_text(encoding="utf-8")


def station(root: Path, sid: str) -> str:
    return read(root, f"stations/{sid}")


def traces(root: Path) -> list[str]:
    found = []
    for f in sorted(root.rglob("*")):
        if f.is_file() and f.suffix in SUFFIXES and any(t in f.read_text(encoding="utf-8") for t in TRACES):
            found.append(f.relative_to(root).as_posix())
    return found


def differing(a: Path, b: Path) -> list[str]:
    names = {f.relative_to(root).as_posix() for root in (a, b) for f in root.rglob("*") if f.is_file()}
    return sorted(
        n
        for n in names
        if not ((a / n).is_file() and (b / n).is_file() and (a / n).read_bytes() == (b / n).read_bytes())
    )


def changed(root: Path, tmp_path: Path, rel: str, old: str, new: str, count: int = 1) -> Path:
    """A copy of a build with one page edited: the negative controls. The
    edit must apply, or the control proves nothing."""
    bad = tmp_path / "bad"
    shutil.copytree(root, bad)
    f = bad / rel / "index.html"
    text = f.read_text(encoding="utf-8")
    assert text.count(old) >= 1, f"{old!r} is not in {rel}"
    f.write_text(text.replace(old, new, count), encoding="utf-8")
    assert f.read_text(encoding="utf-8") != text
    return bad


# The data


def test_the_committed_file_is_noaas_gauges_and_levels() -> None:
    gauges, retrieved = flood.load()
    harmonic = {s.id for s in catalog.load().stations if not s.is_subordinate}
    with_levels = [g for g in gauges.values() if g.thresholds is not None]
    assert dt.date.fromisoformat(retrieved) >= dt.date(2026, 12, 16)
    assert set(gauges) <= harmonic, "only stations predicted from their own constants have a gauge"
    assert (len(gauges), len(with_levels)) == (236, 186)
    assert sum(1 for g in with_levels if g.thresholds and g.thresholds.source == "nws") == 170
    assert sum(1 for g in with_levels if g.thresholds and g.thresholds.source == "nos") == 16


def test_levels_are_feet_above_mllw_and_the_weather_services_come_first() -> None:
    gauges, _ = flood.load()
    charleston = gauges["8665530"].thresholds
    assert charleston is not None and charleston.source == "nws"
    assert [(n, flood.tenth(v)) for n, v in charleston.levels] == [("minor", 7.0), ("moderate", 7.5), ("major", 8.0)]
    sf = gauges[SF].thresholds
    assert sf is not None and sf.source == "nws" and [n for n, _ in sf.levels] == ["minor"]
    alameda = gauges[ALAMEDA].thresholds
    assert alameda is not None and alameda.source == "nos" and len(alameda.levels) == 3


def write(tmp_path: Path, stations: dict[str, Any]) -> Path:
    f = tmp_path / "flood.json"
    f.write_text(json.dumps({"retrieved": "2026-12-16", "stations": stations}), encoding="utf-8")
    return f


def test_a_gauge_without_a_minor_level_has_no_levels(tmp_path: Path) -> None:
    f = write(tmp_path, {"1": {}, "2": {"mllwOnStationDatumFt": 1.0, "nws": {"moderate": 9.0}}})
    gauges, _ = flood.load(f)
    assert gauges == {"1": flood.Gauge(None), "2": flood.Gauge(None)}


def test_bad_data_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="without MLLW"):
        flood.load(write(tmp_path, {"1": {"nws": {"minor": 9.0}}}))
    with pytest.raises(ValueError, match="do not rise"):
        flood.load(write(tmp_path, {"1": {"mllwOnStationDatumFt": 1.0, "nws": {"minor": 9.0, "moderate": 8.0}}}))
    (tmp_path / "flood.json").write_text('{"stations": {}}', encoding="utf-8")
    with pytest.raises(ValueError, match="retrieved"):
        flood.load(tmp_path / "flood.json")


# The sentences

T = flood.Thresholds("nws", (("minor", 7.04), ("moderate", 7.5)))
DATES = [dt.date(2026, 12, 23), dt.date(2026, 12, 24)]


def high(day: int, time: str, height: float) -> flood.High:
    return flood.High(DATES[day], time, height)


def test_no_high_reaches_names_the_highest() -> None:
    said = flood.reach_sentence(T, DATES, [high(0, "9:46 AM", 6.1), high(1, "10:37 AM", 6.4)], flood.copy())
    assert said == (
        "No high tide predicted here for Wednesday, Dec 23 or Thursday, Dec 24 reaches the minor level. "
        "The highest is 6.4 ft, on Thursday, Dec 24 at 10:37 AM."
    )


def test_reaching_highs_are_listed_with_their_level() -> None:
    highs = [high(0, "9:46 AM", 7.2), high(0, "11:00 PM", 5.0), high(1, "10:37 AM", 7.6)]
    assert flood.reach_sentence(T, DATES, highs, flood.copy()) == (
        "Predicted high tides at or above the minor level: Wednesday, Dec 23 at 9:46 AM, 7.2 ft (minor); "
        "Thursday, Dec 24 at 10:37 AM, 7.6 ft (moderate)."
    )
    assert flood.reach_stamp(T, highs) == "moderate"


def test_heights_are_compared_as_printed() -> None:
    """6.96 ft prints as 7.0 ft and the 7.04 ft level prints as 7.0 ft: the
    sentence agrees with the table above it."""
    assert T.reached(6.96) == "minor" and T.reached(6.94) is None
    assert flood.reach_stamp(T, [high(0, "9:46 AM", 6.94)]) == "none"


def test_a_page_with_no_high_tide_says_so_and_names_no_height() -> None:
    said = flood.reach_sentence(T, DATES, [], flood.copy())
    assert said == "No high tide is predicted here on Wednesday, Dec 23 or Thursday, Dec 24."
    assert not re.search(r"\d ft", said)


# The switches


def test_both_are_off_by_default_and_leave_no_trace(off: Path, stations: list[catalog.Station]) -> None:
    cfg = site.Config()
    assert (cfg.flood, cfg.live_water) == (False, False)
    assert traces(off) == []
    assert floodcheck.check(off, stations) == []


def test_live_water_needs_flood(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="needs --flood"):
        cli.main(["--out", str(tmp_path), "--now", NOW, "--states", "CA", "--live-water"])
    assert floodcheck.check(tmp_path, [], live_on=True) == ["the live reading is on without the flood levels"]


def test_flood_changes_only_the_pages_of_stations_with_levels(off: Path, levels: Path) -> None:
    gauges, _ = flood.load()
    want = sorted(
        f"stations/{sid}/index.html"
        for sid, g in gauges.items()
        if g.thresholds is not None and (off / "stations" / sid).is_dir()
    )
    assert len(want) > 10
    # lastmod.json holds each page's fingerprint, so it changes with them.
    assert differing(off, levels) == ["lastmod.json", *want]
    assert traces(levels) == want


def test_live_adds_the_gauge_pages_and_the_privacy_section(levels: Path, live: Path) -> None:
    gauges, _ = flood.load()
    want = sorted(
        [f"stations/{sid}/index.html" for sid in gauges if (levels / "stations" / sid).is_dir()]
        + ["lastmod.json", "privacy/index.html"]
    )
    assert differing(levels, live) == want
    assert "tidehoursLive" not in station(live, NO_GAUGE)


# The pages


def test_the_levels_section(levels: Path) -> None:
    page = station(levels, SF)
    section = floodcheck.FLOOD_SECTION.search(page)
    assert section is not None
    assert section.group(1, 2, 3) == ("nws", "7.0", "minor")
    said = floodcheck.plain(section.group(4))
    assert (
        "The National Weather Service's flood levels for this gauge, in feet above MLLW: minor flooding from 7.0 ft."
        in said
    )
    assert (
        "Predicted high tides at or above the minor level: Wednesday, Dec 23 at 9:46 AM, 7.2 ft (minor); "
        "Thursday, Dec 24 at 10:37 AM, 7.2 ft (minor)."
    ) in said
    assert "It is not a flood forecast" in said
    assert "Flood watches, warnings and advisories come from the National Weather Service" in said
    assert "https://forecast.weather.gov/MapClick.php?lat=37.8063&amp;lon=-122.4659" in section.group(4)
    assert "https://tidesandcurrents.noaa.gov/waterlevels.html?id=9414290" in section.group(4)
    assert "official" not in said.lower()


def test_noaas_own_levels_say_whose_they_are(levels: Path) -> None:
    section = floodcheck.FLOOD_SECTION.search(station(levels, ALAMEDA))
    assert section is not None and section.group(1) == "nos"
    said = floodcheck.plain(section.group(4))
    assert "NOAA's high tide flooding levels for this gauge" in said
    assert "National Weather Service's flood levels" not in said


def test_the_build_writes_no_observation(live: Path) -> None:
    page = station(live, SF)
    section = floodcheck.LIVE_SECTION.search(page)
    assert section is not None and section.group(1) == SF
    assert '<p id="live-reading"></p>' in section.group(2)
    said = floodcheck.plain(section.group(2))
    assert not any(ch.isdigit() for ch in said)
    assert "This reading is an observation" in said and "Every other number on this page is a prediction." in said
    assert "come from the National Weather Service" in said
    assert floodcheck.PREDICTIONS in page


def test_the_privacy_page_says_the_browser_asks_noaa(levels: Path, live: Path) -> None:
    assert "api.tidesandcurrents.noaa.gov" not in read(levels, "privacy")
    said = floodcheck.plain(read(live, "privacy"))
    assert "your browser asks NOAA's public data service (api.tidesandcurrents.noaa.gov)" in said
    assert "NOAA sees your IP address and which station you asked about" in said


# check_site's rules, and that each can fail


def problems(root: Path, stations: list[catalog.Station], flood_on: bool = True, live_on: bool = True) -> list[str]:
    return floodcheck.check(root, stations, flood_on=flood_on, live_on=live_on)


def test_the_builds_pass(levels: Path, live: Path, stations: list[catalog.Station]) -> None:
    assert problems(levels, stations, live_on=False) == []
    assert problems(live, stations) == []


def test_a_build_checked_with_the_wrong_switches_fails(
    off: Path, levels: Path, live: Path, stations: list[catalog.Station]
) -> None:
    assert f"stations/{SF}: a flood levels section on a page that is due none" in floodcheck.check(levels, stations)
    assert f"stations/{SF}: 0 flood levels sections, exactly 1 expected" in problems(off, stations, live_on=False)
    assert f"stations/{SF}: 'tidehoursLive' on a page that is due no live reading" in problems(
        live, stations, live_on=False
    )
    assert any("live reading sections, exactly 1 expected" in p for p in problems(levels, stations))


@pytest.mark.parametrize(
    ("old", "new", "expect"),
    [
        ("minor flooding from 7.0 ft", "minor flooding from 7.5 ft", "flood-levels reads"),
        ("7.2 ft (minor); ", "", "flood-reach reads"),
        ("It is not a flood forecast: ", "", "flood-caveat reads"),
        ("Flood watches, warnings and advisories come from the National Weather Service: ", "", "flood-caveat reads"),
        ('data-flood-reach="minor"', 'data-flood-reach="none"', "flood levels stamped"),
        ("forecast.weather.gov/MapClick.php?lat=37.8063", "forecast.weather.gov/MapClick.php?lat=38.8063", "links to"),
        ("They are predictions, not observed water levels", "They are water levels", "does not say its numbers"),
    ],
)
def test_a_changed_levels_section_fails(
    levels: Path, tmp_path: Path, stations: list[catalog.Station], old: str, new: str, expect: str
) -> None:
    bad = changed(levels, tmp_path, f"stations/{SF}", old, new)
    found = problems(bad, stations, live_on=False)
    assert found and all(p.startswith(f"stations/{SF}: ") for p in found)
    assert any(expect in p for p in found), found


def test_a_tide_table_that_disagrees_with_the_sentence_fails(
    levels: Path, tmp_path: Path, stations: list[catalog.Station]
) -> None:
    """The sentence is checked against the page's own tables: a high tide
    that no longer reaches the level makes the sentence wrong."""
    bad = changed(levels, tmp_path, f"stations/{SF}", "<td>7.2 ft ", "<td>6.2 ft ", count=2)
    found = problems(bad, stations, live_on=False)
    assert any("flood-reach reads" in p for p in found) and any("flood levels stamped" in p for p in found)


@pytest.mark.parametrize(
    ("old", "new", "expect"),
    [
        (
            '<p id="live-reading"></p>',
            '<p id="live-reading">Observed: 6.1 ft</p>',
            "wrote something into the live reading",
        ),
        ('data-live="9414290" hidden>', 'data-live="9414290">', "exactly 1 expected (hidden"),
        ('data-live="9414290"', 'data-live="9414750"', "asks for station"),
        ("This reading is an observation, ", "", "source line reads"),
        ("Every other number on this page is a prediction. ", "", "source line reads"),
        ("var tidehoursLive", "var tidesLive", "script is missing"),
    ],
)
def test_a_changed_live_section_fails(
    live: Path, tmp_path: Path, stations: list[catalog.Station], old: str, new: str, expect: str
) -> None:
    bad = changed(live, tmp_path, f"stations/{SF}", old, new)
    found = problems(bad, stations)
    assert any(expect in p for p in found), found


def test_the_live_script_on_another_page_fails(live: Path, tmp_path: Path, stations: list[catalog.Station]) -> None:
    script = "<script>var tidehoursLive = 1;</script></body>"
    bad = changed(live, tmp_path, f"stations/{NO_GAUGE}", "</body>", script)
    assert f"stations/{NO_GAUGE}: 'tidehoursLive' on a page that is due no live reading" in problems(bad, stations)
    bad = changed(live, tmp_path / "about", "about", "</body>", script)
    assert "about/index.html: 'tidehoursLive' on a page that is not a station's" in problems(bad, stations)


def test_a_privacy_page_that_does_not_say_it_fails(
    levels: Path, live: Path, tmp_path: Path, stations: list[catalog.Station]
) -> None:
    bad = changed(live, tmp_path, "privacy", "NOAA sees your IP address", "NOAA sees nothing")
    assert any(p.startswith("privacy/index.html: the live water section reads") for p in problems(bad, stations))
    shutil.copyfile(levels / "privacy" / "index.html", bad / "privacy" / "index.html")
    assert any(p.startswith("privacy/index.html: the live water section reads [], ") for p in problems(bad, stations))


# The page's script, in Node, with NOAA's answers faked

SCRIPT = re.compile(r"<script>\n// The water now.*?</script>", re.S)
HARNESS = r"""
const vm = require("node:vm");
const input = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
const asked = [];
const box = { hidden: true, getAttribute: () => input.station };
const reading = { textContent: "" };
const main = { getAttribute: () => input.tz };
const document = { getElementById: (id) => ({ "live-water": box, "live-reading": reading, main: main })[id] || null };
function fetcher(url, options) {
  asked.push({ url: url, options: options });
  const product = /product=([a-z_]+)/.exec(url)[1];
  const answer = input.answers[product];
  if (answer === "fail") return Promise.reject(new Error("network"));
  if (answer === "http") return Promise.resolve({ ok: false, json: () => Promise.reject(new Error("no body")) });
  return Promise.resolve({ ok: true, json: () => Promise.resolve(answer) });
}
// The page's own starter runs with no fetch: it must do nothing.
const context = { document: document, window: {}, Intl: Intl, Date: Date, Promise: Promise, Math: Math };
vm.createContext(context);
vm.runInContext(input.script, context);
const cfg = JSON.parse(/tidehoursLive\.start\(document, (\{.*?\}), window\.fetch/s.exec(input.script)[1]);
const started = asked.length;
Promise.resolve(context.tidehoursLive.start(document, cfg, fetcher, () => Date.parse(input.now))).then(() => {
  console.log(JSON.stringify({ started: started, hidden: box.hidden, text: reading.textContent, asked: asked }));
});
"""
NBSP = " "


def node() -> str:
    found = shutil.which("node")
    assert found, "these tests need Node on PATH (Node 22+, see tools/site-checks/.nvmrc)"
    return found


def run(root: Path, sid: str, now: str, level: Any, predictions: Any = None) -> dict[str, Any]:
    page = station(root, sid)
    script = SCRIPT.search(page)
    zone = re.search(r'data-tz="([^"]*)"', page)
    assert script and zone
    payload = {
        "script": script.group(0).removeprefix("<script>").removesuffix("</script>"),
        "station": sid,
        "tz": zone.group(1),
        "now": now,
        "answers": {
            "water_level": level,
            "predictions": predictions if predictions is not None else {"predictions": []},
        },
    }
    out = subprocess.run(  # noqa: S603 - our own harness, fixed arguments
        [node(), "-e", HARNESS], input=json.dumps(payload), capture_output=True, text=True, check=True, timeout=60
    )
    result: dict[str, Any] = json.loads(out.stdout)
    assert result["started"] == 0, "without fetch the page's script asks nothing"
    return result


def level(t: str, v: str, q: str = "p") -> dict[str, Any]:
    return {"metadata": {"id": SF}, "data": [{"t": t, "v": v, "s": "0.1", "f": "0,0,0,0", "q": q}]}


def tide(*pairs: tuple[str, str]) -> dict[str, Any]:
    return {"predictions": [{"t": t, "v": v} for t, v in pairs]}


def test_a_fresh_reading_above_the_prediction(live: Path) -> None:
    got = run(
        live,
        SF,
        "2026-12-23T18:50:00Z",
        level("2026-12-23 18:42", "6.561"),
        tide(("2026-12-23 18:36", "6.2"), ("2026-12-23 18:42", "6.148")),
    )
    assert got["hidden"] is False
    assert got["text"] == (
        f"Observed at NOAA's gauge here at 10:42 AM: 6.6{NBSP}ft above MLLW. "
        f"NOAA's predicted tide for that minute is 6.1{NBSP}ft, so the water is 0.5{NBSP}ft above the prediction. "
        "NOAA has not yet checked this reading."
    )


def test_it_asks_only_noaa_twice_and_sends_nothing_else(live: Path) -> None:
    got = run(live, SF, "2026-12-23T18:50:00Z", level("2026-12-23 18:42", "6.561"))
    base = (
        "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?date=latest&datum=MLLW&time_zone=gmt"
        "&units=english&format=json&application=tidehours.com&station=9414290&product="
    )
    assert sorted(a["url"] for a in got["asked"]) == [base + "predictions", base + "water_level"]
    assert all(
        a["options"] == {"credentials": "omit", "cache": "no-store", "referrerPolicy": "no-referrer"}
        for a in got["asked"]
    )


def test_below_the_same_and_checked(live: Path) -> None:
    at = "2026-12-23 18:42"
    below = run(live, SF, "2026-12-23T18:50:00Z", level(at, "5.90", "v"), tide((at, "6.148")))
    assert below["text"] == (
        f"Observed at NOAA's gauge here at 10:42 AM: 5.9{NBSP}ft above MLLW. "
        f"NOAA's predicted tide for that minute is 6.1{NBSP}ft, so the water is 0.2{NBSP}ft below the prediction."
    )
    same = run(live, SF, "2026-12-23T18:50:00Z", level(at, "6.12", "v"), tide((at, "6.148")))
    assert same["text"].endswith(f"is 6.1{NBSP}ft, the same to the tenth of a foot.")


def test_a_reading_at_a_flood_level_says_so(live: Path) -> None:
    at = "2026-12-23 18:42"
    got = run(live, SF, "2026-12-23T18:50:00Z", level(at, "7.31", "v"), tide((at, "7.0")))
    assert f"That is at or above the minor flooding level for this gauge, 7.0{NBSP}ft." in got["text"]
    under = run(live, SF, "2026-12-23T18:50:00Z", level(at, "6.94", "v"), tide((at, "7.0")))
    assert "flooding level" not in under["text"]


def test_without_a_prediction_for_that_minute_only_the_reading_shows(live: Path) -> None:
    for predictions in (tide(("2026-12-23 18:36", "6.2")), "fail", "http", tide(("2026-12-23 18:42", ""))):
        got = run(live, SF, "2026-12-23T18:50:00Z", level("2026-12-23 18:42", "6.561", "v"), predictions)
        assert got["text"] == f"Observed at NOAA's gauge here at 10:42 AM: 6.6{NBSP}ft above MLLW."


@pytest.mark.parametrize(
    "answer",
    [
        "fail",
        "http",
        {"error": {"message": "No data was found."}},
        {"data": []},
        level("2026-12-23 18:42", ""),
        level("2026-12-23 18:42", "abc"),
        level("not a time", "6.5"),
        level("2026-12-23 18:12", "6.5"),  # 38 minutes old
        level("2026-12-23 19:30", "6.5"),  # after the reader's clock
    ],
)
def test_no_reading_shows_nothing(live: Path, answer: Any) -> None:
    """No answer, no number, or an old one: the section stays hidden and
    empty. An absent reading is never a reading of zero."""
    got = run(live, SF, "2026-12-23T18:50:00Z", answer, tide(("2026-12-23 18:42", "6.148")))
    assert got["hidden"] is True and got["text"] == ""


def test_the_old_reading_control_shows_when_fresh(live: Path) -> None:
    """The stale case above hides for its age, not for something else."""
    got = run(live, SF, "2026-12-23T18:40:00Z", level("2026-12-23 18:12", "6.5"))
    assert got["hidden"] is False and "6.5" in got["text"]
