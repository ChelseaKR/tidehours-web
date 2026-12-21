"""The station catalog: the Tide Hours app's bundled `stations.json`
(NOAA CO-OPS harmonic constants, datums and subordinate offsets), decoded the
way TideCore's StationCatalog decodes it, plus NOAA's region names.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from .engine import HarmonicPredictor, Offsets, Predictor, SubordinatePredictor, YearCache
from .names import fixed_name
from .subordinate import is_twin
from .tidetype import TideType, tide_type

DATA_DIR = Path(__file__).resolve().parent / "data"


class CatalogError(ValueError):
    pass


# Abbreviations in NOAA's station names that stay in capitals. Everything else
# NOAA writes in capitals (its convention for the long-running reference
# stations, "SAN FRANCISCO (Golden Gate)", "BOSTON") is a place name.
ACRONYMS = frozenset(
    [
        "AFB",
        "AK",
        "ANVSA",
        "CBBT",
        "GNSS",
        "GPS",
        "ICW",
        "ICWW",
        "LAWMA",
        "MA",
        "MARAD",
        "MSF",
        "NAB",
        "NAS",
        "NC",
        "NE",
        "NERR",
        "NOAA",
        "NW",
        "NY",
        "PGA",
        "RR",
        "SE",
        "SW",
        "US",
        "USCG",
        "USS",
    ]
)
_CAPS_WORD = re.compile(r"\b[A-Z][A-Z']+\b(?![&-])")


def tidy_name(name: str) -> str:
    """NOAA's name with words in capitals written as place names
    ("SAN FRANCISCO (Golden Gate)" -> "San Francisco (Golden Gate)").
    Abbreviations (ICWW, USCG, and dotted ones like N.J. or D.C.) are kept.
    Display only: ids, URLs and the data file keep NOAA's name (DECISIONS 0013)."""

    def fix(m: re.Match[str]) -> str:
        w = m.group(0)
        if w in ACRONYMS:
            return w
        return "'".join(part[:1] + part[1:].lower() for part in w.split("'"))

    return _CAPS_WORD.sub(fix, name)


# NOAA's region names for the three U.S. Virgin Islands. NOAA codes some of
# their stations PR (state "PR" in its station metadata, and so in the app's
# bundle), which put Cruz Bay or Magens Bay on the Puerto Rico page. A station
# in one of these regions is listed under VI, in the islands' own time zone
# (the same clock as Puerto Rico's, UTC-4 all year), docs/DECISIONS.md 0017.
USVI_REGIONS = frozenset(["St. Croix Island", "St. Johns Island", "St. Thomas Island"])
USVI_TZ = "America/St_Thomas"


def territory(state: str, tz: str, region: str | None) -> tuple[str, str]:
    """The (state, time zone) a station is listed under: NOAA's, except that
    a U.S. Virgin Islands station is VI in America/St_Thomas."""
    if region in USVI_REGIONS or state == "VI":
        return "VI", USVI_TZ
    return state, tz


# Two-letter codes and the names the site lists them under.
STATE_NAMES = {
    "AK": "Alaska", "AL": "Alabama", "AS": "American Samoa", "CA": "California", "CT": "Connecticut",
    "DC": "District of Columbia", "DE": "Delaware", "FL": "Florida", "GA": "Georgia", "GU": "Guam",
    "HI": "Hawaii", "LA": "Louisiana", "MA": "Massachusetts", "MD": "Maryland", "ME": "Maine",
    "MP": "Northern Mariana Islands", "MS": "Mississippi", "NC": "North Carolina", "NH": "New Hampshire",
    "NJ": "New Jersey", "NY": "New York", "OR": "Oregon", "PA": "Pennsylvania", "PR": "Puerto Rico",
    "RI": "Rhode Island", "SC": "South Carolina", "TX": "Texas", "UM": "U.S. Minor Outlying Islands",
    "VA": "Virginia", "VI": "U.S. Virgin Islands", "WA": "Washington",
}  # fmt: skip
# The older abbreviations NOAA ends some station names with ("Burlington,
# N.J.", "Point Adams, Oreg."). A name that already ends in its state's name
# or one of these does not get the code appended (DECISIONS 0018); a station
# NOAA lists without a state takes the state its name ends in.
STATE_ABBREVIATIONS = {
    "AK": ("Alas.",), "AL": ("Ala.",), "CA": ("Calif.", "Cal."), "CT": ("Conn.",), "DC": ("D.C.",),
    "DE": ("Del.",), "FL": ("Fla.",), "GA": ("Ga.",), "LA": ("La.",), "MA": ("Mass.",), "MD": ("Md.",),
    "ME": ("Me.",), "MS": ("Miss.",), "NC": ("N.C.",), "NH": ("N.H.",), "NJ": ("N.J.",), "NY": ("N.Y.",),
    "OR": ("Oreg.", "Ore."), "PA": ("Pa.",), "RI": ("R.I.",), "SC": ("S.C.",), "TX": ("Tex.",),
    "VA": ("Va.",), "WA": ("Wash.",),
}  # fmt: skip


