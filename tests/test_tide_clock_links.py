"""Amazon searches for tide clocks on the tide clock page (docs/DECISIONS.md
0093): off by default, and off means no trace; on means up to three tagged
searches on the tide clock page only, after the method section, with the
disclosure right before them, and the privacy and terms lines. Negative
controls prove the off checks and check_site can fail."""

from __future__ import annotations

import html as htmllib
import importlib.util
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

from tidehours import affiliate, cli, clocklinks, site

NOW = "2026-11-01T11:20:00Z"
TAG = "tidehours-20"
HUB = "tide-clock/index.html"
AMAZON_A = re.compile(r'<a\b[^>]*href="(https://www\.amazon\.com/[^"]*)"[^>]*>', re.I)
# Words and signs the section's own prose must never use (no claims, prices or ratings).
FORBIDDEN = re.compile(r"\b(best|top|only|first|cheap|deals?|rated|accurate|recommend\w*)\b|[$%★]", re.I)


def build(out: Path, *extra: str) -> Path:
    assert cli.main(["--out", str(out), "--now", NOW, "--states", "GU", "--tide-clock", *extra]) == 0
    return out


@pytest.fixture(scope="module")
def off(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build(tmp_path_factory.mktemp("off"), "--ga4-id", "G-TEST123")


@pytest.fixture(scope="module")
def on(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build(tmp_path_factory.mktemp("on"), "--ga4-id", "G-TEST123", "--tide-clock-links")


def read(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8")


def text_of(html: str) -> str:
    return " ".join(htmllib.unescape(re.sub(r"<[^>]+>", " ", html)).split())


def _check_site() -> Any:
    spec = importlib.util.spec_from_file_location("check_site", Path(__file__).parent.parent / "scripts/check_site.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def site_problems(root: Path, on: bool, tag: str = "") -> list[str]:
    found: list[str] = _check_site().check_affiliate(root, sorted(root.rglob("*.html")), tag, clock_links=on)
    return found


def off_problems(root: Path) -> list[str]:
    """Everything the switch-off build must not contain. Shared by the off
    test and its negative control, so the control exercises the same checks."""
    problems: list[str] = []
    for f in sorted(root.rglob("*")):
        if not f.is_file() or f.suffix not in (".html", ".xml", ".txt", ".json"):
            continue
        body = f.read_text(encoding="utf-8")
        rel = f.relative_to(root).as_posix()
        if "amazon" in body.lower():
            problems.append(f"{rel}: amazon")
        if affiliate.DISCLOSURE in body:
            problems.append(f"{rel}: disclosure")
        if "gear_click" in body:
            problems.append(f"{rel}: gear_click")
        if clocklinks.MARK in body or clocklinks.PRIVACY_ID in body:
            problems.append(f"{rel}: section")
    if "display ads" in text_of(read(root, "privacy/index.html")):
        problems.append("privacy: changed")
    return problems


def test_off_by_default() -> None:
    assert site.Config().tide_clock_links is False
    assert clocklinks.block(False) is None
    assert clocklinks.notice(False) is None


def test_the_links_need_the_tide_clock_page(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="--tide-clock-links needs --tide-clock"):
        cli.main(["--out", str(tmp_path), "--now", NOW, "--states", "GU", "--tide-clock-links"])


def test_switch_off_build_has_no_trace(off: Path) -> None:
    assert off_problems(off) == []
    assert site_problems(off, False) == []


def test_off_test_fails_when_the_switch_is_forced_on(on: Path) -> None:
    """Negative control: the same off checks, run on a build with the switch
    on, must fail on every count, and check_site told the switch is off
    must object to the section."""
    assert AMAZON_A.search(read(on, HUB))  # the switch really is on
    found = off_problems(on)
    assert f"{HUB}: amazon" in found
    assert f"{HUB}: disclosure" in found
    assert f"{HUB}: gear_click" in found
    assert f"{HUB}: section" in found
    assert "privacy/index.html: section" in found and "privacy: changed" in found
    told_off = site_problems(on, False)
    assert f"{HUB}: a tide clock links section where none belongs" in told_off
    assert "privacy/index.html: the tide clock links paragraph is present with the switch off" in told_off


def test_switch_on_links(on: Path) -> None:
    hub = read(on, HUB)
    links = AMAZON_A.findall(hub)
    copy = json.loads(clocklinks.COPY.read_text(encoding="utf-8"))
    want_terms = [item["terms"] for item in copy["links"]]
    assert want_terms == ["tide clock", "brass tide clock", "time and tide clock"]
    assert len(links) == len(want_terms) <= clocklinks.MAX_LINKS
    for href, terms in zip(links, want_terms, strict=True):
        parts = urlsplit(htmllib.unescape(href))
        assert f"{parts.scheme}://{parts.netloc}{parts.path}" == "https://www.amazon.com/s"
        assert parse_qs(parts.query) == {"k": [terms], "tag": [TAG]}
    for a in re.findall(r"<a\b[^>]*amazon\.com[^>]*>", hub):
        assert 'rel="sponsored nofollow noopener"' in a
        assert 'data-ga-placement="tide_clock"' in a
    labels = re.findall(r'data-ga-type="amazon_search"[^>]*>([^<]+)</a>', hub)
    assert labels == [item["label"] for item in copy["links"]]
    assert site_problems(on, True) == []


def test_the_section_comes_last_with_the_disclosure_before_the_links(on: Path) -> None:
    hub = read(on, HUB)
    section = hub.index(clocklinks.MARK)
    assert hub.index("</section>", hub.index('id="tc-method"')) < section
    assert hub.count(affiliate.DISCLOSURE) == 1
    disclosure = hub.index(affiliate.DISCLOSURE)
    first = AMAZON_A.search(hub)
    assert first is not None
    assert section < disclosure < first.start()
    assert not re.search(r"<h[1-6]\b", hub[disclosure : first.start()])
    assert 'href="/privacy/#tide-clock-links"' in hub[section:]


def test_links_only_on_the_tide_clock_page(on: Path) -> None:
    for f in on.rglob("*"):
        if f.is_file() and f.suffix in (".html", ".xml", ".txt", ".json"):
            rel = f.relative_to(on).as_posix()
            if rel != HUB:
                assert "amazon.com" not in f.read_text(encoding="utf-8").lower(), rel
    for rel in ("sitemap.xml", "llms.txt", "robots.txt", "lastmod.json"):
        if (on / rel).exists():
            assert "amazon" not in read(on, rel).lower(), rel
    assert not any(
        "amazon" in b.lower()
        for b in re.findall(r"<script type=\"application/ld\+json\">.*?</script>", read(on, HUB), re.S)
    )


def test_the_copy_makes_no_claims() -> None:
    copy = json.loads(clocklinks.COPY.read_text(encoding="utf-8"))
    prose = [copy["label"], copy["heading"], copy["intro"], copy["before"], copy["after"], copy["privacyLink"]]
    prose += [item["label"] for item in copy["links"]]
    for line in prose:
        assert not FORBIDDEN.search(line), line
    assert affiliate.DISCLOSURE in copy["privacy"]


def test_privacy_and_terms_say_so(on: Path) -> None:
    copy = json.loads(clocklinks.COPY.read_text(encoding="utf-8"))
    privacy = read(on, "privacy/index.html")
    assert f'<h2 id="{clocklinks.PRIVACY_ID}">{copy["privacyHeading"]}</h2>' in privacy
    assert copy["privacy"] in text_of(privacy)
    assert "no forms and no display ads." in text_of(privacy)
    assert "Apple, App Store and Amazon are the names and trademarks" in text_of(read(on, "terms/index.html"))


def _tamper(root: Path, tmp_path: Path, old: str, new: str, count: int = 1) -> Path:
    """A copy of the built hub and privacy pages with one edit to the hub."""
    out = tmp_path / "site"
    for rel in (HUB, "privacy/index.html", "terms/index.html"):
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        (out / rel).write_text(read(root, rel), encoding="utf-8")
    hub = read(out, HUB)
    assert hub.count(old) >= 1, old
    (out / HUB).write_text(hub.replace(old, new, count), encoding="utf-8")
    return out


@pytest.mark.parametrize(
    ("old", "new", "problem"),
    [
        ("tag=tidehours-20", "tag=someoneelse-20", "does not carry tag tidehours-20"),
        ("https://www.amazon.com/s?", "https://www.amazon.com/dp/B000000000?", "is not a plain Amazon search"),
        ('rel="sponsored nofollow noopener"', 'rel="noopener"', "rel is ['noopener']"),
        (affiliate.DISCLOSURE, "I may earn from purchases.", "Amazon's disclosure is not once"),
        ("tag=tidehours-20", "tag=tidehours-20&amp;ref=x", "is not a plain Amazon search"),
    ],
)
def test_check_site_catches_a_broken_section(on: Path, tmp_path: Path, old: str, new: str, problem: str) -> None:
    """Negative controls: each edit applies (asserted in _tamper) and check_site objects."""
    broken = _tamper(on, tmp_path, old, new)
    assert read(broken, HUB) != read(on, HUB)
    found = site_problems(broken, True)
    assert any(problem in p for p in found), found


def test_check_site_catches_a_moved_section(on: Path, tmp_path: Path) -> None:
    hub = read(on, HUB)
    m = re.search(r"<section\b[^>]*" + re.escape(clocklinks.MARK) + r"[^>]*>.*?</section>\n?", hub, re.S)
    assert m is not None
    moved = hub[: m.start()] + hub[m.end() :]
    anchor = '<section aria-labelledby="tc-method"'
    assert moved.count(anchor) == 1
    moved = moved.replace(anchor, m.group(0) + anchor)
    out = tmp_path / "site"
    (out / HUB).parent.mkdir(parents=True)
    (out / HUB).write_text(moved, encoding="utf-8")
    found = site_problems(out, True)
    assert f"{HUB}: the tide clock links come before the end of the method section" in found


def test_check_site_catches_a_fourth_link_and_a_missing_section(on: Path, tmp_path: Path) -> None:
    hub = read(on, HUB)
    item = re.search(r"    <li><a href=\"https://www\.amazon\.com/s[^\n]*</li>\n", hub)
    assert item is not None
    extra = _tamper(on, tmp_path / "a", item.group(0), item.group(0) * 2)
    assert any("4 amazon links in the tide clock links section" in p for p in site_problems(extra, True))
    m = re.search(r"<section\b[^>]*" + re.escape(clocklinks.MARK) + r"[^>]*>.*?</section>\n?", hub, re.S)
    assert m is not None
    gone = _tamper(on, tmp_path / "b", m.group(0), "")
    assert f"{HUB}: 0 tide clock links sections, exactly 1 expected" in site_problems(gone, True)


def test_the_publish_workflow_does_not_turn_the_links_on_by_itself() -> None:
    """The switch is the owner's: the workflow carries the flag on the build
    and on check_site together, or on neither."""
    text = (Path(__file__).parent.parent / ".github/workflows/publish.yml").read_text(encoding="utf-8")
    assert text.count("--tide-clock-links") in (0, 2)
