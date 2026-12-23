"""The tide gifts page, tide-gifts/ (docs/DECISIONS.md 0041): the committed
list is exactly the listings marked live; an entry without the date it was
marked live, or otherwise not a listing, stops the build; the page lists the
calendars and posters the station pages link to, the live gifts and the
custom print, by kind and by town, word for word; every English page's
footer links to it and the Spanish page's does not; the privacy and terms
pages name it; and a build with nothing to list has no page. A link from
the page to a listing that no list carries, which covers one not marked
live, fails check_site. Negative controls prove each check_site rule for
the page can fail, each asserting its sabotage changed the build.

The Guam listing ids and ASIN below are made up. They live only in lists a
test writes to a temporary directory; the committed lists hold the real
ones."""

from __future__ import annotations

import datetime as dt
import functools
import importlib.util
import json
import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from tidehours import booklets, calendars, catalog, cli, gifts, htmlq, posters, printables, rings

# The committed list. tests/conftest.py points gifts.load() with no path at
# an empty one for the other test modules; here the site as published names
# this file.
COMMITTED = Path(gifts.__file__).parent / "copy" / "gifts.json"

NOW = "2026-11-14T11:20:00Z"
SHOP = "https://www.etsy.com/shop/TideHours"
# The states of the committed lists' stations.
STATES = "ME,CA,OR,MA,GA,MD,WA,FL,NH,NC,AK,SC,NJ,DE"
PAGE = "tide-gifts/index.html"
FOOTER = ' · <a href="/tide-gifts/">Tide gifts</a>'
# With the custom print on the page, the title a search shows leads with it
# (0053); the heading stays.
TITLE = "Custom tide chart prints and tide gifts | Tide Hours"
HEADING = "Tide chart gifts and tide art prints"
DESCRIPTION = (
    "Gifts from Tide Hours, listed by kind and by town: custom tide chart prints, printed posters, a winter "
    "solstice print, year-of-daylight prints, sunrise and sunset calendars, tide art prints, tide posters, tide poster "
    "sets, 2027 tide calendars, moon phase calendars, night sky prints, a northern lights print, river year prints, "
    "sea level prints, sea "
    "temperature prints, land prints, Above and Below prints, River in Profile prints, Water Line prints, Typical "
    "Year of Snow prints, an Ice Edge by Year print, Temperature Stripes prints and typical year prints."
)
INTRO = (
    "Each one is made by Tide Hours. The tide gifts are drawn from the same tide predictions as this site: art, "
    "not for navigation, and not a NOAA product."
)
HOW = (
    "They are listed by kind, and by town within each kind. A town's name links to its tide times on this site, "
    "and each gift links to where it is sold, on Etsy."
)
SECTIONS = [
    "Custom tide chart prints",
    "Printed posters",
    "Winter solstice print",
    "Year-of-daylight prints",
    "Sunrise and sunset calendars",
    "Tide rings art prints",
    "Year-of-tides posters",
    "Year-of-tides poster sets",
    "Printable 2027 tide calendars",
    "Moon phase calendars",
    "Night sky prints",
    "Northern lights print",
    "River year prints",
    "Sea level prints",
    "Sea temperature prints",
    "Land prints",
    "Above and Below prints",
    "River in Profile prints",
    "Water Line prints",
    "Typical Year of Snow prints",
    "Ice Edge by Year print",
    "Temperature Stripes prints",
    "Typical year prints",
]
# The line under the second paragraph that links to the land and data
# prints' sections (0059).
FAMILIES = (
    '<p data-families>Land and data prints on this page: <a href="#g-land">In Profile</a>, <a href="#g-depth">Above '
    'and Below</a>, <a href="#g-riverprofile">River in Profile</a>, <a href="#g-waterline">Water Line</a>, <a '
    'href="#g-snow">Typical Year of Snow</a>, <a href="#g-ice">Ice Edge by Year</a> and <a '
    'href="#g-stripes">Temperature Stripes</a>.</p>'
)
# The made-to-order prints of the list: each line's words after the link
# are the listing's own approved description.
YEAR_IN_TIDES = (
    '<li data-gift="4617340915"><a href="https://www.etsy.com/listing/4617340915" rel="noopener">Your Year In '
    "Tides</a>. A whole year of tides at your place, drawn as rings, like the rings of a tree: the year someone "
    "was born, the year you married, the year you moved to the coast, or a year still ahead.</li>"
)
WEDDING_SIGN = (
    '<li data-gift="4617341518"><a href="https://www.etsy.com/listing/4617341518" rel="noopener">Beach Wedding '
    "Welcome Sign</a>. A welcome sign for a wedding by the water: the predicted tide at your town or beach on your "
    "wedding day, with the time of your ceremony marked on the curve.</li>"
)
# The four made-to-order occasion prints of 2026-11-15, after the wedding
# sign: each line's words after the link are the first paragraph of its
# listing's own description, one sentence.
NEW_HOME = (
    '<li data-gift="4618270033"><a href="https://www.etsy.com/listing/4618270033" rel="noopener">New Home Tide Chart '
    "Print</a>. A custom tide chart print of the day you got the keys, made to order as a digital file: a "
    "housewarming, first home or closing day gift.</li>"
)
NEW_GRANDPARENTS = (
    '<li data-gift="4618271113"><a href="https://www.etsy.com/listing/4618271113" rel="noopener">New Grandparents '
    "Tide Chart Print</a>. A custom tide chart print of the day they became grandparents, made to order as a digital "
    "file: a gift for a new grandma and grandpa.</li>"
)
BEACH_VACATION = (
    '<li data-gift="4618277948"><a href="https://www.etsy.com/listing/4618277948" rel="noopener">Beach Vacation Tide '
    "Chart Print</a>. A custom tide chart print of a day on your beach vacation, made to order as a digital file: a "
    "keepsake of a family trip or a honeymoon.</li>"
)
ADOPTION_DAY = (
    '<li data-gift="4618278782"><a href="https://www.etsy.com/listing/4618278782" rel="noopener">Adoption Day Tide '
    "Chart Print</a>. A custom tide chart print of your adoption day, made to order as a digital file: a keepsake of "
    "the day you became a family.</li>"
)
# The printed posters (0062, awaiting the owner's approval): the section's
# sentence, then each line, whose words after the link are the first
# sentence of the listing's own description, in list order.
PRINTED = (
    '<h2 id="g-printed">Printed posters</h2>\n  <p>Posters, a canvas, a throw blanket, a jigsaw puzzle and a wall '
    "calendar, printed for each order and shipped to US addresses: the posters on matte paper, unframed except the framed poster, which comes in a black "
    "wood frame; the canvas stretched over wood; the calendar wire-bound, with a hanging loop. Not "
    'digital downloads.</p>\n  <ul class="printables">\n    '
    '<li data-gift="4623311905"><a href="https://www.etsy.com/listing/4623311905" rel="noopener">Tide Poster 2027: '
    "San Francisco</a>. A year of tides at San Francisco, California, printed on matte poster paper and shipped to "
    "you: every predicted high and low tide of 2027, drawn as twelve ribbons, one for each month.</li>\n    "
    '<li data-gift="4628635091"><a href="https://www.etsy.com/listing/4628635091" rel="noopener">Above and Below '
    "Poster: Crater Lake</a>. Crater Lake, Oregon, drawn as 80 stacked profiles of the land and the lake floor: the lake&#39;s shape "
    "above and below its surface, line by line.</li>\n    "
    '<li data-gift="4628655287"><a href="https://www.etsy.com/listing/4628655287" rel="noopener">Above and Below '
    "Poster: Crystal Lake</a>. Crystal Lake, Benzie County, Michigan, drawn as 80 stacked profiles of the land and the lake floor: the lake&#39;s shape "
    "above and below its surface, line by line.</li>\n    "
    '<li data-gift="4628668596"><a href="https://www.etsy.com/listing/4628668596" rel="noopener">Above and Below '
    "Poster: Glen Lake</a>. Glen Lake, Leelanau County, Michigan, drawn as 80 stacked profiles of the land and the lake floor: the lake&#39;s shape "
    "above and below its surface, line by line.</li>\n    "
    '<li data-gift="4628661618"><a href="https://www.etsy.com/listing/4628661618" rel="noopener">Above and Below '
    "Poster: Higgins Lake</a>. Higgins Lake, Michigan, drawn as 80 stacked profiles of the land and the lake floor: the lake&#39;s shape "
    "above and below its surface, line by line.</li>\n    "
    '<li data-gift="4628648155"><a href="https://www.etsy.com/listing/4628648155" rel="noopener">Above and Below '
    "Poster: Lake Huron</a>. Lake Huron, drawn as 80 stacked profiles of the land and the lake floor: the lake&#39;s shape "
    "above and below its surface, line by line.</li>\n    "
    '<li data-gift="4628651026"><a href="https://www.etsy.com/listing/4628651026" rel="noopener">Above and Below '
    "Poster: Lake Michigan</a>. Lake Michigan, drawn as 80 stacked profiles of the land and the lake floor: the lake&#39;s shape "
    "above and below its surface, line by line.</li>\n    "
    '<li data-gift="4628654922"><a href="https://www.etsy.com/listing/4628654922" rel="noopener">Above and Below '
    "Poster: Lake Superior</a>. Lake Superior, drawn as 80 stacked profiles of the land and the lake floor: the lake&#39;s shape "
    "above and below its surface, line by line.</li>\n    "
    '<li data-gift="4623316311"><a href="https://www.etsy.com/listing/4623316311" rel="noopener">Above and Below '
    "Poster: Lake Tahoe</a>. Lake Tahoe, California and Nevada, drawn as 80 stacked profiles of the land and the "
    "lake floor, printed on matte poster paper and shipped to you: the lake&#39;s shape above and below its "
    "surface, line by line.</li>\n    "
    '<li data-gift="4623317837"><a href="https://www.etsy.com/listing/4623317837" rel="noopener">In Profile '
    "Poster: Denali</a>. Denali, Alaska, drawn as 80 stacked elevation profiles, printed on matte poster paper and "
    "shipped to you: the shape of the land, line by line.</li>\n    "
    '<li data-gift="4623323737"><a href="https://www.etsy.com/listing/4623323737" rel="noopener">Moon Phase '
    "Calendar 2027 Poster: US Time Zones</a>. The phases of the moon for 2027 on one sheet, printed on matte poster "
    "paper and shipped to you: a drawn moon for every day of the year in twelve month rows, with the date and time "
    "of every new moon, first quarter, full moon and last quarter.</li>\n    "
    '<li data-gift="4627403342"><a href="https://www.etsy.com/listing/4627403342" rel="noopener">Moon Phase '
    "Calendar 2027 Poster: Spiral</a>. A year of moons as one spiral, printed on matte poster paper and shipped to "
    "you: every night of 2027 drawn as the real face of the moon, lit to that night&#39;s phase, beginning with "
    "January 1 at the center and winding clockwise outward to December 31.</li>\n    "
    '<li data-gift="4632353130"><a href="https://www.etsy.com/listing/4632353130" rel="noopener">Moon Phase '
    "Calendar 2027 Framed Poster: Spiral</a>. A year of moons as one spiral, printed on matte poster paper, framed "
    "in black wood and shipped to you ready to hang: every night of 2027 drawn as the real face of the moon, lit to "
    "that night&#39;s phase, beginning with January 1 at the center and winding clockwise outward to December "
    "31.</li>\n    "
    '<li data-gift="4632373313"><a href="https://www.etsy.com/listing/4632373313" rel="noopener">Moon Phase '
    "Calendar 2027 Canvas: Spiral</a>. A year of moons as one spiral, printed on canvas: every night of 2027 drawn "
    "as the real face of the moon, lit to that night&#39;s phase, beginning with January 1 at the center and "
    "winding clockwise outward to December 31.</li>\n    "
    '<li data-gift="4632379653"><a href="https://www.etsy.com/listing/4632379653" rel="noopener">Moon Phase '
    "Calendar 2027 Blanket: Spiral</a>. A year of moons as one spiral, printed on a soft throw blanket: every night "
    "of 2027 drawn as the real face of the moon, lit to that night&#39;s phase, beginning with January 1 at the "
    "center and winding clockwise outward to December 31.</li>\n    "
    '<li data-gift="4632382751"><a href="https://www.etsy.com/listing/4632382751" rel="noopener">Moon Phase '
    "Calendar 2027 Puzzle: Spiral</a>. A year of moons as one spiral, printed as a jigsaw puzzle: every night of "
    "2027 drawn as the real face of the moon, lit to that night&#39;s phase, beginning with January 1 at the "
    "center and winding clockwise outward to December 31.</li>\n    "
    '<li data-gift="4628633328"><a href="https://www.etsy.com/listing/4628633328" rel="noopener">Moon Phase Wall '
    "Calendar 2027: US Time Zones</a>. A printed 2027 moon calendar arrives at your door: one 11 x 17 inch wall "
    "calendar with a cover and twelve month pages, wire-bound at the top with a hanging loop.</li>\n  </ul>"
)
# The printed posters that leave the page when 2027 is over (their `until`).
PRINTED_2027 = (
    "4623311905",
    "4623323737",
    "4627403342",
    "4632353130",
    "4632373313",
    "4632379653",
    "4632382751",
    "4628633328",
)
# The custom section's lines, in list order.
CUSTOMS = [
    "Custom Tide Chart Print",
    "Your Year In Tides",
    "Beach Wedding Welcome Sign",
    "New Home Tide Chart Print",
    "New Grandparents Tide Chart Print",
    "Beach Vacation Tide Chart Print",
    "Adoption Day Tide Chart Print",
]
# The made-to-order year-of-daylight print: the section's sentence, then
# the line, whose words after the link are the listing's own approved
# description (its first two sentences).
ANY_CITY = (
    '<h2 id="g-sun">Year-of-daylight prints</h2>\n  <p>The 2027 hours of daylight in one city, day by day. They '
    'show the sun, not the tide.</p>\n  <ul class="printables">\n    <li data-gift="4617410905"><a '
    'href="https://www.etsy.com/listing/4617410905" rel="noopener">2027 Year of Daylight Print: Any City</a>. Every '
    "day of 2027 in your city, drawn as light: a ring of 365 spokes, one for each day, with the hours the sun is up "
    "as a band of gold (or coral) around it. Made to order for any city in the world with a sunrise and a sunset "
    "every day of the year.</li>"
)
# The sunrise and sunset calendars, the night sky prints and the river
# prints: each section's sentence, then its first line, whose words after
# the link are the first sentence of its listing's own description.
SUNRISE = (
    '<h2 id="g-sunrise">Sunrise and sunset calendars</h2>\n  <p>The 2027 sunrise and sunset times in one city, a '
    'month to a page. They show the sun, not the tide.</p>\n  <ul class="printables">\n    <li '
    'data-gift="4617494392"><a href="https://www.etsy.com/listing/4617494392" rel="noopener">2027 Sunrise and '
    "Sunset Calendar: Anchorage</a>. A printable 2027 sunrise and sunset calendar for Anchorage, Alaska: every day "
    "of the year, a month to a page, with its sunrise, its sunset and how long the sun is up.</li>"
)
SKY = (
    '<h2 id="g-sky">Night sky prints</h2>\n  <p>The 2027 night sky over one city, or, on a Sky Almanac, over one '
    "US time zone, computed for a city in it. They show the sky, not the tide. Not a USNO or NASA product.</p>"
    '\n  <ul class="printables">\n    <li data-gift="4617489617"><a '
    'href="https://www.etsy.com/listing/4617489617" rel="noopener">2027 Night Sky Print: New York</a>. The night '
    "sky of 2027 over New York, New York, on one sheet: every full and new moon, the year&#39;s five eclipses, the "
    "peaks of seven meteor showers, and when each of the five bright planets is up after dusk or before dawn.</li>"
)
RIVER = (
    '<h2 id="g-river">River year prints</h2>\n  <p>Art from USGS daily streamflow data. They show a river, not the '
    'tide. Not a USGS product.</p>\n  <ul class="printables">\n    <li data-gift="4617481843"><a '
    'href="https://www.etsy.com/listing/4617481843" rel="noopener">Water Year 2026 Print: Yellowstone River</a>. A '
    "whole year of the Yellowstone River at Corwin Springs, Montana, drawn as one river running down the page: "
    "every day of the 2026 water year, October 1, 2025 to September 30, 2026, with the river&#39;s width each day "
    "set by that day&#39;s mean flow.</li>"
)
# The river prints' lines, in list order.
RIVERS = [
    "Water Year 2026 Print: Yellowstone River",
    "Water Year 2026 Print: Russian River",
    "Water Year 2026 Print: Mississippi River",
    "Water Year 2026 Print: Potomac River",
    "Water Year 2026 Print: Delaware River",
    "Water Year 2026 Print: Merrimack River",
    "Water Year 2026 Print: American River",
    "Water Year 2026 Print: Sacramento River",
    "Water Year 2026 Print: American and Sacramento",
    "Water Year 2026 Print: Two Rivers at Sacramento",
    "Water Year 2026 Print: American and Sacramento Map",
    "Water Year 2026 Print: Arkansas and Little Arkansas Map",
    "Water Year 2026 Print: Potomac and Shenandoah Map",
]
# The Two Rivers ring, after the two rivers side by side and before the maps.
TWO_RIVERS = (
    '<li data-gift="4618068249"><a href="https://www.etsy.com/listing/4618068249" rel="noopener">Water Year 2026 '
    "Print: Two Rivers at Sacramento</a>. The Sacramento River and the American River through one whole year, drawn "
    "as a ring with one spoke for each day of the 2026 water year, October 1, 2025 to September 30, 2026.</li>"
)
# The prints of 2026-11-15, none of the tide: each section's sentence, then
# its first line, whose words after the link are the first paragraph of its
# listing's own description.
AURORA = (
    '<h2 id="g-aurora">Northern lights print</h2>\n  <p>A year of geomagnetic storm days, from NOAA Space Weather '
    "Prediction Center data. It shows space weather, not the tide. A storm day does not mean the aurora was seen "
    'anywhere in particular. A record of the past, not a forecast. Not a NOAA product.</p>\n  <ul class="printables">'
    '\n    <li data-gift="4618073834"><a href="https://www.etsy.com/listing/4618073834" rel="noopener">Northern '
    "Lights Print: Geomagnetic Storm Days Nov 2025 to Oct 2026</a>. A year of geomagnetic storms on one sheet: every "
    "UTC day from November 1, 2025 to October 31, 2026, drawn as one spoke of a ring, with the storm days that can "
    "bring the northern lights colored by their NOAA storm level.</li>"
)
SEA_LEVEL = (
    '<h2 id="g-sealevel">Sea level prints</h2>\n  <p>Art from NOAA tide station data. They show monthly mean sea '
    "level, not the tide. A picture of the record, not a chart for reading values. Not a NOAA product.</p>\n  "
    '<ul class="printables">\n    <li data-gift="4618070585"><a href="https://www.etsy.com/listing/4618070585" '
    'rel="noopener">Sea Level Print: New York</a>. The whole record of monthly mean sea level at The Battery, at the '
    "southern tip of Manhattan in New York Harbor, from January 1856 to December 2025, drawn as one picture: one "
    "line of ink for each decade, read like a page.</li>"
)
SEA_TEMP = (
    '<h2 id="g-seatemp">Sea temperature prints</h2>\n  <p>Art from NOAA National Data Buoy Center data. They show '
    "the temperature of the water, not the tide. Each shows what its station recorded in one year; it does not say "
    'what the water will be on any day to come. Not a NOAA product.</p>\n  <ul class="printables">\n    <li '
    'data-gift="4618086106"><a href="https://www.etsy.com/listing/4618086106" rel="noopener">2025 Sea Temperature '
    "Print: Cape May</a>. All of 2025 in the water at Cape May, New Jersey: the mean water temperature of every day "
    "of the year, drawn as one ring.</li>"
)
LAND = (
    '<h2 id="g-land">Land prints</h2>\n  <p>Art made from U.S. Geological Survey elevation data. They show the '
    'shape of the land, not the tide. Not a USGS product.</p>\n  <ul class="printables">\n    <li '
    'data-gift="4618905514"><a href="https://www.etsy.com/listing/4618905514" rel="noopener">In Profile Print: '
    "Badwater Basin</a>. Badwater Basin, Death Valley, California, drawn as 80 stacked elevation profiles: the shape "
    "of the land, line by line. Badwater Basin is the lowest point in North America.</li>"
)
# The Above and Below prints of 2026-11-16: the land and the floor of its
# lake or bay, after the land prints, with a section and sentence of their
# own (their data are not all USGS elevation data, nor all land).
ABOVE_AND_BELOW = (
    '<h2 id="g-depth">Above and Below prints</h2>\n  <p>Art made from U.S. Geological Survey and NOAA elevation and '
    "survey data. They show the shape of the land above the water and below it, not the tide. Not a USGS or NOAA "
    'product.</p>\n  <ul class="printables">\n    <li data-gift="4618908156"><a '
    'href="https://www.etsy.com/listing/4618908156" rel="noopener">Above and Below Print: Crater Lake</a>. Crater '
    "Lake, Oregon, drawn as 80 stacked profiles of the land and the lake floor: the lake&#39;s shape above and below "
    "its surface, line by line.</li>"
)
# The land and data prints of 2026-11-21 (0059): each section's sentence
# and its first line.
RIVER_PROFILE = (
    '<h2 id="g-riverprofile">River in Profile prints</h2>\n  <p>Art made from NHDPlus river data, from the U.S. '
    "Environmental Protection Agency and the U.S. Geological Survey. They show the height of a river along its main "
    'stem, not the tide. Not a USGS or EPA product.</p>\n  <ul class="printables">\n    <li '
    'data-gift="4622968452"><a href="https://www.etsy.com/listing/4622968452" rel="noopener">River in Profile '
    "Print: Colorado River</a>. The Colorado River, from its head in the Never Summer Mountains, Colorado (40.47° "
    "N, 105.83° W) to the Mexican border, where the data set ends, drawn as one elevation profile: the height of "
    "the river along its main stem, 1,328 miles, from 10,128 ft down to 70 ft.</li>"
)
WATER_LINE = (
    '<h2 id="g-waterline">Water Line prints</h2>\n  <p>Art made from public lake-level data from the U.S. '
    "Geological Survey and the U.S. Bureau of Reclamation. They show a lake&#39;s surface elevation month by month, "
    'not the tide. Not a USGS or Bureau of Reclamation product.</p>\n  <ul class="printables">\n    <li '
    'data-gift="4622968904"><a href="https://www.etsy.com/listing/4622968904" rel="noopener">Water Line Print: '
    "Great Salt Lake</a>. Great Salt Lake, Utah, drawn as one water line: the lake&#39;s surface elevation month by "
    "month, Oct 1847 to Dec 2025, 1,775 months in one line.</li>"
)
SNOW = (
    '<h2 id="g-snow">Typical Year of Snow prints</h2>\n  <p>Art made from USDA Natural Resources Conservation '
    "Service SNOTEL data. They show the median snow water equivalent of each day at one measuring site over the 30 "
    "winters 1991 to 2020, not the tide. Not a forecast and not the snow of any one year. Not an NRCS "
    'product.</p>\n  <ul class="printables">\n    <li data-gift="4622950721"><a '
    'href="https://www.etsy.com/listing/4622950721" rel="noopener">Typical Year of Snow Print: Aspen</a>. Aspen, '
    "Colorado: a typical year of snow, drawn as 365 strokes, one for each day from October to September.</li>"
)
ICE = (
    '<h2 id="g-ice">Ice Edge by Year print</h2>\n  <p>Art made from U.S. Geological Survey glacier outlines and '
    "elevation data. It shows the edge of the ice as mapped in each year printed on it, not the tide. Not a USGS "
    'product.</p>\n  <ul class="printables">\n    <li data-gift="4622953483"><a '
    'href="https://www.etsy.com/listing/4622953483" rel="noopener">Ice Edge by Year Print: Grinnell Glacier</a>. '
    "Grinnell Glacier, Montana, drawn as the edge of the ice in c. 1850, 1966, 1998, 2005 and 2015: five outlines "
    "from U.S. Geological Survey mapping, one line per year, each labeled with its year, over faint land "
    "contours.</li>"
)
PUGET_SOUND = (
    '<li data-gift="4622961766"><a href="https://www.etsy.com/listing/4622961766" rel="noopener">Above and Below '
    "Print: Puget Sound</a>. Puget Sound, Washington, drawn as 80 stacked profiles of the land and the seafloor: the "
    "Kitsap Peninsula between Hood Canal and the main basin, Bainbridge and Vashon islands, the Tacoma Narrows and "
    "the first peaks of the Olympic Mountains, line by line.</li>"
)
TYPICAL_YEAR = (
    '<h2 id="g-normals">Typical year prints</h2>\n  <p>A year of normal weather in one U.S. town, made to order '
    "from NOAA&#39;s 1991–2020 climate normals. They show the weather, not the tide. Not a forecast and not the "
    'weather of any single year. Not a NOAA product.</p>\n  <ul class="printables">\n    <li '
    'data-gift="4618178774"><a href="https://www.etsy.com/listing/4618178774" rel="noopener">Your Town&#39;s Typical '
    "Year</a>. A year of normal weather in your town, drawn as one picture: 365 thin strokes, one for each day from "
    "January 1 to December 31, each running from that day&#39;s normal low up to its normal high. Under them, a "
    "second row shows each day&#39;s normal precipitation. Made to order from NOAA&#39;s 1991–2020 climate normals "
    "for a weather station near your town.</li>"
)
# Each new section's lines, in list order: by place.
SEA_LEVELS = ["Sea Level Print: New York", "Sea Level Print: San Francisco"]
SEA_TEMPS = [
    "2025 Sea Temperature Print: Cape May",
    "2025 Sea Temperature Print: Lewes",
    "2025 Sea Temperature Print: Myrtle Beach",
    "2025 Sea Temperature Print: Tybee Island",
    "2025 Sea Temperature Print: Wrightsville Beach",
]
LANDS = [
    "In Profile Print: Badwater Basin",
    "In Profile Print: Crater Lake",
    "In Profile Print: Denali",
    "In Profile Print: Grand Teton",
    "In Profile Print: Lake Tahoe",
    "In Profile Print: Mount Hood",
    "In Profile Print: Mount Rainier",
    "In Profile Print: Mount Shasta",
    "In Profile Print: Mount Whitney",
    "In Profile Print: Yosemite Valley",
]
DEPTHS = [
    "Above and Below Print: Crater Lake",
    "Above and Below Print: Lake Tahoe",
    "Above and Below Print: Monterey Bay",
    "Above and Below Print: Puget Sound",
]
RIVER_PROFILES = [
    "River in Profile Print: Colorado River",
    "River in Profile Print: Mississippi River",
    "River in Profile Print: Snake River",
]
WATER_LINES = ["Water Line Print: Great Salt Lake", "Water Line Print: Lake Mead"]
STRIPES = (
    '<h2 id="g-stripes">Temperature Stripes prints</h2>\n  <p>Art made from NOAA weather station data. Each stripe '
    "is one year&#39;s average temperature at one station, as NOAA&#39;s Global Summary of the Year gives it, not "
    "adjusted for changes of site or instrument; a year with no average from NOAA is left without color. They show "
    'the temperature of past years, not the tide. Not a forecast. Not a NOAA product.</p>\n  <ul class="printables">'
    '\n    <li data-gift="4628636714"><a href="https://www.etsy.com/listing/4628636714" rel="noopener">Temperature '
    "Stripes Print: Ann Arbor</a>. Ann Arbor, Michigan, one stripe per year: an instant download of two ZIP files "
    "(navy with gold, and cream), each with seven print-ready PDFs from 8 x 10 to 24 x 36 inches.</li>"
)
STRIPES_TOWNS = ["Ann Arbor", "Bozeman", "Champaign", "Cheyenne", "Fort Collins", "Green Bay", "Knoxville", "Milton"]
SNOWS = [
    "Typical Year of Snow Print: Aspen",
    "Typical Year of Snow Print: Jackson",
    "Typical Year of Snow Print: Lake Tahoe",
    "Typical Year of Snow Print: Park City",
]
# The entries with no year, which the build of January 1, 2028 still lists.
NO_YEAR = (
    "custom", "river", "aurora", "sealevel", "seatemp", "land", "depth", "riverprofile", "waterline", "snow", "ice",
    "stripes", "normals", "printed",
)  # fmt: skip
# The solstice print's sentence: the wording of its live Etsy listing,
# adapted only to join its first two sentences of the second paragraph.
SOLSTICE = (
    "<p>The winter solstice in your city, December 21, 2026: the shortest day of the year, and the first bar on "
    "the page. After it come the 364 days to December 20, 2027, one thin bar for each, from midnight at the top to "
    "midnight at the bottom, so you can watch the light come back through spring to the long days of June and out "
    "again. Made to order as a digital file, for any city in the 50 states, Puerto Rico or the U.S. Virgin Islands; "
    "not interior or northern Alaska, Guam, the Northern Mariana Islands or American Samoa.</p>\n  "
    '<ul class="printables">\n    <li data-gift="4616980007"><a href="https://www.etsy.com/listing/4616980007" '
    'rel="noopener">2026 Winter Solstice Print: The Light Returns</a></li>'
)
SAN_FRANCISCO = (
    '<li data-gift="4617280124"><a href="/stations/9414290/">San Francisco</a>, California: '
    '<a href="https://www.etsy.com/listing/4617280124" rel="noopener">2027 Tide Rings: San Francisco</a></li>'
)
CUSTOM = (
    '<p data-gift="custom">A made-to-order print of the predicted tide at one place on one day, such as a wedding, '
    "a birth or the day you met, with a line of your own words. It is a digital file that you print. Order it in "
    'the <a href="https://www.etsy.com/shop/TideHours" rel="noopener">Tide Hours shop on Etsy</a>.</p>'
)
RINGS = (
    '<li data-gift="4617246732"><a href="/stations/8413320/">Bar Harbor</a>, Maine: '
    '<a href="https://www.etsy.com/listing/4617246732" rel="noopener">2027 Tide Rings: Bar Harbor</a></li>'
)
OGUNQUIT_RINGS = (
    '<li data-gift="4617388180"><a href="/stations/8419317/">Ogunquit</a>, Maine: '
    '<a href="https://www.etsy.com/listing/4617388180" rel="noopener">2027 Tide Rings: Ogunquit</a></li>'
)
# The book line the Guam test list gives (one town).
GU_BOOK = (
    '<li data-gift="B0TESTAAAA"><a href="https://www.amazon.com/dp/B0TESTAAAA?tag=tidehours-20" '
    'rel="sponsored nofollow noopener">2027 Tide Tables: '
    "Apra Harbor</a>, a paperback book of every predicted high and low tide of 2027 at "
    '<a href="/stations/1630000/">Apra Harbor</a>.</li>'
)
MOON = (
    '<li data-gift="4616923752"><a href="https://www.etsy.com/listing/4616923752" rel="noopener">2027 Moon Phase '
    "Poster: Southern Hemisphere</a></li>"
)
# The Ramadan moon calendar (2026-11-29): its line, and the moon section's
# sentence that says whose dates it prints and that they are not an
# announcement.
RAMADAN = (
    '<li data-gift="4628666484"><a href="https://www.etsy.com/listing/4628666484" rel="noopener">2027 Moon Phase '
    "Calendar: Ramadan</a></li>"
)
RAMADAN_TEXT = (
    "The Ramadan calendar shows the moon for the weeks around Ramadan 1448, with the calculated dates of two "
    "published calendars and room to write your own: the start and end of Ramadan depend on the sighting of the "
    "new crescent moon where you live, or on the authority you follow."
)
SHOP_PRIVACY = (
    "The home, About and king tides pages, the tide calendars and posters page, the tide gifts page, the moon calendar "
    "page, and the station pages of towns with a printable calendar, poster or tide rings art print, link to the Tide "
    "Hours shop on Etsy. This site sends "
    "nothing to Etsy. The link takes you to Etsy, where Etsy's own privacy policy applies."
)
BOOKLET_PRIVACY = (
    "Some station pages link to a printed tide table for that station, which Tide Hours publishes and sells on "
    "Amazon. It is an affiliate link: if you buy something after following it, this site earns a commission, and "
    "it costs you nothing extra. As an Amazon Associate I earn from qualifying purchases. The link takes you to "
    "Amazon, where Amazon's own privacy notice applies."
)
# While the tide calendars page names a state's book (0075).
CALENDAR_BOOK_PRIVACY = (
    "Some station pages, and the tide calendars and posters page, link to printed tide tables that Tide Hours "
    "publishes and sells on Amazon. They are affiliate links: if you buy something after following one, this site "
    "earns a commission, and it costs you nothing extra. As an Amazon Associate I earn from qualifying purchases. A "
    "link takes you to Amazon, where Amazon's own privacy notice applies."
)
BOOK_PRIVACY = (
    "The tide gifts page links to printed tide tables that Tide Hours publishes and sells on Amazon. They are "
    "affiliate links: if you buy something after following one, this site earns a commission, and it costs you "
    "nothing extra. As an Amazon Associate I earn from qualifying purchases. A link takes you to Amazon, where "
    "Amazon's own privacy notice applies."
)
# The committed list: each listing id, as marked "LISTED" in the owner's
# product notes, with its kind, title and the day it was marked. The
# sixteen of 2026-11-15 after the Harpers Ferry map are of five new kinds
# and one more river print; the four custom prints after the wedding sign
# are the occasion prints of the same day. The four land prints and the
# three Above and Below prints of 2026-11-16 were marked live that day. The
# town-bound ones of the afternoon of 2026-11-14 have their stations in
# NEW_STATIONS. The tide blanket and cross-stitch pattern listings
# (PAUSED) are paused on Etsy and not listed. The Maine Coast hardcover is
# left out until the owner has checked her author copy.
LIVE = {
    "4614557132": ("custom", "Custom Tide Chart Print", "2026-11-10"),
    "4617340915": ("custom", "Your Year In Tides", "2026-11-14"),
    "4617341518": ("custom", "Beach Wedding Welcome Sign", "2026-11-14"),
    "4618270033": ("custom", "New Home Tide Chart Print", "2026-11-15"),
    "4618271113": ("custom", "New Grandparents Tide Chart Print", "2026-11-15"),
    "4618277948": ("custom", "Beach Vacation Tide Chart Print", "2026-11-15"),
    "4618278782": ("custom", "Adoption Day Tide Chart Print", "2026-11-15"),
    "4616980007": ("daylight", "2026 Winter Solstice Print: The Light Returns", "2026-11-13"),
    "4617410905": ("sun", "2027 Year of Daylight Print: Any City", "2026-11-14"),
    "4617494392": ("sunrise", "2027 Sunrise and Sunset Calendar: Anchorage", "2026-11-14"),
    "4617485993": ("sunrise", "2027 Sunrise and Sunset Calendar: Seattle", "2026-11-14"),
    "4617246732": ("rings", "2027 Tide Rings: Bar Harbor", "2026-11-14"),
    "4617240419": ("rings", "2027 Tide Rings: Monterey", "2026-11-14"),
    "4617280124": ("rings", "2027 Tide Rings: San Francisco", "2026-11-14"),
    "4617279303": ("rings", "2027 Tide Rings: Half Moon Bay", "2026-11-14"),
    "4617388180": ("rings", "2027 Tide Rings: Ogunquit", "2026-11-14"),
    "4617381055": ("rings", "2027 Tide Rings: Cape May", "2026-11-14"),
    "4617393736": ("rings", "2027 Tide Rings: Myrtle Beach", "2026-11-14"),
    "4617387277": ("rings", "2027 Tide Rings: Tybee Island", "2026-11-14"),
    "4617389139": ("rings", "2027 Tide Rings: Newport", "2026-11-14"),
    "4617391319": ("rings", "2027 Tide Rings: Long Beach", "2026-11-14"),
    "4628020559": ("sets", "2027 Year of Tides Poster Set: Maine and Cape Cod", "2026-11-28"),
    "4628021007": ("sets", "2027 Year of Tides Poster Set: San Francisco Coast", "2026-11-28"),
    "4628032128": ("sets", "2027 Year of Tides Poster Set: California Coast", "2026-11-28"),
    "4628032394": ("sets", "2027 Year of Tides Poster Set: Big Tides", "2026-11-28"),
    "4616888829": ("moon", "2027 Moon Phase Poster: US Time Zones", "2026-11-13"),
    "4616911593": ("moon", "2027 Moon Phase Calendar: US Time Zones", "2026-11-13"),
    "4616923752": ("moon", "2027 Moon Phase Poster: Southern Hemisphere", "2026-11-13"),
    "4628375641": ("moon", "2027 Moon Phase Poster: Full Moon Names", "2026-11-29"),
    "4628376323": ("moon", "2027 Moon Phase Calendar: Desk Cards", "2026-11-29"),
    "4628387650": ("moon", "2027 Moon Phase Calendar: Planner Inserts", "2026-11-29"),
    "4628649572": ("moon", "2027 Moon Phase Calendar: Gardening by the Moon", "2026-11-29"),
    "4628666484": ("moon", "2027 Moon Phase Calendar: Ramadan", "2026-11-29"),
    "4617489617": ("sky", "2027 Night Sky Print: New York", "2026-11-14"),
    "4617500424": ("sky", "2027 Night Sky Print: Seattle", "2026-11-14"),
    "4628622597": ("sky", "2027 Sky Almanac: Eastern Time", "2026-11-29"),
    "4628623251": ("sky", "2027 Sky Almanac: Central Time", "2026-11-29"),
    "4628623955": ("sky", "2027 Sky Almanac: Mountain Time", "2026-11-29"),
    "4628624587": ("sky", "2027 Sky Almanac: Pacific Time", "2026-11-29"),
    "4617481843": ("river", "Water Year 2026 Print: Yellowstone River", "2026-11-14"),
    "4617492188": ("river", "Water Year 2026 Print: Russian River", "2026-11-14"),
    "4617493412": ("river", "Water Year 2026 Print: Mississippi River", "2026-11-14"),
    "4617545168": ("river", "Water Year 2026 Print: Potomac River", "2026-11-14"),
    "4617536713": ("river", "Water Year 2026 Print: Delaware River", "2026-11-14"),
    "4617547222": ("river", "Water Year 2026 Print: Merrimack River", "2026-11-14"),
    "4617564366": ("river", "Water Year 2026 Print: American River", "2026-11-14"),
    "4617556217": ("river", "Water Year 2026 Print: Sacramento River", "2026-11-14"),
    "4617567212": ("river", "Water Year 2026 Print: American and Sacramento", "2026-11-14"),
    "4617572373": ("river", "Water Year 2026 Print: American and Sacramento Map", "2026-11-14"),
    "4617637616": ("river", "Water Year 2026 Print: Arkansas and Little Arkansas Map", "2026-11-14"),
    "4617656280": ("river", "Water Year 2026 Print: Potomac and Shenandoah Map", "2026-11-15"),
    "4618073834": ("aurora", "Northern Lights Print: Geomagnetic Storm Days Nov 2025 to Oct 2026", "2026-11-15"),
    "4618068249": ("river", "Water Year 2026 Print: Two Rivers at Sacramento", "2026-11-15"),
    "4618070585": ("sealevel", "Sea Level Print: New York", "2026-11-15"),
    "4618080886": ("sealevel", "Sea Level Print: San Francisco", "2026-11-15"),
    "4618086106": ("seatemp", "2025 Sea Temperature Print: Cape May", "2026-11-15"),
    "4618083537": ("seatemp", "2025 Sea Temperature Print: Lewes", "2026-11-15"),
    "4618088560": ("seatemp", "2025 Sea Temperature Print: Myrtle Beach", "2026-11-15"),
    "4618088223": ("seatemp", "2025 Sea Temperature Print: Tybee Island", "2026-11-15"),
    "4618085735": ("seatemp", "2025 Sea Temperature Print: Wrightsville Beach", "2026-11-15"),
    "4618189896": ("land", "In Profile Print: Crater Lake", "2026-11-15"),
    "4618192599": ("land", "In Profile Print: Grand Teton", "2026-11-15"),
    "4618179625": ("land", "In Profile Print: Lake Tahoe", "2026-11-15"),
    "4618188565": ("land", "In Profile Print: Mount Hood", "2026-11-15"),
    "4618192886": ("land", "In Profile Print: Mount Rainier", "2026-11-15"),
    "4618197440": ("land", "In Profile Print: Mount Shasta", "2026-11-15"),
    "4618905514": ("land", "In Profile Print: Badwater Basin", "2026-11-16"),
    "4618898243": ("land", "In Profile Print: Denali", "2026-11-16"),
    "4618904046": ("land", "In Profile Print: Mount Whitney", "2026-11-16"),
    "4618902572": ("land", "In Profile Print: Yosemite Valley", "2026-11-16"),
    "4618908156": ("depth", "Above and Below Print: Crater Lake", "2026-11-16"),
    "4618909654": ("depth", "Above and Below Print: Lake Tahoe", "2026-11-16"),
    "4618902435": ("depth", "Above and Below Print: Monterey Bay", "2026-11-16"),
    "4622961766": ("depth", "Above and Below Print: Puget Sound", "2026-11-21"),
    "4622968452": ("riverprofile", "River in Profile Print: Colorado River", "2026-11-21"),
    "4622960293": ("riverprofile", "River in Profile Print: Mississippi River", "2026-11-21"),
    "4622960705": ("riverprofile", "River in Profile Print: Snake River", "2026-11-21"),
    "4622968904": ("waterline", "Water Line Print: Great Salt Lake", "2026-11-21"),
    "4622970236": ("waterline", "Water Line Print: Lake Mead", "2026-11-21"),
    "4622950721": ("snow", "Typical Year of Snow Print: Aspen", "2026-11-21"),
    "4622959306": ("snow", "Typical Year of Snow Print: Jackson", "2026-11-21"),
    "4622949353": ("snow", "Typical Year of Snow Print: Lake Tahoe", "2026-11-21"),
    "4622958854": ("snow", "Typical Year of Snow Print: Park City", "2026-11-21"),
    "4622953483": ("ice", "Ice Edge by Year Print: Grinnell Glacier", "2026-11-21"),
    "4628636714": ("stripes", "Temperature Stripes Print: Ann Arbor", "2026-11-29"),
    "4628629499": ("stripes", "Temperature Stripes Print: Bozeman", "2026-11-29"),
    "4628638016": ("stripes", "Temperature Stripes Print: Champaign", "2026-11-29"),
    "4628639036": ("stripes", "Temperature Stripes Print: Cheyenne", "2026-11-29"),
    "4628638470": ("stripes", "Temperature Stripes Print: Fort Collins", "2026-11-29"),
    "4628627193": ("stripes", "Temperature Stripes Print: Green Bay", "2026-11-29"),
    "4628626047": ("stripes", "Temperature Stripes Print: Knoxville", "2026-11-29"),
    "4628635498": ("stripes", "Temperature Stripes Print: Milton", "2026-11-29"),
    "4618178774": ("normals", "Your Town's Typical Year", "2026-11-15"),
    "4623311905": ("printed", "Tide Poster 2027: San Francisco", "2026-11-22"),
    "4623316311": ("printed", "Above and Below Poster: Lake Tahoe", "2026-11-22"),
    "4628635091": ("printed", "Above and Below Poster: Crater Lake", "2026-11-29"),
    "4628655287": ("printed", "Above and Below Poster: Crystal Lake", "2026-11-29"),
    "4628668596": ("printed", "Above and Below Poster: Glen Lake", "2026-11-29"),
    "4628661618": ("printed", "Above and Below Poster: Higgins Lake", "2026-11-29"),
    "4628648155": ("printed", "Above and Below Poster: Lake Huron", "2026-11-29"),
    "4628651026": ("printed", "Above and Below Poster: Lake Michigan", "2026-11-29"),
    "4628654922": ("printed", "Above and Below Poster: Lake Superior", "2026-11-29"),
    "4623317837": ("printed", "In Profile Poster: Denali", "2026-11-22"),
    "4623323737": ("printed", "Moon Phase Calendar 2027 Poster: US Time Zones", "2026-11-22"),
    "4627403342": ("printed", "Moon Phase Calendar 2027 Poster: Spiral", "2026-11-28"),
    "4628633328": ("printed", "Moon Phase Wall Calendar 2027: US Time Zones", "2026-11-29"),
    "4632353130": ("printed", "Moon Phase Calendar 2027 Framed Poster: Spiral", "2026-12-04"),
    "4632373313": ("printed", "Moon Phase Calendar 2027 Canvas: Spiral", "2026-12-04"),
    "4632379653": ("printed", "Moon Phase Calendar 2027 Blanket: Spiral", "2026-12-04"),
    "4632382751": ("printed", "Moon Phase Calendar 2027 Puzzle: Spiral", "2026-12-04"),
}
NEW_STATIONS = {
    "4617388180": "8419317", "4617381055": "8536110", "4617393736": "8661070", "4617387277": "8670870",
    "4617389139": "9435380", "4617391319": "9440581",
}  # fmt: skip
PAUSED = (
    "4616975320", "4616976698", "4617422176", "4617423848", "4617425020", "4617426192",
    "4617334117", "4617336719", "4617392939", "4617403654", "4617440352",
)  # fmt: skip
# A Guam list for the small builds: one of each kind.
GU = "1630000"  # Apra Harbor
GU_OTHER = "1631428"
TEST_GIFTS: list[dict[str, Any]] = [
    {"kind": "rings", "listing": "1234567892", "year": 2027, "title": "2027 Tide Rings: Apra Harbor",
     "station": GU, "live": "2026-11-14"},
    {"kind": "blanket", "listing": "1234567893", "year": 2027, "title": "2027 Tide Blanket Pattern: Apra Harbor",
     "station": GU_OTHER, "live": "2026-11-14"},
    {"kind": "moon", "listing": "1234567894", "year": 2027, "title": "2027 Moon Phase Poster: Guam", "live": "2026-11-14"},
    {"kind": "book", "asin": "B0TESTAAAA", "year": 2027, "title": "2027 Tide Tables: Apra Harbor",
     "format": "paperback", "towns": [["Apra Harbor", GU]], "live": "2026-11-14"},
    {"kind": "daylight", "listing": "1234567895", "year": 2026, "title": "2026 Winter Solstice Print: The Light Returns",
     "live": "2026-11-13", "until": "2026-12-22"},
    {"kind": "custom", "listing": "1234567896", "title": "Your Guam Print",
     "about": "A print of the tide at Apra Harbor, made for you.", "live": "2026-11-14"},
    {"kind": "stitch", "listing": "1234567897", "year": 2027, "title": "2027 Tide Rings Cross Stitch Pattern: Apra Harbor",
     "station": GU, "about": "A counted cross-stitch pattern of the 2027 tide year at Apra Harbor.", "live": "2026-11-14"},
    {"kind": "sun", "listing": "1234567898", "year": 2027, "title": "2027 Year of Daylight Print: Any City",
     "about": "Every day of 2027 in your city, drawn as light, made to order.", "live": "2026-11-14"},
    {"kind": "sunrise", "listing": "1234567899", "year": 2027, "title": "2027 Sunrise and Sunset Calendar: Hagatna",
     "about": "A printable 2027 sunrise and sunset calendar for Hagatna, Guam.", "live": "2026-11-14"},
    {"kind": "sky", "listing": "1234567880", "year": 2027, "title": "2027 Night Sky Print: Hagatna",
     "about": "The night sky of 2027 over Hagatna, Guam, on one sheet.", "live": "2026-11-14"},
    {"kind": "river", "listing": "1234567881", "title": "Water Year 2026 Print: Talofofo River",
     "about": "A whole year of the Talofofo River, drawn as one river running down the page.", "live": "2026-11-14"},
    {"kind": "aurora", "listing": "1234567882",
     "title": "Northern Lights Print: Geomagnetic Storm Days Nov 2025 to Oct 2026",
     "about": "A year of geomagnetic storms on one sheet, drawn as one spoke of a ring for each day.",
     "live": "2026-11-15"},
    {"kind": "sealevel", "listing": "1234567883", "title": "Sea Level Print: Apra Harbor",
     "about": "The whole record of monthly mean sea level at Apra Harbor, drawn as one picture.", "live": "2026-11-15"},
    {"kind": "seatemp", "listing": "1234567884", "title": "2025 Sea Temperature Print: Apra Harbor",
     "about": "All of 2025 in the water at Apra Harbor, Guam, drawn as one ring.", "live": "2026-11-15"},
    {"kind": "land", "listing": "1234567885", "title": "In Profile Print: Mount Lamlam",
     "about": "Mount Lamlam, Guam, drawn as 80 stacked elevation profiles.", "live": "2026-11-15"},
    {"kind": "normals", "listing": "1234567886", "title": "Your Town's Typical Year",
     "about": "A year of normal weather in your town, drawn as one picture.", "live": "2026-11-15"},
    {"kind": "depth", "listing": "1234567887", "title": "Above and Below Print: Apra Harbor",
     "about": "Apra Harbor, Guam, drawn as 80 stacked profiles of the land and the seafloor.", "live": "2026-11-16"},
    {"kind": "riverprofile", "listing": "1234567870", "title": "River in Profile Print: Talofofo River",
     "about": "The Talofofo River, drawn as one elevation profile.", "live": "2026-11-21"},
    {"kind": "waterline", "listing": "1234567871", "title": "Water Line Print: Fena Lake",
     "about": "Fena Lake, Guam, drawn as one water line, month by month.", "live": "2026-11-21"},
    {"kind": "snow", "listing": "1234567872", "title": "Typical Year of Snow Print: Mount Lamlam",
     "about": "Mount Lamlam, Guam: a typical year of snow, drawn as 365 strokes.", "live": "2026-11-21"},
    {"kind": "ice", "listing": "1234567873", "title": "Ice Edge by Year Print: Apra Glacier",
     "about": "Apra Glacier, Guam, drawn as the edge of the ice in five years.", "live": "2026-11-21"},
]  # fmt: skip
ETSY_OR_AMAZON = re.compile(r'<a\b[^>]*href="(https?://[^"]*(?:etsy|amazon)\.[^"]*)"', re.I)
H2 = re.compile(r"<h2 id=\"g-[^\"]*\">(.*?)</h2>")