def _state_suffixes() -> dict[str, str]:
    out = {name.lower(): code for code, name in STATE_NAMES.items()}
    for code, abbrs in STATE_ABBREVIATIONS.items():
        out.update({a.lower(): code for a in abbrs})
    return out


_SUFFIX_STATE = _state_suffixes()


def name_state(name: str) -> str | None:
    """The state a station name ends in after its last comma ("Bladensburg,
    Md." -> "MD"), or None."""
    if "," not in name:
        return None
    return _SUFFIX_STATE.get(name.rsplit(",", 1)[1].strip().lower())


# Stations NOAA lists without a state that are on U.S. islands its station
# names identify (DECISIONS 0018): six harmonic stations, and four
# subordinate ones in the Northern Mariana Islands that NOAA predicts from
# Guam.
TERRITORY_STATES = {
    "1619000": "UM",  # JOHNSTON ATOLL
    "1619910": "UM",  # SAND ISLAND, MIDWAY ISLANDS
    "1630000": "GU",  # APRA HARBOR, GUAM
    "1631428": "GU",  # Pago Bay, Guam
    "1770000": "AS",  # PAGO PAGO Harbor, Tutuila Island
    "1890000": "UM",  # WAKE ISLAND (U.S.)
    "TPT2621": "MP",  # Pagan Island
    "TPT2623": "MP",  # Saipan Harbor, Saipan Island
    "TPT2625": "MP",  # Tinian Island
    "TPT2627": "MP",  # Rota Island
}
# Stations NOAA lists without a state, filed by hand from where they are
# (DECISIONS 0018), each with the reason its page gives.
PLACE_STATES = {
    "TEC1645": ("NY", "Chelsea is on Staten Island, in New York City, across the Arthur Kill from New Jersey."),
}
# NOAA's UTC-10 offset gives an Alaska station with no state Pacific/Honolulu
# in the bundle; the western Aleutians keep Hawaii-Aleutian time with daylight
# saving time, America/Adak, as the app does for stations NOAA codes AK.
ALEUTIAN_TZ = "America/Adak"

