"""A state's year at a glance: for each town of the state that has a year
page, the year's highest and lowest predicted tide, with a link to that
town's year page (docs/DECISIONS.md 0090).

Only with both switches on (`--year-pages --state-year-pages`), and only for
a state with at least `MIN_TOWNS` year pages: one town's year is its own
page already. The page is at /states/<code>/<YEAR>/.

The tides are the year pages' own (yearpage.compute, the same call), so a
town's row cannot disagree with its year page. The page carries no book or
calendar link of its own: each town's year page carries its station page's
sentences, and the row says what that page links to. Two tides a town, never
a month's or a day's table (0001, 0087).
"""

from __future__ import annotations

from dataclasses import dataclass

from .catalog import Station
from .yearpage import YEAR, Year

MIN_TOWNS = 2
TITLE_TIERS = (
    "{} tides {}: highest and lowest by town",
    "{} tides {}: highest and lowest",
    "{} tide chart {}",
    "{} tides {}",
)
TITLE_MAX = 60
DESCRIPTION_MAX = 155


def path(code: str, year: int = YEAR) -> str:
    return f"states/{code.lower()}/{year}/"


@dataclass(frozen=True)
class Town:
    station: Station
    place: str
    region: str | None
    year: Year
    books: int
    calendar: bool

    @property
    def printed(self) -> str:
        """What the town's year page links to: "Book", "2 books",
        "Calendar", "Book and calendar", "2 books and a calendar"."""
        books = "" if not self.books else ("Book" if self.books == 1 else f"{self.books} books")
        if not self.calendar:
            return books
        if not books:
            return "Calendar"
        return f"{books} and calendar" if self.books == 1 else f"{books} and a calendar"


def due(year_of: dict[str, int | None], state_of: dict[str, str]) -> set[str]:
    """The state codes due a page: those with at least MIN_TOWNS stations
    whose year page is for YEAR. `year_of` is station id -> its year page's
    year or None; `state_of` is station id -> state code."""
    count: dict[str, int] = {}
    for sid, year in year_of.items():
        if year == YEAR:
            count[state_of[sid]] = count.get(state_of[sid], 0) + 1
    return {code for code, n in count.items() if n >= MIN_TOWNS}


def title(state_name: str, year: int = YEAR) -> str:
    """The longest of TITLE_TIERS that fits in TITLE_MAX characters, else
    the shortest."""
    titles = [t.format(state_name, year) for t in TITLE_TIERS]
    return next((t for t in titles if len(t) <= TITLE_MAX), titles[-1])


def description(state_name: str, towns: list[Town], year: int = YEAR) -> str:
    """Names the first and last town in coast order when it fits."""
    head = f"{state_name} tides in {year}: the highest and lowest predicted tide at {len(towns)} towns"
    tiers = (f"{head}, from {towns[0].place} to {towns[-1].place}.", f"{head}.") if len(towns) >= 2 else (f"{head}.",)
    return next((t for t in tiers if len(t) <= DESCRIPTION_MAX), tiers[-1])
