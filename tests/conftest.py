"""Shared test setup.

The tide gifts page (docs/DECISIONS.md 0041) lists the moon calendars and
the printed tide tables in every build, whatever its states, so with the
committed gift list every test build would carry the page and its footer
link. The tests that are about other things build without it: for the
whole session, `gifts.load()` with no path reads an empty list.
tests/test_gifts.py names the committed list with `--gifts` wherever it
means the site as published, as tests/test_site.py names empty calendar and
poster lists so that its tests stay about the site without them.

The made-to-order calendar (docs/DECISIONS.md 0077) puts a sentence on the
page of every station with harmonic constants of its own, so it is off for
the session in the same way: `custom.load()` with no path reads a file
with an empty listing id. tests/test_station_custom_calendar.py names its
own file, or the committed one, with `--custom-calendar`.

The West Coast king-tide pages name each state's book from
copy/state_books.json (docs/DECISIONS.md 0084), in every build, so they
are off for the session too: `booklets.KING_STATES` is empty.
tests/test_king_books.py turns them on for its own builds."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from tidehours import booklets, custom, gifts


@pytest.fixture(scope="session", autouse=True)
def no_gifts_unless_named(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    empty = tmp_path_factory.mktemp("no-gifts") / "gifts.json"
    empty.write_text('{"gifts": []}', encoding="utf-8")
    off = empty.with_name("custom_calendar.json")
    off.write_text(
        '{"listing": "", "year": 2027, "title": "", "before": "", "after": "", "pageBefore": "", "pageAfter": ""}',
        encoding="utf-8",
    )
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(gifts, "LIST", empty)
        mp.setattr(custom, "LIST", off)
        mp.setattr(booklets, "KING_STATES", ())
        yield empty