# Stations NOAA codes with the wrong state (DECISIONS 0018): Tanapag Harbor is
# on Saipan, in the Northern Mariana Islands, not Guam; Apia is in independent
# Samoa, not American Samoa, so it has no state here and keeps Samoa's own
# clock (UTC+13, a day ahead of American Samoa's UTC-11).
STATE_CORRECTIONS = {
    "1633227": ("MP", "Tanapag Harbor is on Saipan, in the Northern Mariana Islands."),
    "1778000": (
        "",
        "Apia is in independent Samoa, not American Samoa, so it has no state here and its times are Samoa's.",
    ),
}
TZ_CORRECTIONS = {
    "1778000": "Pacific/Apia",
    # NOAA's offset (`timezonecorr`) puts these stations on the wrong side of
    # a time zone line; the zone here is the one the law sets for the place
    # (49 CFR Part 71; DECISIONS 0092). Florida's line between Eastern and
    # Central runs down the Apalachicola River, the Jackson River, the
    # Intracoastal Waterway and the west line of Gulf County (49 CFR 71.5(f)).
    "8726601": "America/New_York",  # Indian Rocks Beach (Coastal), Pinellas County, FL
    "8728408": "America/New_York",  # Dog Island, East End, Franklin County, FL
    "8728486": "America/New_York",  # St. George Island, Northeast End, Franklin County, FL
    "8728669": "America/New_York",  # St. George Island, Sikes Cut, Franklin County, FL
    "8728694": "America/New_York",  # White Beach, East Bay, Franklin County, FL
    "8729082": "America/Chicago",  # Deer Point Lake, Bay County, FL
    "8729142": "America/Chicago",  # Sulphur Point, Panama City, Bay County, FL
    "8729547": "America/Chicago",  # Okaloosa Island, Okaloosa County, FL
    "8729717": "America/Chicago",  # Navarre, Santa Rosa County, FL
    "8770570": "America/Chicago",  # Sabine Pass, TX (NOAA's own record says CST)
    # Hawaii-Aleutian time is only the Aleutian Islands west of 169 degrees
    # 30 minutes west (49 CFR 71.12); the rest of Alaska is Alaska time
    # (49 CFR 71.11).
    "9454818": "America/Anchorage",  # Blue Fiord, Prince William Sound
    "9458519": "America/Anchorage",  # Chowiet Island, Semidi Islands
    "9462450": "America/Anchorage",  # Nikolski, Umnak Island, 168.87 W
    "9462723": "America/Anchorage",  # Rootok Island, 165.51 W
    "9462144": "America/Adak",  # North side, Yunaska Island, 170.71 W
    "9462161": "America/Adak",  # East Cove, Yunaska Island, 170.56 W
    "9462239": "America/Adak",  # Applegate Cove, Chuginadak Island, 169.86 W
    "TWC2223": "America/Adak",  # Herbert Island, west side, 170.15 W
    "TWC2229": "America/Adak",  # Amukta Island, north side, 171.23 W
}
# NOAA's region for these places them in another island group (Guam's
# stations in "Northern Marianas Islands", Johnston and Midway in "Hawaiin
# Islands"); each is listed under its own island's name instead.
REGION_CORRECTIONS = {
    "1630000": "Guam",
    "1631428": "Guam",
    "1619000": "Johnston Atoll",
    "1619910": "Midway Islands",
    "1890000": "Wake Island",
}


# Where a station's coordinates rule out a state it would take from its
# reference station: the reference can be across a border (DECISIONS 0018).
# Each line is the state, what is across the border, and the test on
# (latitude, longitude). They are deliberately coarse, and every station NOAA
# itself codes with the state passes them, except NOAA's one Saipan station
# coded GU, which STATE_CORRECTIONS moves to MP (tests/test_site.py).
Border = tuple[str, str, Callable[[float, float], bool]]
BORDERS: tuple[Border, ...] = (
    ("WA", "British Columbia (49th parallel)", lambda la, lo: la >= 49.0),
    ("WA", "Vancouver Island (Strait of Juan de Fuca)", lambda la, lo: la >= 48.42 and lo <= -123.3),
    ("AK", "British Columbia (south of Dixon Entrance)", lambda la, lo: la < 54.6 and -141 < lo < -129),
    ("AK", "British Columbia (east of Pearse Canal)", lambda la, lo: la < 54.85 and -130.65 < lo < -129),
    ("CA", "Oregon (42nd parallel)", lambda la, lo: la > 42.0),
    ("OR", "California (42nd parallel)", lambda la, lo: la < 42.0),
    ("OR", "Washington (north of the Columbia River)", lambda la, lo: la > 46.26),
    ("FL", "Georgia or Alabama (31st parallel)", lambda la, lo: la > 31.0),
    ("FL", "Georgia (St. Marys River)", lambda la, lo: lo > -82.5 and la > 30.85),
    ("GA", "South Carolina (Savannah River)", lambda la, lo: la > 32.09 and lo > -81.1),
    ("GA", "Florida (St. Marys River)", lambda la, lo: la < 30.7),
    ("SC", "North Carolina (Little River Inlet)", lambda la, lo: la > 33.8 and lo > -78.55),
    ("SC", "Georgia (Savannah River)", lambda la, lo: la < 32.0),
    ("NC", "South Carolina (Little River Inlet)", lambda la, lo: la < 33.85 and lo < -78.5),
    ("NC", "Virginia (36.55 degrees north)", lambda la, lo: la > 36.56),
    ("LA", "Mississippi (Pearl River)", lambda la, lo: la > 30.15 and lo > -89.55),
    ("LA", "Texas (Sabine River)", lambda la, lo: lo < -93.9),
    ("MS", "Louisiana (Pearl River)", lambda la, lo: lo < -89.65),
    ("MS", "Alabama", lambda la, lo: lo > -88.39),
    ("VA", "Maryland (Eastern Shore line)", lambda la, lo: lo > -76.25 and la > 38.03),
    ("VA", "North Carolina (36.55 degrees north)", lambda la, lo: la < 36.54),
    ("DC", "Maryland or Virginia", lambda la, lo: not (38.79 <= la <= 39.0 and -77.13 <= lo <= -76.9)),
    ("GU", "the Northern Mariana Islands", lambda la, lo: la > 13.8),
    ("MP", "Guam", lambda la, lo: la < 13.8),
)


