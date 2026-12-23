"""Each station's times are in the time zone the law sets for the place
(49 CFR Part 71), not the one NOAA's offset implies (DECISIONS 0092).

NOAA's metadata put 19 stations on the wrong side of a zone line: Okaloosa
Island in Eastern time, Dog Island in Central, the eastern Aleutians in
Hawaii-Aleutian time. These tests fail on those zones."""

from __future__ import annotations

import pytest

from tidehours.catalog import load

EASTERN, CENTRAL = "America/New_York", "America/Chicago"
ALASKA, ALEUTIAN = "America/Anchorage", "America/Adak"

FIXED = {
    "8726601": EASTERN,  # Indian Rocks Beach (Coastal), FL
    "8728408": EASTERN,  # Dog Island, East End, FL
    "8728486": EASTERN,  # St. George Island, Northeast End, FL
    "8728669": EASTERN,  # St. George Island, Sikes Cut, FL
    "8728694": EASTERN,  # White Beach, East Bay, FL
    "8729082": CENTRAL,  # Deer Point Lake, FL
    "8729142": CENTRAL,  # Sulphur Point, Panama City, FL
    "8729547": CENTRAL,  # Okaloosa Island, FL
    "8729717": CENTRAL,  # Navarre, FL
    "8770570": CENTRAL,  # Sabine Pass, TX
    "9454818": ALASKA,  # Blue Fiord, AK
    "9458519": ALASKA,  # Chowiet Island, AK
    "9462450": ALASKA,  # Nikolski, AK
    "9462723": ALASKA,  # Rootok Island, AK
    "9462144": ALEUTIAN,  # North side, Yunaska Island, AK
    "9462161": ALEUTIAN,  # East Cove, Yunaska Island, AK
    "9462239": ALEUTIAN,  # Applegate Cove, Chuginadak Island, AK
    "TWC2223": ALEUTIAN,  # Herbert Island, AK
    "TWC2229": ALEUTIAN,  # Amukta Island, AK
}


@pytest.fixture(scope="module")
def zones() -> dict[str, tuple[str, float, float, str]]:
    return {s.id: (s.state, s.lat, s.lon, s.tz) for s in load().stations}


@pytest.mark.parametrize(("sid", "tz"), sorted(FIXED.items()))
def test_corrected_station_zones(zones: dict[str, tuple[str, float, float, str]], sid: str, tz: str) -> None:
    assert zones[sid][3] == tz


def test_gulf_states_are_central(zones: dict[str, tuple[str, float, float, str]]) -> None:
    wrong = sorted(sid for sid, (st, _, _, tz) in zones.items() if st in {"TX", "LA", "MS", "AL"} and tz != CENTRAL)
    assert not wrong


def test_florida_either_side_of_the_line(zones: dict[str, tuple[str, float, float, str]]) -> None:
    """West of Gulf County (about 85.4 W) is Central; east of the
    Apalachicola River's mouth (about 84.95 W) is Eastern. Stations between
    are near the line and checked by hand."""
    fl = {sid: v for sid, v in zones.items() if v[0] == "FL"}
    assert len(fl) > 500
    assert not sorted(sid for sid, (_, _, lon, tz) in fl.items() if lon < -85.45 and tz != CENTRAL)
    assert not sorted(sid for sid, (_, _, lon, tz) in fl.items() if lon > -84.95 and tz != EASTERN)


def test_alaska_hawaii_aleutian_line(zones: dict[str, tuple[str, float, float, str]]) -> None:
    """Hawaii-Aleutian time is the Aleutian Islands west of 169.5 W (and
    across the 180th meridian); the Pribilofs, St. Matthew and St. Lawrence
    Island are farther north and keep Alaska time."""
    ak = {sid: v for sid, v in zones.items() if v[0] == "AK"}
    assert len(ak) > 500
    for sid, (_, lat, lon, tz) in ak.items():
        aleutian = lat < 55.0 and (lon < -169.5 or lon > 0)
        assert (tz == ALEUTIAN) == aleutian, (sid, lat, lon, tz)