def write_list(path: Path, entries: Any) -> Path:
    path.write_text(json.dumps({"gifts": entries}), encoding="utf-8")
    return path


def build(out: Path, *extra: str, now: str = NOW, states: str = "GU") -> Path:
    assert cli.main(["--out", str(out), "--now", now, "--states", states, *extra]) == 0
    return out


def read(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8")


def pages(root: Path) -> list[Path]:
    return sorted(root.rglob("*.html"))


@functools.cache
def the_catalog() -> catalog.Catalog:
    return catalog.load()


@pytest.fixture(scope="module")
def check_site() -> Any:
    path = Path(__file__).resolve().parent.parent / "scripts" / "check_site.py"
    spec = importlib.util.spec_from_file_location("check_site_for_gifts", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def lists(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    d = tmp_path_factory.mktemp("gift-lists")
    (d / "no-calendars.json").write_text('{"calendars": {}}', encoding="utf-8")
    (d / "no-posters.json").write_text('{"posters": {}}', encoding="utf-8")
    return {
        "test": write_list(d / "test.json", TEST_GIFTS),
        "none": write_list(d / "none.json", []),
        "no calendars": d / "no-calendars.json",
        "no posters": d / "no-posters.json",
    }


@pytest.fixture(scope="module")
def published(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Every committed list, in the states of their stations, with the
    print shop on: how the site is published."""
    return build(
        tmp_path_factory.mktemp("published"), "--print-shop-url", SHOP, "--gifts", str(COMMITTED), states=STATES
    )


@pytest.fixture(scope="module")
def guam(tmp_path_factory: pytest.TempPathFactory, lists: dict[str, Path]) -> Path:
    """The Guam test list, no calendars or posters, the shop on."""
    return build(
        tmp_path_factory.mktemp("guam"),
        "--print-shop-url", SHOP, "--gifts", str(lists["test"]),
        "--calendars", str(lists["no calendars"]), "--posters", str(lists["no posters"]),
    )  # fmt: skip


def problems(
    check: Any,
    root: Path,
    *,
    shop: str = "",
    gifts_file: Path = COMMITTED,
    tag: str = "",
    calendars_file: Path | None = None,
    posters_file: Path | None = None,
) -> list[str]:
    """check_site's rules that the gifts page touches, on a partial build."""
    cat, html = the_catalog(), pages(root)
    cal, undated = check.calendar_pages(root, calendars.load(calendars_file))
    pos, more = check.poster_pages(root, posters.load(posters_file))
    book, most = check.booklet_pages(root, booklets.load())
    ring, unring = check.rings_pages(root, rings.load(gifts_file))
    listing, last = check.gift_listing(root, cat, gifts.load(gifts_file), shop, cal, pos)
    out: list[str] = [*undated, *more, *most, *unring, *last]
    out += check.check_gifts(root, html, listing)
    out += check.check_print_shop(root, html, shop, cal, pos, gifts.has_etsy(listing), None, ring)
    # The tide calendars page's state book sentences (docs/DECISIONS.md 0075).
    due, undue = check.state_book_sections(root, cat, booklets.load_states(), cal, pos)
    out += undue
    out += check.check_affiliate(root, html, tag, book, gifts.has_books(listing), due)
    page_name = printables.page_name(printables.kind(bool(cal), bool(pos))) if due else None
    out += check._check_book_notice(root, book, gifts.has_books(listing), page_name)
    out += check.check_printables(root, html, cat, cal, pos)
    if (root / PAGE).is_file():
        out += check.check_page(root, root / PAGE)
    return list(out)


# The committed list


def test_the_committed_list_is_exactly_the_listings_marked_live() -> None:
    listed = gifts.load(COMMITTED)
    assert {g.ref: (g.kind, g.title, g.live.isoformat()) for g in listed} == LIVE
    by_ref = {g.ref: g for g in listed}
    assert all(g.year == 2027 for g in listed if g.kind not in ("daylight", *NO_YEAR))
    # A river print's water year is over before it is sold: no year ends it.
    # Nor does one end a print of a record already made, or the made-to-order
    # typical year print.
    assert all(g.year is None and g.station is None and g.about for g in listed if g.kind in NO_YEAR)
    assert {kind: sum(g.kind == kind for g in listed) for kind in NO_YEAR} == {
        "custom": 7, "river": 13, "aurora": 1, "sealevel": 2, "seatemp": 5, "land": 10, "depth": 4,
        "riverprofile": 3, "waterline": 2, "snow": 4, "ice": 1, "stripes": 8, "normals": 1, "printed": 17,
    }  # fmt: skip
    assert all(g.station is None and g.about for g in listed if g.kind in ("sunrise", "sky"))
    assert all(g.year is None and g.station is None and g.about for g in listed if g.kind == "custom")
    assert by_ref["4617246732"].station == "8413320" and by_ref["4617240419"].station == "9413450"
    assert by_ref["4617280124"].station == "9414290" and by_ref["4617279303"].station == "9414131"
    # No tide blanket or cross-stitch pattern: those listings are paused.
    assert not {g.kind for g in listed} & {"blanket", "stitch"} and not set(PAUSED) & set(by_ref)
    assert {ref: by_ref[ref].station for ref in NEW_STATIONS} == NEW_STATIONS
    sun = by_ref["4617410905"]
    assert sun.year == 2027 and sun.station is None and sun.about.startswith("Every day of 2027 in your city")
    solstice = by_ref["4616980007"]
    assert (solstice.year, solstice.until) == (2026, dt.date(2026, 12, 22)) and solstice.station is None
    assert all(g.until is None for g in listed if g.kind != "daylight" and g.ref not in PRINTED_2027)
    # The printed 2027 tide poster and moon calendar leave when 2027 is over.
    assert all(by_ref[ref].until == dt.date(2028, 1, 1) for ref in PRINTED_2027)
    # No book until the owner has checked her author copy.
    assert not [g for g in listed if g.kind == "book"]
    # None of them is a calendar or poster the station pages already link to.
    elsewhere = {c.listing for c in calendars.load().values()} | {p.listing for p in posters.load().values()}
    assert not set(LIVE) & elsewhere


def test_each_town_is_under_one_station_in_every_list() -> None:
    """A town's calendar, poster, tide rings, blanket and pattern are all
    listed under the same station, so its station page and every line that
    names it are one place."""
    town_of: dict[str, set[str]] = {}
    for sid, c in calendars.load().items():
        town_of.setdefault(c.title.split(": ", 1)[1], set()).add(sid)
    for sid, p in posters.load().items():
        town_of.setdefault(p.title.split(": ", 1)[1], set()).add(sid)
    for g in gifts.load(COMMITTED):
        if g.station is not None:
            town_of.setdefault(g.title.split(": ", 1)[1], set()).add(g.station)
    assert {town: ids for town, ids in town_of.items() if len(ids) > 1} == {}
    assert the_catalog().station("9414290") is not None and "9414290" not in calendars.load()


def without(entry: dict[str, Any], key: str) -> dict[str, Any]:
    return {k: v for k, v in entry.items() if k != key}


RINGS_ENTRY = TEST_GIFTS[0]
BAD = {
    "no live date": [without(RINGS_ENTRY, "live")],
    "live is empty": [{**RINGS_ENTRY, "live": ""}],
    "live is a draft": [{**RINGS_ENTRY, "live": "draft"}],
    "live is a word": [{**RINGS_ENTRY, "live": "LISTED"}],
    "live is not a date": [{**RINGS_ENTRY, "live": "2026-13-40"}],
    "live is true": [{**RINGS_ENTRY, "live": True}],
    "a slug": [{**RINGS_ENTRY, "listing": "1234567892/tide-rings"}],
    "a whole address": [{**RINGS_ENTRY, "listing": "https://www.etsy.com/listing/1234567892"}],
    "a claim": [{**RINGS_ENTRY, "title": "2027 Tide Rings: Best Apra"}],
    "a price": [{**RINGS_ENTRY, "title": "2027 Tide Rings: Apra $10"}],
    "another year": [{**RINGS_ENTRY, "title": "2028 Tide Rings: Apra Harbor"}],
    "unknown kind": [{**RINGS_ENTRY, "kind": "mug"}],
    "extra key": [{**RINGS_ENTRY, "price": 10}],
    "no station": [without(RINGS_ENTRY, "station")],
    "unknown station": [{**RINGS_ENTRY, "station": "9999999"}],
    "listed twice": [RINGS_ENTRY, {**TEST_GIFTS[1], "listing": RINGS_ENTRY["listing"]}],
    "a calendar's listing": [{**RINGS_ENTRY, "listing": "4614956632"}],
    "a bad ASIN": [{**TEST_GIFTS[3], "asin": "B0testaaaa"}],
    "a bad format": [{**TEST_GIFTS[3], "format": "ebook"}],
    "no towns": [{**TEST_GIFTS[3], "towns": []}],
    "a town twice": [{**TEST_GIFTS[3], "towns": [["Apra Harbor", GU], ["Apra", GU]]}],
    "until is not a date": [{**TEST_GIFTS[4], "until": "after the solstice"}],
    "until is a time": [{**TEST_GIFTS[4], "until": "2026-12-22T08:00"}],
    "until before live": [{**TEST_GIFTS[4], "until": "2026-11-01"}],
    "a solstice print without until": [without(TEST_GIFTS[4], "until")],
    "two solstice prints": [TEST_GIFTS[4], {**TEST_GIFTS[4], "listing": "1234567896"}],
    "a solstice print's other title": [{**TEST_GIFTS[4], "title": "2026 Winter Solstice Print: Best Gift"}],
    "a custom print with a year": [{**TEST_GIFTS[5], "year": 2027}],
    "a custom print without about": [without(TEST_GIFTS[5], "about")],
    "a custom print not marked live": [without(TEST_GIFTS[5], "live")],
    "about with a price": [{**TEST_GIFTS[5], "about": "A print of the tide at your place, only $22 today."}],
    "about with a claim": [{**TEST_GIFTS[5], "about": "The best print of the tide at your place on your day."}],
    "about with a claim beside a first home": [
        {**TEST_GIFTS[5], "about": "The first print of the tide at your first home, on your own day."}
    ],
    "about with markup": [{**TEST_GIFTS[5], "about": "A print of the <b>tide</b> at your place on your day."}],
    "about that is not a sentence": [{**TEST_GIFTS[5], "about": "tide"}],
    "a custom title with a claim": [{**TEST_GIFTS[5], "title": "Best Tide Print"}],
    "a pattern without a station": [without(TEST_GIFTS[6], "station")],
    "a pattern without about": [without(TEST_GIFTS[6], "about")],
    "a pattern's other title": [{**TEST_GIFTS[6], "title": "2027 Tide Stitch: Apra Harbor"}],
    "a daylight print without about": [without(TEST_GIFTS[7], "about")],
    "a daylight print without a year": [without(TEST_GIFTS[7], "year")],
    "a daylight print with a station": [{**TEST_GIFTS[7], "station": GU}],
    "a daylight print's other title": [{**TEST_GIFTS[7], "title": "2027 Sun Print: Any City"}],
    "a daylight print not marked live": [without(TEST_GIFTS[7], "live")],
    "a sunrise calendar without about": [without(TEST_GIFTS[8], "about")],
    "a sunrise calendar without a year": [without(TEST_GIFTS[8], "year")],
    "a sunrise calendar with a station": [{**TEST_GIFTS[8], "station": GU}],
    "a sunrise calendar's other title": [{**TEST_GIFTS[8], "title": "2027 Sun Calendar: Hagatna"}],
    "a sky print without about": [without(TEST_GIFTS[9], "about")],
    "a sky print's other year": [{**TEST_GIFTS[9], "title": "2028 Night Sky Print: Hagatna"}],
    "a sky print with a claim": [{**TEST_GIFTS[9], "about": "The best night sky of 2027 over Hagatna, Guam."}],
    "a river print with a year": [{**TEST_GIFTS[10], "year": 2026}],
    "a river print without about": [without(TEST_GIFTS[10], "about")],
    "a river print with a station": [{**TEST_GIFTS[10], "station": GU}],
    "a river print's other title": [{**TEST_GIFTS[10], "title": "2026 River Print: Talofofo River"}],
    "a river print not marked live": [without(TEST_GIFTS[10], "live")],
    "a northern lights print with a year": [{**TEST_GIFTS[11], "year": 2026}],
    "a northern lights print without about": [without(TEST_GIFTS[11], "about")],
    "a northern lights print's other title": [{**TEST_GIFTS[11], "title": "Northern Lights Print: Aurora Tonight"}],
    "a northern lights print not marked live": [without(TEST_GIFTS[11], "live")],
    "a sea level print with a station": [{**TEST_GIFTS[12], "station": GU}],
    "a sea level print without about": [without(TEST_GIFTS[12], "about")],
    "a sea level print's other title": [{**TEST_GIFTS[12], "title": "Sea Rise Print: Apra Harbor"}],
    "a sea temperature print with a year": [{**TEST_GIFTS[13], "year": 2025}],
    "a sea temperature print without about": [without(TEST_GIFTS[13], "about")],
    "a sea temperature print's other title": [{**TEST_GIFTS[13], "title": "Sea Temperature Print: Apra Harbor"}],
    "a sea temperature print with a claim": [{**TEST_GIFTS[13], "about": "The best year in the water at Apra Harbor."}],
    "a land print with a station": [{**TEST_GIFTS[14], "station": GU}],
    "a land print without about": [without(TEST_GIFTS[14], "about")],
    "a land print's other title": [{**TEST_GIFTS[14], "title": "Ridgeline Print: Mount Lamlam"}],
    "a land print not marked live": [without(TEST_GIFTS[14], "live")],
    "a typical year print with a year": [{**TEST_GIFTS[15], "year": 2027}],
    "a typical year print without about": [without(TEST_GIFTS[15], "about")],
    "a typical year print with a price": [{**TEST_GIFTS[15], "title": "Your Town's Typical Year $16"}],
    "an Above and Below print with a year": [{**TEST_GIFTS[16], "year": 2026}],
    "an Above and Below print with a station": [{**TEST_GIFTS[16], "station": GU}],
    "an Above and Below print without about": [without(TEST_GIFTS[16], "about")],
    "an Above and Below print's other title": [{**TEST_GIFTS[16], "title": "In Depth Print: Apra Harbor"}],
    "an Above and Below print not marked live": [without(TEST_GIFTS[16], "live")],
}


@pytest.mark.parametrize("entries", BAD.values(), ids=BAD.keys())
def test_an_entry_not_marked_live_or_not_a_listing_stops_the_build(tmp_path: Path, entries: Any) -> None:
    path = write_list(tmp_path / "gifts.json", entries)
    with pytest.raises((SystemExit, ValueError)):
        cli.main(["--out", str(tmp_path / "x"), "--now", NOW, "--states", "GU", "--gifts", str(path)])
    assert not (tmp_path / "x" / PAGE).exists()


# The page as published


def test_the_published_page_word_for_word(published: Path, check_site: Any) -> None:
    text = read(published, PAGE)
    assert f"<title>{TITLE}</title>" in text
    assert f'<meta name="description" content="{DESCRIPTION}">' in text
    main = text[text.find("<main") : text.find("</main>")]
    assert f"<h1>{HEADING}</h1>" in main
    assert '<p class="lead">' + INTRO + "</p>" in main
    assert "<p>" + HOW.replace("'", "&#39;") + "</p>" in main
    assert H2.findall(main) == SECTIONS
    for line in (
        CUSTOM, SOLSTICE, RINGS, SAN_FRANCISCO, MOON, YEAR_IN_TIDES, WEDDING_SIGN, NEW_HOME, NEW_GRANDPARENTS,
        BEACH_VACATION, ADOPTION_DAY, ANY_CITY, OGUNQUIT_RINGS, SUNRISE, SKY, RIVER, TWO_RIVERS, AURORA, SEA_LEVEL,
        SEA_TEMP, LAND, ABOVE_AND_BELOW, TYPICAL_YEAR, RIVER_PROFILE, WATER_LINE, SNOW, ICE, STRIPES, PUGET_SOUND,
        PRINTED, RAMADAN, RAMADAN_TEXT,
    ):  # fmt: skip
        assert line in main
    # The land and data prints line comes right after the second paragraph.
    assert "<p>" + HOW.replace("'", "&#39;") + "</p>\n" + FAMILIES + "\n" in main
    # Each kind's lines in list order: the rivers', then the new kinds' by place.
    titles = re.findall(r'rel="noopener">([^<]*)</a>', main)
    for prefix, want_titles in (
        ("Water Year", RIVERS), ("Sea Level Print", SEA_LEVELS), ("2025 Sea Temperature", SEA_TEMPS),
        ("In Profile Print", LANDS), ("Above and Below Print", DEPTHS), ("River in Profile", RIVER_PROFILES),
        ("Water Line Print", WATER_LINES), ("Typical Year of Snow", SNOWS),
        ("Temperature Stripes", [f"Temperature Stripes Print: {town}" for town in STRIPES_TOWNS]),
        ("2027 Sky Almanac", [f"2027 Sky Almanac: {zone} Time" for zone in ("Eastern", "Central", "Mountain", "Pacific")]),
    ):  # fmt: skip
        assert [t for t in titles if t.startswith(prefix)] == want_titles
    custom = main[main.find('id="g-custom"') : main.find('id="g-printed"')]
    assert re.findall(r'listing/\d+" rel="noopener">([^<]*)</a>', custom) == CUSTOMS
    # Every calendar and poster the station pages show, and every live gift,
    # once each: 40 + 8 + 110 listings and the shop.
    hrefs = ETSY_OR_AMAZON.findall(main)
    want = {c.url for c in calendars.load().values()} | {p.url for p in posters.load().values()}
    want |= {g.url for g in gifts.load(COMMITTED)} | {SHOP}
    assert sorted(hrefs) == sorted(want) and len(hrefs) == 40 + 8 + 110 + 1
    # Within a kind, by town.
    section = main[main.find('id="g-calendars"') : main.find('id="g-moon"')]
    towns = re.findall(r'<a href="/stations/\d+/">([^<]*)</a>', section)
    assert towns == sorted(towns, key=str.lower) and len(towns) == 40
    assert problems(check_site, published, shop=SHOP) == []


def test_no_page_links_to_a_paused_pattern_listing(published: Path) -> None:
    """The tide blanket and cross-stitch pattern listings are paused on
    Etsy: no file of the published build names one, and the page has no
    pattern section or pattern words in its description. The printed moon
    spiral throw blanket (0074) is not a pattern, so only the patterns'
    own words are refused, not the word "blanket"."""
    for f in published.rglob("*"):
        if f.is_file() and f.suffix in {".html", ".xml", ".txt", ".json"}:
            text = f.read_text(encoding="utf-8")
            assert not [ref for ref in PAUSED if ref in text], f
    page = read(published, PAGE)
    assert 'id="g-blanket"' not in page and 'id="g-stitch"' not in page
    lower = page.lower()
    assert "tide blanket" not in lower and "blanket pattern" not in lower and "cross-stitch" not in lower


# The standing wording rules (as tests/test_king_prints.py, with "surface" a
# lake's, not a sport), and, for the land
# and data prints (0059), no claim about climate, drought or a glacier's
# loss: the words say what each print shows.
BANNED = re.compile(
    r"\b(fish\w*|boat\w*|surf(?!ace)\w*|clam\w*|tide[ -]?pool\w*|swim\w*|div(e|es|ed|ing)|snorkel\w*|kayak\w*|"
    r"hurry|now|today only|last chance|limited|soon|don't miss|act fast|sale|deals?|free|best|top|only|"
    r"cheap\w*|rated|official|safe\w*|danger\w*|no tracking|climate|drought\w*|shrink\w*|retreat\w*|"
    r"melt\w*|vanish\w*|disappear\w*|warming|declin\w*|crisis|record low)\b|[$%★!]",
    re.I,
)


def test_the_land_and_data_prints_words_break_no_wording_rule() -> None:
    copy = json.loads(gifts.COPY.read_text(encoding="utf-8"))
    words = [copy["families"], *(str(v) for k in gifts.FAMILIES for v in copy["sections"][k].values())]
    words += [f"{g.title}. {g.about}" for g in gifts.load(COMMITTED) if g.kind in gifts.FAMILIES]
    assert len(words) == 1 + 7 * 4 + 24 + 8
    for text in words:
        assert BANNED.search(text) is None, (BANNED.search(text), text)
    for bad in ("Lake Mead in a drought", "the glacier's retreat", "Buy now", "no tracking", "swimming", "surfing"):
        assert BANNED.search(f"{copy['families']} {bad}") is not None, bad


def test_the_page_names_no_price_sale_or_rating_and_has_no_product_markup(published: Path) -> None:
    text = read(published, PAGE)
    main = text[text.find("<main") : text.find("</main>")]
    words = re.sub(r"<[^>]+>", " ", main)
    assert not re.search(r"[$%★]|\b(sale|discount|off|best|cheap|deal|rated|review)\b", words, re.I)
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
        assert "Product" not in block and "Offer" not in block and "etsy" not in block.lower()
        assert "amazon" not in block.lower() and "Review" not in block and "Rating" not in block
    assert "data-ga" not in main and "?" not in "".join(ETSY_OR_AMAZON.findall(main))


def test_every_english_footer_links_to_the_page_and_the_spanish_does_not(published: Path) -> None:
    for f in pages(published):
        text = f.read_text(encoding="utf-8")
        want = 1 if '<html lang="en">' in text else 0
        assert text.count('href="/tide-gifts/"') == want, f
    assert FOOTER in read(published, "index.html")
    assert FOOTER in read(published, "stations/8413320/index.html")
    assert FOOTER not in read(published, "es/king-tides/index.html")


def test_the_page_is_in_the_sitemap_and_llms_txt(published: Path) -> None:
    assert "<loc>https://tidehours.com/tide-gifts/</loc>" in read(published, "sitemap.xml")
    assert '"/tide-gifts/"' in read(published, "lastmod.json")
    # llms.txt lists the page (docs/DECISIONS.md 0046) and still never names Etsy or Amazon.
    llms_txt = read(published, "llms.txt")
    assert (
        "- [Tide chart gifts and tide art prints](https://tidehours.com/tide-gifts/): "
        "every Tide Hours product, by kind and by town\n"
    ) in llms_txt
    assert "etsy" not in llms_txt.lower() and "amazon" not in llms_txt.lower()


def test_privacy_and_terms_name_the_page(published: Path) -> None:
    privacy = read(published, "privacy/index.html").replace("&#39;", "'")
    assert f'<h2 id="shop">Shop links</h2>\n<p>{SHOP_PRIVACY}</p>' in privacy
    # The committed booklets (0030) and the tide calendars page's state
    # books (0075) share one section; the gifts page lists no book, so it is
    # not named there.
    assert f'<h2 id="booklets">Book links</h2>\n<p>{CALENDAR_BOOK_PRIVACY}</p>' in privacy
    assert "Booklet links" not in privacy and "tide gifts page link" not in privacy
    # The book links are affiliate links (0076): no display ads, as 0016.
    assert "no display ads" in privacy
    terms = read(published, "terms/index.html")
    assert "Etsy" in terms and terms.count("Amazon") == 1


def test_with_no_book_entry_only_the_booklets_name_amazon(published: Path, check_site: Any) -> None:
    """The committed list has no book: the gifts page has no "Printed tide
    tables" section and no Amazon link, Amazon is named only where the
    committed booklets (0030) put it, and check_site agrees."""
    assert not [g for g in gifts.load(COMMITTED) if g.kind == "book"]
    named = {
        f.relative_to(published).as_posix()
        for f in published.rglob("*")
        if f.is_file()
        and f.suffix in {".html", ".xml", ".txt", ".json"}
        and "amazon" in f.read_text(encoding="utf-8").lower()
    }
    assert named == {"privacy/index.html", "terms/index.html", "tide-calendars/index.html"} | {
        f"stations/{sid}/index.html" for sid in booklets.load()
    }
    assert "Printed tide tables" not in read(published, PAGE)
    assert problems(check_site, published, shop=SHOP) == []


# Other builds


def test_with_the_shop_off_there_is_no_custom_print(tmp_path: Path, lists: dict[str, Path], check_site: Any) -> None:
    root = build(tmp_path / "s", "--gifts", str(lists["test"]), "--calendars", str(lists["no calendars"]),
                 "--posters", str(lists["no posters"]))  # fmt: skip
    text = read(root, PAGE)
    assert 'data-gift="custom"' not in text and "etsy.com/shop" not in text
    privacy = read(root, "privacy/index.html").replace("&#39;", "'")
    assert (
        "<p>The tide gifts page, the moon calendar page, and the station pages of towns with a printable tide rings "
        "art print, link to listings in the Tide Hours shop on Etsy. This site sends nothing to Etsy."
    ) in privacy
    assert problems(check_site, root, gifts_file=lists["test"], calendars_file=lists["no calendars"],
                    posters_file=lists["no posters"]) == []  # fmt: skip


def test_a_one_town_book_and_the_guam_list(guam: Path, lists: dict[str, Path], check_site: Any) -> None:
    text = read(guam, PAGE)
    assert GU_BOOK in text
    # Amazon's disclosure, in the book section's sentence, before its links (0076).
    disclosure = "As an Amazon Associate I earn from qualifying purchases."
    assert text.count(disclosure) == 1 and text.index(disclosure) < text.index(GU_BOOK)
    assert H2.findall(text) == [
        "Custom tide chart prints", "Winter solstice print", "Year-of-daylight prints", "Sunrise and sunset calendars",
        "Tide rings art prints", "Tide blanket patterns", "Cross-stitch patterns", "Printed tide tables",
        "Moon phase calendars", "Night sky prints", "Northern lights print", "River year prints", "Sea level prints",
        "Sea temperature prints", "Land prints", "Above and Below prints", "River in Profile prints",
        "Water Line prints", "Typical Year of Snow prints", "Ice Edge by Year print", "Typical year prints",
    ]  # fmt: skip
    assert (
        '<li data-gift="1234567898"><a href="https://www.etsy.com/listing/1234567898" rel="noopener">2027 Year of '
        "Daylight Print: Any City</a>. Every day of 2027 in your city, drawn as light, made to order.</li>"
    ) in text
    assert "Amazon" in read(guam, "terms/index.html")
    privacy = read(guam, "privacy/index.html").replace("&#39;", "'")
    assert (
        "<p>The home, About and king tides pages, the tide gifts page, the moon calendar page, and the station pages of towns "
        "with a printable tide rings art print, link to the Tide Hours shop on Etsy."
    ) in privacy
    assert f"<p>{BOOK_PRIVACY}</p>" in privacy
    assert problems(check_site, guam, shop=SHOP, gifts_file=lists["test"], calendars_file=lists["no calendars"],
                    posters_file=lists["no posters"]) == []  # fmt: skip


def test_the_title_leads_with_the_custom_print_only_when_it_is_on_the_page(
    published: Path, guam: Path, tmp_path: Path, lists: dict[str, Path]
) -> None:
    """0053: with the custom tide chart print on the page, the title a
    search shows leads with it and the heading stays; without it, the title
    is the heading, as before. Read back with htmlq."""
    for root in (published, guam):
        page = htmlq.read(read(root, PAGE))
        assert [el.text for el in htmlq.tagged(page, "title")] == [TITLE]
        assert [el.text for el in htmlq.tagged(page, "h1")] == [HEADING]
        assert next(el.text for el in htmlq.tagged(page, "h2")) == "Custom tide chart prints"
    assert len(TITLE) <= 60
    title = TITLE.removesuffix(" | Tide Hours")
    for banned in ("fish", "boat", "surf", "clam", "pool", "swim", "diving", "hurry", "now", "soon", "tracking"):
        assert banned not in title.lower(), banned
    # Art prints but no custom print (the print shop off): the heading.
    path = write_list(tmp_path / "rings.json", [TEST_GIFTS[0]])
    root = build(tmp_path / "s", "--gifts", str(path), "--calendars", str(lists["no calendars"]),
                 "--posters", str(lists["no posters"]))  # fmt: skip
    page = htmlq.read(read(root, PAGE))
    assert [el.text for el in htmlq.tagged(page, "title")] == ["Tide chart gifts and tide art prints | Tide Hours"]
    assert [el.text for el in htmlq.tagged(page, "h1")] == ["Tide chart gifts and tide art prints"]


def test_only_a_moon_calendar_names_no_art_and_no_amazon(tmp_path: Path, lists: dict[str, Path]) -> None:
    path = write_list(tmp_path / "moon.json", [TEST_GIFTS[2]])
    root = build(tmp_path / "s", "--gifts", str(path), "--calendars", str(lists["no calendars"]),
                 "--posters", str(lists["no posters"]))  # fmt: skip
    text = read(root, PAGE)
    assert "<title>Tide chart gifts | Tide Hours</title>" in text
    assert "each gift links to where it is sold, on Etsy.</p>" in text
    assert "amazon" not in "".join(f.read_text(encoding="utf-8").lower() for f in pages(root))
    assert 'id="booklets"' not in read(root, "privacy/index.html")


def test_in_2028_the_page_lists_only_the_entries_with_no_year(tmp_path: Path, check_site: Any) -> None:
    """Every dated entry of the committed lists is of 2026 or 2027, so the
    build of January 1, 2028 lists only the entries with no year: the
    custom prints (the shop's own sentence and the seven made-to-order
    listings), the thirteen river prints, the northern lights print, the
    sea level, sea temperature, land and Above and Below prints, the land
    and data prints of 0059, the typical year print, and the printed Above
    and Below posters (Lake Tahoe and the seven lakes of 2026-11-29) and the
    Denali poster (0062); the printed 2027 tide poster and moon
    calendar leave on their `until` day.
    The made-to-order year-of-daylight print, the sunrise and sunset
    calendars and the night sky prints are of 2027 and leave."""
    root = build(tmp_path / "on", "--print-shop-url", SHOP, "--gifts", str(COMMITTED),
                 now="2028-01-01T11:20:00Z", states="ME")  # fmt: skip
    text = read(root, PAGE)
    assert H2.findall(text) == [
        "Custom tide chart prints", "Printed posters", "Northern lights print", "River year prints", "Sea level prints",
        "Sea temperature prints", "Land prints", "Above and Below prints", "River in Profile prints",
        "Water Line prints", "Typical Year of Snow prints", "Ice Edge by Year print", "Temperature Stripes prints",
        "Typical year prints",
    ]  # fmt: skip
    assert re.findall(r'rel="noopener">(Water Year[^<]*)</a>', text) == RIVERS
    no_year = [
        f"https://www.etsy.com/listing/{ref}"
        for ref, (kind, _, _) in LIVE.items()
        if kind in NO_YEAR and ref not in PRINTED_2027
    ]
    assert len(no_year) == 7 + 13 + 1 + 2 + 5 + 10 + 4 + 3 + 2 + 4 + 1 + 8 + 1 + 9
    assert sorted(ETSY_OR_AMAZON.findall(text)) == sorted([SHOP, *no_year])
    assert "amazon" not in "".join(f.read_text(encoding="utf-8").lower() for f in pages(root))
    assert problems(check_site, root, shop=SHOP) == []
    off = build(tmp_path / "off", "--gifts", str(COMMITTED), now="2028-01-01T11:20:00Z", states="ME")
    text = read(off, PAGE)
    assert 'data-gift="custom"' not in text and "etsy.com/shop" not in text
    assert YEAR_IN_TIDES in text and WEDDING_SIGN in text
    assert problems(check_site, off) == []


def test_calendars_posters_and_the_custom_print_alone_make_no_page(
    tmp_path: Path, lists: dict[str, Path], check_site: Any
) -> None:
    """tide-calendars/ and the print shop link already list them."""
    root = build(tmp_path / "s", "--print-shop-url", SHOP, "--gifts", str(lists["none"]), states="ME")
    assert (root / "tide-calendars/index.html").exists() and not (root / PAGE).exists()
    assert all("tide-gifts" not in f.read_text(encoding="utf-8") for f in pages(root))
    assert problems(check_site, root, shop=SHOP, gifts_file=lists["none"]) == []


def test_nothing_to_list_leaves_no_trace(tmp_path: Path, lists: dict[str, Path], check_site: Any) -> None:
    root = build(tmp_path / "s", "--gifts", str(lists["none"]), "--calendars", str(lists["no calendars"]),
                 "--posters", str(lists["no posters"]))  # fmt: skip
    assert not (root / PAGE).exists()
    assert all("tide-gifts" not in f.read_text(encoding="utf-8") for f in pages(root))
    assert problems(check_site, root, gifts_file=lists["none"], calendars_file=lists["no calendars"],
                    posters_file=lists["no posters"]) == []  # fmt: skip


SOLSTICE_ONLY = [TEST_GIFTS[0], TEST_GIFTS[4]]  # the Guam rings and the solstice print


@pytest.mark.parametrize(
    ("now", "shown"),
    [
        ("2026-12-21T11:20:00Z", True),  # the last daily build before the solstice print leaves
        ("2026-12-22T07:59:00Z", True),  # 23:59 on December 21 in Pacific time
        ("2026-12-22T08:00:00Z", False),  # midnight, December 22, Pacific
        ("2026-12-22T11:20:00Z", False),  # the daily build of December 22
    ],
)
def test_the_solstice_print_leaves_on_its_until_day_in_pacific_time(
    tmp_path: Path, check_site: Any, now: str, shown: bool
) -> None:
    path = write_list(tmp_path / "gifts.json", SOLSTICE_ONLY)
    root = build(tmp_path / "s", "--gifts", str(path), now=now, states="CA,GU")
    text = read(root, PAGE)
    assert ("listing/1234567895" in text) is shown
    assert ("Winter solstice print" in text) is shown
    assert "Tide rings art prints" in text
    assert problems(check_site, root, gifts_file=path) == []


def test_with_the_shop_off_the_custom_section_lists_its_prints_alone(
    tmp_path: Path, lists: dict[str, Path], check_site: Any
) -> None:
    root = build(tmp_path / "s", "--gifts", str(lists["test"]), "--calendars", str(lists["no calendars"]),
                 "--posters", str(lists["no posters"]))  # fmt: skip
    text = read(root, PAGE)
    section = text[text.find('id="g-custom"') : text.find("</section>", text.find('id="g-custom"'))]
    assert "<p" not in section and 'data-gift="1234567896"' in section
    assert "Your Guam Print</a>. A print of the tide at Apra Harbor, made for you.</li>" in section
    assert problems(check_site, root, gifts_file=lists["test"], calendars_file=lists["no calendars"],
                    posters_file=lists["no posters"]) == []  # fmt: skip


def test_check_site_catches_a_solstice_print_shown_past_its_until(tmp_path: Path, check_site: Any) -> None:
    """The December 21 page, checked against a list that says the print
    left that day: the page still lists it, so check_site fails."""
    path = write_list(tmp_path / "gifts.json", SOLSTICE_ONLY)
    root = build(tmp_path / "s", "--gifts", str(path), now="2026-12-21T11:20:00Z", states="CA,GU")
    assert problems(check_site, root, gifts_file=path) == []
    earlier = write_list(tmp_path / "earlier.json", [TEST_GIFTS[0], {**TEST_GIFTS[4], "until": "2026-12-21"}])
    found = problems(check_site, root, gifts_file=earlier)
    assert f"{PAGE}: https://www.etsy.com/listing/1234567895 is not a live listing this build lists" in found


def test_the_affiliate_switch_leaves_the_book_link_with_its_own_tag(
    tmp_path: Path, lists: dict[str, Path], check_site: Any
) -> None:
    root = build(tmp_path / "s", "--amazon-tag", "tidehours-20", "--gifts", str(lists["test"]),
                 "--calendars", str(lists["no calendars"]), "--posters", str(lists["no posters"]))  # fmt: skip
    assert GU_BOOK in read(root, PAGE)
    assert read(root, PAGE).count("tag=") == 1
    assert problems(check_site, root, tag="tidehours-20", gifts_file=lists["test"],
                    calendars_file=lists["no calendars"], posters_file=lists["no posters"]) == []  # fmt: skip


def test_the_accessibility_sample_has_the_page(published: Path) -> None:
    path = Path(__file__).resolve().parent.parent / "scripts" / "site_sample.py"
    spec = importlib.util.spec_from_file_location("site_sample_for_gifts", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert "tide-gifts/" in module.sample(published)


# Negative controls: each sabotage changes the Guam build, and check_site
# then fails it. The first three are links to a listing that is not marked
# live: no list carries it, so the page may not link to it.

NOT_LIVE = "https://www.etsy.com/listing/4617999999"


def add_link(href: str) -> Callable[[Path], None]:
    def sabotage(root: Path) -> None:
        f = root / PAGE
        text = f.read_text(encoding="utf-8")
        f.write_text(text.replace("</ul>", f'<li><a href="{href}" rel="noopener">Draft</a></li></ul>', 1), "utf-8")

    return sabotage


def edit(rel: str, old: str, new: str, count: int = 1) -> Callable[[Path], None]:
    def sabotage(root: Path) -> None:
        f = root / rel
        f.write_text(f.read_text(encoding="utf-8").replace(old, new, count), encoding="utf-8")

    return sabotage


def remove_page(root: Path) -> None:
    (root / PAGE).unlink()


SABOTAGE: dict[str, Callable[[Path], None]] = {
    "a listing not marked live": add_link(NOT_LIVE),
    "a book not marked live": add_link("https://www.amazon.com/dp/B0NOTLIVE0"),
    "a live listing swapped for one that is not": edit(PAGE, "https://www.etsy.com/listing/1234567894", NOT_LIVE),
    "a gift left out": edit(PAGE, '<li data-gift="1234567894">', '<li data-gift="x">'),
    "a slug": edit(PAGE, "listing/1234567892", "listing/1234567892/tide-rings"),
    "a query string": edit(PAGE, "listing/1234567892", "listing/1234567892?ref=x"),
    "an untagged book": edit(PAGE, "dp/B0TESTAAAA?tag=tidehours-20", "dp/B0TESTAAAA"),
    "a book with another tag": edit(PAGE, "dp/B0TESTAAAA?tag=tidehours-20", "dp/B0TESTAAAA?tag=other-20"),
    "the book disclosure dropped": edit(PAGE, " As an Amazon Associate I earn from qualifying purchases.", ""),
    "a book's plain rel": edit(
        PAGE, 'rel="sponsored nofollow noopener">2027 Tide Tables', 'rel="noopener">2027 Tide Tables'
    ),
    "sponsored rel": edit(PAGE, 'rel="noopener">2027 Tide Rings', 'rel="sponsored noopener">2027 Tide Rings'),
    "click event": edit(PAGE, 'rel="noopener">2027 Moon', 'rel="noopener" data-ga="x">2027 Moon'),
    "another title": edit(PAGE, "2027 Tide Rings: Apra Harbor", "2027 Tide Rings: Apra"),
    "a price": edit(PAGE, "A printable digital download.", "A printable digital download, $10."),
    "a sale": edit(PAGE, "A printable digital download.", "A printable digital download, on sale."),
    "a claim": edit(PAGE, "A printable digital download.", "The best printable digital download."),
    "the page title": edit(PAGE, "<title>Custom tide chart prints and tide gifts", "<title>Tide gifts"),
    "the intro": edit(PAGE, "art, not for navigation", "art"),
    "a section heading": edit(PAGE, "Moon phase calendars</h2>", "Moon calendars</h2>"),
    "etsy in json-ld": edit(
        PAGE, "</head>", '<script type="application/ld+json">{"url": "https://www.etsy.com/x"}</script></head>'
    ),
    "the custom print's shop link": edit(
        PAGE, "https://www.etsy.com/shop/TideHours", "https://www.etsy.com/shop/Other"
    ),
    "a custom print's listing swapped for one not marked live": edit(
        PAGE, "https://www.etsy.com/listing/1234567896", NOT_LIVE
    ),
    "a pattern's listing swapped for one not marked live": edit(
        PAGE, "https://www.etsy.com/listing/1234567897", NOT_LIVE
    ),
    "a custom print's words changed": edit(PAGE, "made for you.", "made for you, fast."),
    "a pattern's words dropped": edit(
        PAGE, ". A counted cross-stitch pattern of the 2027 tide year at Apra Harbor.", ""
    ),
    "the pattern section's sentence": edit(PAGE, "No fabric, thread or kit is shipped. ", ""),
    "a daylight print's words changed": edit(PAGE, "drawn as light, made to order.", "drawn as light."),
    "a daylight print's listing swapped for one not marked live": edit(
        PAGE, "https://www.etsy.com/listing/1234567898", NOT_LIVE
    ),
    "the daylight section's sentence": edit(PAGE, " They show the sun, not the tide.", ""),
    "a sunrise calendar's words changed": edit(PAGE, "calendar for Hagatna, Guam.", "calendar for Guam."),
    "the sky section's sentence": edit(PAGE, " Not a USNO or NASA product.", ""),
    "a sky print's listing swapped for one not marked live": edit(
        PAGE, "https://www.etsy.com/listing/1234567880", NOT_LIVE
    ),
    "the river section's sentence": edit(PAGE, " Not a USGS product.", ""),
    "a river print's words dropped": edit(
        PAGE, ". A whole year of the Talofofo River, drawn as one river running down the page.", ""
    ),
    "the northern lights section's sentence": edit(PAGE, " A record of the past, not a forecast.", ""),
    "a northern lights print's listing swapped for one not marked live": edit(
        PAGE, "https://www.etsy.com/listing/1234567882", NOT_LIVE
    ),
    "the sea level section's sentence": edit(PAGE, "Art from NOAA tide station data. ", ""),
    "a sea level print's words changed": edit(PAGE, "at Apra Harbor, drawn as one picture.", "at Apra Harbor."),
    "the sea temperature section's sentence": edit(
        PAGE, " it does not say what the water will be on any day to come.", ""
    ),
    "a sea temperature print's words dropped": edit(
        PAGE, ". All of 2025 in the water at Apra Harbor, Guam, drawn as one ring.", ""
    ),
    "the land section's sentence": edit(PAGE, "Art made from U.S. Geological Survey elevation data. ", ""),
    "a land print's title changed": edit(PAGE, "In Profile Print: Mount Lamlam", "In Profile Print: Lamlam"),
    "the Above and Below section's sentence": edit(
        PAGE, " They show the shape of the land above the water and below it,", " They show"
    ),
    "an Above and Below print's words dropped": edit(
        PAGE, ". Apra Harbor, Guam, drawn as 80 stacked profiles of the land and the seafloor.", ""
    ),
    "the typical year section's sentence": edit(PAGE, " Not a forecast and not the weather of any single year.", ""),
    "a typical year print's listing swapped for one not marked live": edit(
        PAGE, "https://www.etsy.com/listing/1234567886", NOT_LIVE
    ),
    "the land and data prints line dropped": edit(PAGE, "<p data-families>", "<p>"),
    "the land and data prints line's words": edit(PAGE, "Land and data prints on this page:", "Land prints:"),
    "a family linked to another section": edit(PAGE, '<a href="#g-ice">', '<a href="#g-normals">'),
    "a family's section gone": edit(PAGE, '<h2 id="g-snow">', '<h2 id="g-snowy">'),
    "the River in Profile section's sentence": edit(PAGE, " Not a USGS or EPA product.", ""),
    "a Water Line print's words dropped": edit(PAGE, ". Fena Lake, Guam, drawn as one water line, month by month.", ""),
    "the Typical Year of Snow section's sentence": edit(PAGE, " Not a forecast and not the snow of any one year.", ""),
    "an Ice Edge by Year print's listing swapped for one not marked live": edit(
        PAGE, "https://www.etsy.com/listing/1234567873", NOT_LIVE
    ),
    "no page": remove_page,
    "no footer link": edit("index.html", FOOTER, ""),
    "two footer links": edit("about/index.html", FOOTER, FOOTER + FOOTER),
    "a footer link on the Spanish page": edit(
        "es/king-tides/index.html", "</footer>", '<a href="/tide-gifts/">Regalos</a></footer>'
    ),
    "privacy leaves out the page": edit("privacy/index.html", " the tide gifts page,", ""),
    "privacy leaves out the book": edit("privacy/index.html", '<h2 id="booklets">', '<h2 id="other">'),
    "about links a listing": edit(
        "about/index.html", "</main>", f'<p><a href="{NOT_LIVE}" rel="noopener">x</a></p></main>'
    ),
    "terms links the book": edit(
        "terms/index.html", "</main>", '<p><a href="https://www.amazon.com/dp/B0TESTAAAA">x</a></p></main>'
    ),
}


@pytest.mark.parametrize("sabotage", SABOTAGE.values(), ids=SABOTAGE.keys())
def test_check_site_catches_a_broken_gifts_page(
    guam: Path, lists: dict[str, Path], check_site: Any, tmp_path: Path, sabotage: Callable[[Path], None]
) -> None:
    root = tmp_path / "s"
    shutil.copytree(guam, root)
    before = {f: f.read_bytes() for f in root.rglob("*") if f.is_file()}
    sabotage(root)
    after = {f: f.read_bytes() for f in root.rglob("*") if f.is_file()}
    assert after != before, "the sabotage changed nothing"
    found = problems(check_site, root, shop=SHOP, gifts_file=lists["test"], calendars_file=lists["no calendars"],
                     posters_file=lists["no posters"])  # fmt: skip
    assert found


def test_a_link_to_a_listing_not_marked_live_is_named(
    guam: Path, lists: dict[str, Path], check_site: Any, tmp_path: Path
) -> None:
    root = tmp_path / "s"
    shutil.copytree(guam, root)
    add_link(NOT_LIVE)(root)
    found = problems(check_site, root, shop=SHOP, gifts_file=lists["test"], calendars_file=lists["no calendars"],
                     posters_file=lists["no posters"])  # fmt: skip
    assert f"{PAGE}: {NOT_LIVE} is not a live listing this build lists" in found


def test_a_page_in_a_build_with_nothing_to_list_fails(
    guam: Path, lists: dict[str, Path], check_site: Any, tmp_path: Path
) -> None:
    root = tmp_path / "s"
    shutil.copytree(guam, root)
    found = problems(check_site, root, gifts_file=lists["none"], calendars_file=lists["no calendars"],
                     posters_file=lists["no posters"])  # fmt: skip
    assert f"{PAGE}: a gifts page in a build with nothing to list" in found