def across_border(state: str, lat: float, lon: float) -> str | None:
    """What is across the border when (lat, lon) cannot be in `state`, or
    None when nothing in BORDERS rules it out."""
    for code, across, outside in BORDERS:
        if code == state and outside(lat, lon):
            return across
    return None


@dataclass(frozen=True)
class Station:
    id: str
    name: str
    state: str  # two-letter code; "" when NOAA lists none and none is filed (0018)
    lat: float
    lon: float
    tz: str
    reference_id: str | None  # set for subordinate stations
    region: str | None  # NOAA's region name; None when NOAA's list has none
    # Where `state` comes from when it is not NOAA's (DECISIONS 0018):
    # "territory" (TERRITORY_STATES), "place" (PLACE_STATES),
    # "name" (the state the name ends in),
    # "reference" (the reference station's) or "correction" (STATE_CORRECTIONS).
    filed_by: str | None = None
    noaa_state: str = ""  # NOAA's code, as in the bundle
    noaa_region: str | None = None  # NOAA's region name, before REGION_CORRECTIONS
    # The reference station's id when NOAA's corrections leave every time and
    # every high-tide height as the reference's (subordinate.is_twin): the
    # page is then a copy of the reference's page (DECISIONS 0033).
    twin_of: str | None = None

    @property
    def is_subordinate(self) -> bool:
        return self.reference_id is not None

    @property
    def correction_note(self) -> str | None:
        """Why the site does not use NOAA's state code, for a corrected
        station, or why it is filed where it is, for one filed by place."""
        if self.filed_by == "correction":
            return STATE_CORRECTIONS[self.id][1]
        if self.filed_by == "place":
            return PLACE_STATES[self.id][1]
        return None

    @property
    def display_name(self) -> str:
        """The name with the state code after it, unless the name already
        ends in that state ("Burlington, N.J.", "Apra Harbor, Guam"). "Wake
        Island (U.S.)" drops "(U.S.)" once its code says so."""
        name = self.name
        if self.state and name.endswith(" (U.S.)"):
            name = name[: -len(" (U.S.)")]
        if not self.state or name_state(name) == self.state:
            return name
        return f"{name}, {self.state}"


@dataclass
class Catalog:
    stations: list[Station]
    retrieved: str
    attribution: str
    skipped: list[str]
    _by_id: dict[str, Station]
    _harmonic: dict[str, HarmonicPredictor]
    _offsets: dict[str, Offsets]
    _amplitudes: dict[str, dict[str, float]]

    def station(self, station_id: str) -> Station | None:
        return self._by_id.get(station_id)

    def predictor(self, station_id: str) -> Predictor:
        station = self._by_id[station_id]
        if station.reference_id is None:
            return self._harmonic[station_id]
        return SubordinatePredictor(self._harmonic[station.reference_id], self._offsets[station_id])

    def offsets(self, station_id: str) -> Offsets:
        return self._offsets[station_id]

    def harmonic(self, station_id: str) -> HarmonicPredictor:
        return self._harmonic[station_id]

    def constituent_names(self, station_id: str) -> list[str]:
        """A harmonic station's constituents by name, in its predictor's order."""
        return list(self._amplitudes[station_id])

    def tide_type(self, station_id: str) -> TideType | None:
        """A harmonic station's type of tide from its own constants; None for a
        subordinate station or one missing K1, O1, M2 or S2 (DECISIONS 0014)."""
        amplitudes = self._amplitudes.get(station_id)
        return tide_type(amplitudes) if amplitudes is not None else None


def file_state(row: dict[str, Any], ref_state: str) -> tuple[str, str | None]:
    """The (state, filed_by) a station is listed under (DECISIONS 0018):
    NOAA's code unless STATE_CORRECTIONS has one; for a station NOAA lists
    without a state, the hand maps (TERRITORY_STATES, PLACE_STATES), else the state its name ends in, else its
    reference station's, each only when its coordinates are not across a
    border from that state."""
    sid, noaa = row["id"], row["st"]
    if sid in STATE_CORRECTIONS:
        return STATE_CORRECTIONS[sid][0], "correction"
    if noaa:
        return noaa, None
    if sid in TERRITORY_STATES:
        return TERRITORY_STATES[sid], "territory"
    if sid in PLACE_STATES:
        return PLACE_STATES[sid][0], "place"
    for code, how in ((name_state(row["n"]), "name"), (ref_state, "reference")):
        if code and across_border(code, row["la"], row["lo"]) is None:
            return code, how
    return "", None


def _station(
    row: dict[str, Any], ref: str | None, noaa_region: str | None, ref_state: str, twin_of: str | None = None
) -> Station:
    filed_state, filed = file_state(row, ref_state)
    region = REGION_CORRECTIONS.get(row["id"], noaa_region)
    tz = TZ_CORRECTIONS.get(row["id"], row["tz"])
    if filed and filed_state == "AK" and tz == "Pacific/Honolulu":
        tz = ALEUTIAN_TZ
    code, tz = territory(filed_state, tz, region)
    name = fixed_name(row["id"], tidy_name(row["n"]))  # NOAA's name, corrected (DECISIONS 0020)
    return Station(row["id"], name, code, row["la"], row["lo"], tz, ref, region, filed, row["st"], noaa_region, twin_of)


def _compounds(raw: dict[str, Any]) -> dict[str, list[tuple[str, int]]]:
    out: dict[str, list[tuple[str, int]]] = {}
    for name, parts in (raw.get("compound") or {}).items():
        out[name] = [(str(p[0]), int(p[1])) for p in parts]
    return out


def load(
    stations_path: Path | None = None,
    regions_path: Path | None = None,
) -> Catalog:
    stations_path = stations_path or DATA_DIR / "stations.json"
    regions_path = regions_path or DATA_DIR / "regions.json"
    raw = json.loads(stations_path.read_text(encoding="utf-8"))
    if raw.get("schema") != 1:
        raise CatalogError(f"unsupported stations.json schema {raw.get('schema')!r}")
    regions_raw = json.loads(regions_path.read_text(encoding="utf-8"))
    regions: dict[str, str] = regions_raw["regions"]

    names = [str(row[0]) for row in raw["constituents"]]
    speeds = np.array([float(row[1]) for row in raw["constituents"]], dtype=np.float64)
    years = YearCache(names, _compounds(raw), {k: float(v) for k, v in (raw.get("compoundPhase") or {}).items()})

    stations: list[Station] = []
    harmonic: dict[str, HarmonicPredictor] = {}
    offsets: dict[str, Offsets] = {}
    amplitudes: dict[str, dict[str, float]] = {}
    skipped: list[str] = []
    for h in raw["harmonic"]:
        idx, amp, ph = [], [], []
        for term in h["c"]:
            if len(term) != 3 or not 0 <= int(term[0]) < len(names):
                raise CatalogError(f"constituent term for {h['id']}")
            idx.append(int(term[0]))
            amp.append(float(term[1]))
            ph.append(float(term[2]))
        amplitudes[h["id"]] = {names[i]: a for i, a in zip(idx, amp, strict=True)}
        harmonic[h["id"]] = HarmonicPredictor(float(h["z0"]), idx, amp, ph, speeds, years)
        stations.append(_station(h, None, regions.get(h["id"]), ""))
    ref_state = {st.id: st.state for st in stations}
    for s in raw["subordinate"]:
        # TideCore skips a subordinate station whose reference or heights are
        # missing; so does the site, and it reports the count.
        if s["ref"] not in harmonic or s["k"] not in ("R", "F") or s.get("hh") is None or s.get("hl") is None:
            skipped.append(s["id"])
            continue
        o = offsets[s["id"]] = Offsets(s["ref"], s["k"], float(s["th"]), float(s["tl"]), float(s["hh"]), float(s["hl"]))
        twin = s["ref"] if is_twin(o) else None
        stations.append(_station(s, s["ref"], regions.get(s["id"]), ref_state[s["ref"]], twin))
    by_id: dict[str, Station] = {}
    for st in stations:
        by_id.setdefault(st.id, st)
    return Catalog(
        stations=list(by_id.values()),
        retrieved=str(raw["retrieved"]),
        attribution=str(raw["attribution"]),
        skipped=skipped,
        _by_id=by_id,
        _harmonic=harmonic,
        _offsets=offsets,
        _amplitudes=amplitudes,
    )
