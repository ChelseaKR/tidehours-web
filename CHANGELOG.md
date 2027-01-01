# Changelog

## 0.1.0 (unreleased)

- `copy/booklets.json` now lists the four Tide Hours books published on
  Amazon after December 18: the San Francisco (`B0HWZKGJLV`), Santa Monica
  (`B0HWZCC8H9`) and Newport Beach (`B0HXYV5RW3`) booklets, and the six-town
  *Oregon and California North Coast* hardcover (`B0HX2Q6K7Q`), expanding
  station-page book links from 54 to 61 stations.
- With `--tide-clock-links`, which the publish workflow now passes, the
  tide clock page ends with a section of three Amazon searches for tide
  clocks, after its method section, with Amazon's disclosure right before
  them. They carry the `tidehours-20` tag the book links use and do not
  follow the king-tide switch. The privacy page says so. `check_site.py
  --tide-clock-links` holds the section to its place, its tag and its
  disclosure, and objects to it anywhere else (DECISIONS 0093).
- The moon calendar page says a sliver of the August 2, 2027 eclipse of the
  sun may be seen at sunrise in far eastern Maine. It had said neither of the
  year's eclipses of the sun can be seen from the lower 48 states (DECISIONS
  0069, amended).
- With `--state-year-pages` (which needs `--year-pages`; off by default and
  not in the publish workflow), the build writes `/states/<code>/2027/` for
  each state with two or more year pages (12 states): the year's highest
  and lowest predicted tide at each of those towns, each row linking to the
  town's year page and saying what it links to (book, calendar or both).
  No Amazon or Etsy link of its own. Each of those year pages links to its
  state's page once. `check_site.py --state-year-pages` checks every row
  against its year page (DECISIONS 0090).
- With `--hub-books` (off by default, not yet in the publish workflow), state
  and region pages name the coast books of the stations they list: one
  sentence per regional Tide Hours book on Amazon, the tide calendars page's
  words, and Amazon's disclosure once. 12 state pages and 40 region pages in
  a full build. `check_site.py --hub-books` holds them to the book rules
  (DECISIONS 0091).
- State pages list "Often-searched places" near the top: links to the
  station pages of places people search for on that state page, by the
  part of the station's own NOAA name that carries the place, A to Z (48
  places in 14 states, from `copy/state_towns.json`). A state with none
  shows no list. `check_site.py` checks each list against the file
  (DECISIONS 0089).
- `/tide-calendars/` says what a calendar is: the title "2027 tide
  calendars and tide charts by town" and the description "Every predicted high
  and low tide of 2027 at one town, a month to a page: printable tide
  calendars for 40 towns in 14 states, and 8 year-of-tides posters.",
  counted from the build, plus the approved sentence on what a calendar
  holds under the intro. The heading is unchanged. The home page gains one line,
  "Printable 2027 tide calendars for 40 towns are listed by state.",
  linking to `/tide-calendars/`. With the custom print on the page, the
  `/tide-gifts/` title is "Custom tide chart prints and tide gifts"; its
  heading is unchanged. `check_site` holds all three (DECISIONS 0053,
  amending 0037, 0040 and 0041).
- Titles and descriptions carry the words the pages are searched with: a
  long station name keeps "tide chart" (1,475 pages), a state page says
  "tide charts for N stations", and a region page that lists its stations'
  times says "tide schedule" in its title and a dated description. 21
  station pages on waters that lakenotice.com also has a page for carry one
  plain link to it, after everything else on the page; `check_site` fails
  on a missing, changed or stray one (DECISIONS 0088).
- Nineteen stations show times in the zone the law sets for the place
  (49 CFR Part 71), not the one NOAA's offset gave them, which was an hour
  off: nine on Florida's Gulf coast either side of the Eastern-Central
  line (Okaloosa Island and Panama City now Central, Dog Island and St.
  George Island now Eastern), Sabine Pass, Texas (Central), and nine in
  Alaska either side of the Hawaii-Aleutian line (DECISIONS 0092).
- With `--year-pages`, which the publish workflow now passes, the build writes a year page at `/stations/<id>/2027/` for each
  station whose page links to a 2027 book or tide calendar (61 pages): the
  highest high and lowest low of each month of 2027, with the month's full
  and new moons, then the station page's own book and calendar sentences.
  The station page links to it once. `check_site.py --year-pages` finds
  every month again with its own predictor calls and holds the year pages'
  book and calendar sentences to the station pages' rules (DECISIONS 0087).
- Station pages link the twelve Tide Hours books that went live on Amazon
  after the first seven: booklets for Point Reyes, Crescent City, Monterey,
  La Jolla, Westport and Eastport, and the Oregon, Northern California,
  Southern California, Carolinas, New Jersey to Maryland and Georgia to
  Florida hardcovers. 54 station pages now carry a book link (19 before).
  A book sold in two formats is linked once, as its hardcover. The tide
  calendars page names the Carolinas book under North and South Carolina
  (DECISIONS 0030, 0075, 0076).
- With `--tide-clock`, which the publish workflow now passes, the build
  writes `/tide-clock/`:
  whether a tide clock follows the predicted high tides, by coast and by
  state. Each station page gains a section with its own measured answer
  (the percent of a tide clock's high tides within 30 and within 60 minutes
  of a predicted high in 2027) and a clock face that the page's script
  sets from the predicted times already on the page. English pages gain a
  footer link. The counts for the 1,232 harmonic stations are committed in
  `src/tidehours/data/tideclock.json`, written by
  `scripts/refresh_tide_clock.py`. Without the flag nothing changes
  (DECISIONS 0082).
- The About page has three drawings, computed from the committed NOAA data
  for fixed days: a tide as the sum of its constituents, a subordinate
  station's highs and lows moved from its reference station's, and a
  station page's chart with a key (DECISIONS 0083).
- The page of each station with harmonic constants of its own and no town
  calendar (1,193 pages) carries one sentence and one plain link to the
  made-to-order tide calendar in the Tide Hours shop on Etsy, counted as
  `shop_click`. The tide calendars page carries a sentence of its own with
  the same link, for a town it does not list. The privacy page's shop
  section says "many station pages" (DECISIONS 0077).
- With `--king-feeds`, which the publish workflow now passes, the build
  writes a calendar feed (`.ics`) of predicted king tides for each station
  on the king-tide page and for each state calendar, and those pages link
  to them in one sentence each. Without the flag nothing changes
  (DECISIONS 0081).
- With `--flood`, which the publish workflow now passes, the pages of the
  186 stations NOAA publishes a flood level for show the levels where
  minor, moderate and major flooding begin and which of the page's
  predicted high tides reach one. `--live-water`, which stays off, would
  have the pages of the 236 stations with a reporting gauge ask NOAA, from
  the reader's browser, for the latest observed water level, and the
  privacy page say so. With both off the build is byte for byte what it
  was (DECISIONS 0079).
- Every Amazon link to a Tide Hours book carries the Associates tag
  `tidehours-20`: `https://www.amazon.com/dp/ASIN?tag=tidehours-20`, with
  `rel="sponsored nofollow noopener"` and Amazon's disclosure next to the
  links. The privacy page's book section says they are affiliate links
  (DECISIONS 0076, reversing 0030's untagged link).
- With the print shop on, the home page
  carries one sentence and one plain link to the Tide Hours shop on Etsy
  under the find box, counted as `shop_click`, and the privacy page's shop
  section names the home page (DECISIONS 0065).
- The tide gifts page and the moon calendar page list the 2027 moon phase
  spiral in a black wood frame, as a stretched canvas, as a throw blanket
  and as a jigsaw puzzle, each printed for each order in four US time
  zones. The printed section of the tide gifts page names them and says
  which poster is framed (DECISIONS 0074).
- The station pages of the ten towns with a printable 2027 tide rings art
  print (Bar Harbor, Monterey, San Francisco, Half Moon Bay, Ogunquit, Cape
  May, Myrtle Beach, Tybee Island, Newport and Long Beach) link to it in
  the Tide Hours shop on Etsy, in one sentence after the poster or
  calendar sentence. The privacy page names those pages (DECISIONS 0073).
- The moon calendar page's title, heading, description and section
  headings name the full moon names and Pacific Time, which people search
  for, and its method section links to the station pages by state, where
  the time of a phase is given (DECISIONS 0072).
- The tide gifts page lists seven more printed Above and Below posters,
  of Crater Lake, Crystal Lake, Glen Lake, Higgins Lake, Lake Huron, Lake
  Michigan and Lake Superior, and the Ramadan 2027 moon calendar, which
  the moon calendar page lists too. The moon section says whose Ramadan
  dates it prints and that the start and end of Ramadan depend on local
  sighting or the authority you follow (DECISIONS 0071).
- The tide gifts page lists the printed 2027 moon wall calendar, a
  Gardening by the Moon 2027 calendar, four Sky Almanac 2027 posters (one
  per US time zone) and Temperature Stripes prints of eight towns, in a
  new section among the land and data prints. The moon calendar page lists
  the wall calendar and the gardening calendar. The Moon Sign Calendar is
  left out (DECISIONS 0070).
- A moon calendar page, `/moon-calendar/`: the 2027 full moons by their
  traditional names, every moon phase by month and the five eclipses, by
  date in the six US time zones, computed by the site's own moon and
  checked against USNO's 2027 phases. Its last section, labeled, links to
  the printed and digital moon posters and calendars of the gift list. The
  printed moon spiral poster joins the tide gifts page. Every English
  page's footer links to the new page (DECISIONS 0069).
- The tide gifts page lists three more 2027 moon phase calendars: a full
  moon names poster, desk calendar cards and planner inserts. The moon
  section names the four US time zones, the colors (four or five) and the
  Southern Hemisphere poster's Australia and New Zealand (DECISIONS 0068).
- Each state page but Florida's shows one place's high and low tide times
  for the day under its first paragraph, dated and in that place's time
  zone, from the same numbers as the station page it links to, and its
  description names them: "California tides Nov 29 at San Francisco: high
  4:03 AM, 2:32 PM; low 8:49 AM, 9:27 PM. Tide times for 205 NOAA
  stations, by region." The places are in `copy/state_day.json`
  (DECISIONS 0066).
- The English king-tide page and the
  California calendar name the printed San Francisco Tide Poster 2027 in
  their Prints section, and the tide gifts page lists the four printed
  posters in a section of their own. No date, gift wording or price
  (DECISIONS 0062).
- The Washington, Oregon and California king-tide calendars' descriptions
  name the next run and one place's highest tide in it ("Washington's next
  king tides are Dec 20–30, 2026. Seattle's highest: Dec 26, 7:22 AM, 13.0
  ft above MLLW. Times for 10 places, Puget Sound to Neah Bay."), and lead
  with "Washington king tides now: …" while one of the page's own stretches
  is under way. Titles name only the month's runs still ahead, and Oregon's
  reads "Oregon coast king tides {dates}: schedule by month". The H1s read
  "… king tide schedule 2026–2027, by month". On the English king-tide
  page:
  - the H1 reads "King tides 2026–2027 on the West Coast";
  - the next-run H2 reads "When is the next king tide? {dates}" before a run;
  - the description gives one date range per state, naming during a run
    only the states under way;
  - each state line links to its calendar;
  - the Prints section comes right after the state lines, word for word.

  Spanish, Maine and Massachusetts are unchanged (DECISIONS 0067).
- The Washington, Oregon and California king-tide calendars open their
  "When are the king tides" box with a Next line, written by the page's
  script from the tables' own runs: "Next: Dec 20–30, 2026, highest Dec
  23–26 depending on the place." before a stretch of king-tide days, "Under
  way: …" during one, nothing after the last. The HTML gains only an empty,
  hidden element; `check_site` holds its days to the page's runs
  (DECISIONS 0055).
- The Maine and Massachusetts king-tide calendars carry the same "Prints"
  section as the West Coast ones, after the safety box, with the sentence
  naming the state's calendar towns. No new words (DECISIONS 0055).
- Maine and Massachusetts each have a winter king-tide calendar,
  `/king-tides/maine/` and `/king-tides/massachusetts/`, built like the
  Washington, Oregon and California ones: 6 and 7 harmonic stations, the
  same ranking over the same twelve months, the runs that peak from
  November to February, times in Eastern time. The computed runs match
  NOAA's published predictions at all 13 stations (same days, times within
  a minute, heights within 0.02 ft). The king-tide page links both under
  "On the East Coast, by month:", each state page links its own, and
  `/llms.txt` lists them. The stations are not on the king-tide page, whose
  lists, counts and copy stay the West Coast's (DECISIONS 0049).
- Late in a king-tide run, the king-tide page's heading, description and
  state lines (English and Spanish), the home page's king-tide sentence
  and the Washington, Oregon and California state pages' name only the
  king tides under way, no longer merged with the next month's run: on
  Nov 28, "Washington: Nov 24–Dec 1, 2026" in place of "Nov 24–Dec 26".
  A state with none under way keeps its next run's line. No words
  change; the station rows, the state calendars and every other page are
  unchanged. The owner's exception to the freeze (DECISIONS 0060).
- The tide gifts page lists the eleven land and data prints that went
  live on 2026-11-21 (Puget Sound, Above and Below, and four new kinds:
  River in Profile, Water Line, Typical Year of Snow and Ice Edge by
  Year), each with the opening words of its approved Etsy description,
  after the In Profile and Above and Below prints. A line under its second
  paragraph links to each of the six land and data sections on the page.
  No other page, the footer and the privacy page are unchanged
  (DECISIONS 0059).
- The Washington, Oregon and California king-tide calendars name, in their
  "Prints" section, the 2027 tide rings prints of their state that draw
  this January's king tides in an accent color, each linking straight to
  its Etsy listing, then the made-to-order print; the king-tide page names
  all five. The build fails unless each print's station reaches the
  threshold printed on it during its state's January king tides. Shipped
  now rather than Dec 29, at the owner's choice (DECISIONS 0058).
- With analytics on, a click on a link to the Tide Hours shop on Etsy is
  counted as `shop_click`, with only whether it went to the shop or to one
  listing, never the link's address. The handler is only on pages that
  link to Etsy, after the GPC, DNT and opt-out guards. The privacy page
  says so in one new sentence (DECISIONS 0057).
- An Accessibility Conformance Report, `docs/accessibility/ACR.md`, in
  the form of the VPAT 2.5 Rev WCAG edition: every WCAG 2.2 Level A and AA
  criterion, with what was measured and what still needs a screen-reader
  walkthrough (listed in its appendix). One fix to the site: on the
  Spanish king-tide page, the footer's English analytics opt-out is marked
  `lang="en"` (WCAG 3.1.2); no words change, and English pages are
  unchanged. The accessibility gate now also checks `terms/` and the three
  state king-tide calendars, builds with a shop address and a GA4 ID so it
  sees the Prints sections and the opt-out, and checks contrast in dark
  mode (DECISIONS 0054).
- The "Prints" section moves up on the king-tide page, from the end to
  right after the next run, before "What is a king tide?", word for word.
  The Washington, Oregon and California king-tide calendars carry the same
  section after the safety box, with one more sentence naming the state's
  calendar towns and linking to its part of `/tide-calendars/`, for
  example "Printable 2027 tide calendars for Hood Canal, La Push, Long
  Beach, Olympia and Westport are listed under Washington on Tide
  calendars and posters." `check_site` holds the shop link to exactly one
  on each calendar. Station, state and region pages, the Spanish page,
  privacy and terms are unchanged. The owner's exception to the
  December freeze (DECISIONS 0051, amending 0029 and 0035).
- The build now fails if a search or AI-answer crawler is shut out:
  `check_site` requires that `robots.txt` lets Bingbot, OAI-SearchBot,
  ChatGPT-User, GPTBot, PerplexityBot and ClaudeBot fetch every sitemap
  page (read as those crawlers read it: the longest rule wins), and that no
  sitemap page carries noarchive, nocache, nosnippet or max-snippet:0.
  Until now only Bingbot was checked, at the site root. No page,
  `robots.txt` or sitemap changes (DECISIONS 0048).
- The other five live books are linked: the Garibaldi and Brewster Flats
  booklets, and the Maine Coast, Massachusetts and Washington and Oregon
  Coast hardcovers on each of their six towns' station pages. Nineteen
  station pages link to a book. Bar Harbor, Sesuit Harbor (Brewster Flats)
  and Garibaldi link to two, one sentence each, the town's own booklet
  first. A station's entry in `copy/booklets.json` can now be a list, and
  one ASIN can be listed under several stations (DECISIONS 0030).
- Two station pages link to their printed 2027 tide tables on Amazon:
  Bar Harbor (8413320), "A printed 2027 tide table for this station is sold
  on Amazon as 2027 Tide Tables: Bar Harbor.", and Half Moon Bay (Pillar
  Point Harbor, 9414131), "... as 2027 Tide Tables: Half Moon Bay.", each
  linking `https://www.amazon.com/dp/ASIN` with nothing after it. The
  privacy page gains its "Booklet links" section and the terms page names
  Amazon. The links leave by themselves on January 1, 2028 (DECISIONS 0030).
- Eleven more listings are linked on `/tide-gifts/`, each line ending
  with its listing's own first paragraph: four made-to-order occasion
  prints under "Custom tide chart prints" (new home, new grandparents,
  beach vacation, adoption day), four more "In Profile" land prints
  (Badwater Basin, Denali, Mount Whitney, Yosemite Valley) and a new
  section, "Above and Below prints" (Crater Lake, Lake Tahoe, Monterey
  Bay) (DECISIONS 0041).
- Sixteen more listings of 2026-11-15 are linked. `/tide-gifts/` has five
  new sections, each line ending with its listing's own description:
  "Northern lights print" (geomagnetic storm days, November 2025 to
  October 2026), "Sea level prints" (New York and San Francisco), "Sea
  temperature prints" (Cape May, Lewes, Myrtle Beach, Tybee Island and
  Wrightsville Beach, 2025), "Land prints" (the six "In Profile" prints)
  and "Typical year prints" (the made-to-order "Your Town's Typical
  Year"), and a thirteenth river year print, "Two Rivers at Sacramento".
  None has a year, so each stays until it is delisted (DECISIONS 0041).
- Region pages' meta description names what each place's page has:
  "Today's high and low tide times and a tide chart for each of {n} NOAA
  tide stations in {place}.", or "for 1 NOAA tide station" where a region
  has one. Every region's fits in 155 characters; the longest is 137.
  `/llms.txt` lists the printable calendars and posters page and the tide
  gifts page after the California king-tide calendar, each only when the
  build has that page (DECISIONS 0046).
- State pages end with the other states along their coast, under the
  home page's group headings ("Atlantic coast, north to south"), and region
  pages end with their state's jump list of regions, linking each region's
  page. Words already on the site only; below the answer and left out of
  print. A list of more places in a station's region is built but off:
  the owner holds it until after the station-page indexing test
  (DECISIONS 0043).
- The king-tide calendars' titles and descriptions name the coming run's
  dates while it is in season, and move on to the next month's by
  themselves: built Nov 15, "Washington king tides Nov 23–Dec 1: Seattle,
  Puget Sound"; from Dec 2, "Washington king tides Dec 8–30, 2026: Seattle,
  Puget Sound". The king-tide page's English title drops " | Tide Hours"
  to fit in 60 characters, and its description fits in 155. The Spanish
  page is unchanged (DECISIONS 0045).
- A station page's `WebPage` structured data is named by the page's own
  title, not the title it had before DECISIONS 0032, and its
  `dateModified` is the page's sitemap `lastmod`, as on its other nodes.
  No visible text changes (DECISIONS 0034).
- Six more station pages lead their title, H1 and questions with the
  name people search for: Crystal River (Kings Bay, FL), Piankatank
  River (Dixie, VA), Tybee Island (Tybee Light, GA), Folly Beach (Folly
  River Bridge, Folly Island, SC), and OCMD on the Ocean City Inlet and
  Isle of Wight Bay pages, added to `src/tidehours/copy/place_names.json`
  with the Search Console query and what ties each name to its station
  (DECISIONS 0032).
- The tide gifts page lists the "Where They Meet" map of the Potomac and
  the Shenandoah at Harpers Ferry, a river year print of the 2026 water
  year, after the Wichita map (DECISIONS 0041).
- The tide gifts page lists eight more river year prints of the 2026
  water year: the Potomac, Delaware, Merrimack, American and Sacramento
  rivers, the American and Sacramento side by side, and the two "Where
  They Meet" maps of Sacramento and of the Arkansas and Little Arkansas at
  Wichita (DECISIONS 0041).
- Links to the site share with a picture, and it has home-screen icons.
  Every page names one share image, `/share.png` (1200 x 630, in the print
  shop's Night colors: the Tide Hours mark, "Tide Hours", a line from the
  home page's description and "tidehours.com" over the predicted tide at
  Bar Harbor on January 1, 2027), with a large-image card for X, and its
  own title and description as before. `/apple-touch-icon.png`, a
  `/manifest.json` with 192 and 512 px icons, and `/favicon.ico` beside
  `/favicon.svg`. The images are drawn once and committed
  (`scripts/share_image.py`); `check_site.py` checks the tags on every
  page and the files' sizes (DECISIONS 0042).
- Region pages say when their day has passed. From midnight at the
  region's stations until the next build (before dawn on the East Coast,
  most of the day in Guam), the page's script puts a notice above the dated
  heading: "Today, Sunday, November 15, 2026, is not on this page yet. The
  times below are for Saturday, November 14, 2026, which has passed. The
  site updates once a day; each place's page also has the next day's
  tides." A region in two zones waits for the later midnight. The heading
  and the times are unchanged, and without the script nothing is shown
  (DECISIONS 0039; the station pages have said this since 0038).
- Station pages on a phone: in each day's table a time no longer breaks
  from its AM or PM, nor a height from its unit, and where the table is
  narrow (below 400px, and beside the chart from 60rem) the meters sit on
  their own line under the feet. In the answer box each time stays with its
  height, and the next-tide line keeps "0.1 ft" together.
- Printing a station page keeps each day's chart and table on one sheet
  and leaves out the "Nearby" and "Stations predicted from this one" lists
  of links: San Francisco's page goes from six letter pages to four. The
  disclaimers still print.
- The find boxes on the home and state pages: Enter, or a phone keyboard's
  Search key, moves focus to the first match, which closes the keyboard over
  the list. The state pages' box is now described by its status line, as
  the home page's is.

- Seven more listings of 2026-11-14 are linked. `/tide-gifts/` has three
  new sections, each line ending with its listing's own description:
  "Sunrise and sunset calendars" (Anchorage and Seattle, 2027), "Night sky
  prints" (New York and Seattle, 2027) and "River year prints" (the
  Yellowstone, Russian and Mississippi rivers, water year 2026). A river
  print has no year, so it stays until it is delisted (DECISIONS 0041).
- Pattern listings paused on Etsy; links removed. `/tide-gifts/` no
  longer lists the tide blanket or cross-stitch patterns, and its
  "Tide blanket patterns" and "Cross-stitch patterns" sections and their
  words in the description are gone (DECISIONS 0041).
- Nine more listings of 2026-11-14 are linked. `/tide-gifts/` lists tide
  rings prints for Ogunquit, Cape May, Myrtle Beach, Tybee Island, Newport
  and Long Beach, each town linked to its station page, and a new section, "Year-of-daylight prints", with the made-to-order "2027
  Year of Daylight Print: Any City", its line ending with its listing's
  own description. The San Francisco and Half Moon Bay station pages link
  to their 2027 year-of-tides posters, and `/tide-calendars/` lists both
  (41 towns, 48 listings); San Francisco has a poster and no calendar
  (DECISIONS 0037, 0041).
- `/tide-gifts/` lists four more products: the made-to-order "Your Year In
  Tides" print and "Beach Wedding Welcome Sign" under the custom prints,
  and a new section, "Cross-stitch patterns", with the San Francisco and
  Bar Harbor tide rings patterns. Each line ends with its listing's own
  description. Made-to-order prints have no year, so from January 1, 2028
  the page lists them alone instead of leaving (DECISIONS 0041).
- A new page, `/tide-gifts/` ("Tide chart gifts and tide art prints"),
  lists every Tide Hours product the site links to, by kind and by town
  within a kind: the custom tide chart print (a link to the shop, while
  the print shop link is on), the winter solstice print (until December
  22, 2026), tide rings art prints, year-of-tides posters, printable 2027
  tide calendars, tide blanket patterns and moon phase calendars. The
  calendars and posters are the station pages' own; the rest are in
  `src/tidehours/copy/gifts.json`, where an entry without the date its
  listing was marked live stops the build, and an optional `until` date
  (Pacific) takes an entry off the page. Books on Amazon can be listed
  there too; none is yet, so nothing on the site names Amazon. Plain links only: no
  price, sale, tag, click event or product markup. The page exists only
  while an entry of that list shows, so it leaves with the 2027 entries
  on January 1, 2028. It is in the sitemap,
  and every English footer links to it ("Tide gifts"). The privacy page
  names it among the pages that link to Etsy (and Amazon, once a book is
  listed). `check_site.py`
  checks the page and fails a link from it to any listing it does not
  list (DECISIONS 0041).
- The home page groups the states by coast, Florida under both the Atlantic
  and the Gulf, and has a find box for every station by name. Its list,
  `/places.json` (about 40 KB compressed), is fetched only when someone
  uses the box. `check_site.py` checks the list and the groups (DECISIONS
  0040).
- State pages list their regions in coast order: California's in the
  owner's order (`copy/region_order.json`), the rest north to south, with a
  jump list, a count per region and a find box over the names on the page.
  Region pages show each place's highs and lows for the day, times only,
  from the same numbers as its station page. `check_site.py` checks both
  (DECISIONS 0039).
- Station pages answer first in one box: a next-tide line ("Friday, Nov 13,
  in order: high 2:25 AM, low 5:30 AM, ..."), which the page's script turns
  into "Next low tide: 7:35 PM (0.0 ft), in 2 h 5 min." from the build's own
  times, then 0032's two questions, set smaller. Passed times are dimmed.
  Each day's chart comes before its table, the king-tide callout is
  shorter, a hairline sets off the printable sentences, and the header is
  one row on phones. `check_site.py` checks the line (DECISIONS 0038).
- A look of its own: a tide almanac on chart paper. Cream and navy, with
  a navy night chart in dark mode; serif headings and tabular numbers; the
  app icon's clock over a wave as the mark and `/favicon.svg`. High and low
  rows carry up and down triangles, every chart names its datum (feet above
  MLLW) with a dotted 0 ft line, and About gains "How to read a tide page",
  linked from every footer. Titles, H1s, descriptions and URLs are
  unchanged. The king-tide tables' rows are written without indentation,
  which takes the English page from about 117 KB to 98 KB with the same
  text (`docs/BRAND.md`).
- Twelve more station pages link to their printable 2027 tide calendars:
  Long Beach, Eureka, Ogunquit, Tybee Island, Fernandina Beach, Atlantic
  Beach, Old Orchard Beach, Wrightsville Beach, Newport, Myrtle Beach,
  Cape May and Lewes, added to `src/tidehours/copy/calendars.json` with
  the owner's listing ids. `/tide-calendars/` now lists 40 towns and 46
  listings (DECISIONS 0035).
- The station pages of Bar Harbor, Eastport, Homer, Provincetown, La Jolla
  and Monterey link to that town's printable 2027 year-of-tides poster in
  the Tide Hours shop on Etsy, after the calendar sentence and by the same
  rules; `src/tidehours/copy/posters.json` lists them. A new page,
  `/tide-calendars/`, lists every calendar and poster the station pages
  link to (28 towns, 34 listings), by state and town, each with a link to
  its station page and to its listing. It is in the sitemap, and the footer
  of every English page links to it. The page and the link exist only
  while a station page shows a calendar or poster link. The privacy page
  names the new page among the pages that link to Etsy. `check_site.py`
  checks the poster sentence, the page and the footer link
  (DECISIONS 0037).
- Fewer highs and lows that NOAA does not list. NOAA lists a high and a
  low less than two hours apart only when its own heights for them differ by
  0.100 ft or more; the engine removed such a pair only under 0.06 ft. It
  now also removes a pair less than 115 minutes and less than 0.095 ft
  apart, unless one of its neighbors is that close too. At Port Townsend,
  WA in 2027 the engine printed 12 tides NOAA does not list and now prints
  none, with all 1,387 of NOAA's matched. Measured against 110,591 NOAA
  tides at 178 stations: 610 fewer extra tides, and no NOAA tide newly left
  out. Some remain, listed with their causes (DECISIONS 0036).
- Station pages show sunrise, sunset, civil dawn and dusk, the moon's phase,
  moonrise and moonset for both days on the page, in the station's own time
  zone, and shade the night on the tide curve. All of it is computed at
  build time (NOAA Solar Calculator equations, Meeus for the moon) and
  checked against the U.S. Naval Observatory on 186 station-days at 22
  stations, 7 in Alaska: every time within 2 minutes, nearly all within 1.
  Days without one, as in Prudhoe Bay's polar night and midnight sun or a
  day the moon does not rise, say so in words, never with a stand-in time
  (DECISIONS 0019).
- The station pages of Bar Harbor (8413320), Half Moon Bay (9414131) and
  Garibaldi (9437540) link to that town's printable 2027 tide calendar in
  the Tide Hours shop on Etsy: one sentence, one plain link,
  `https://www.etsy.com/listing/ID`, until the calendar's year is over.
  `src/tidehours/copy/calendars.json` lists them (station id, listing id,
  year, title). The print shop's sentence on the About and king-tide pages
  names the calendars, and the privacy page names the Etsy links the build
  has. `check_site.py` allows that one link on those pages and checks the
  privacy section (DECISIONS 0035).
- Station pages carry a schema.org `Place` (the catalog's coordinates) and
  a `Dataset` for the two days shown, with NOAA CO-OPS credited as the
  source; the king-tide pages carry a `Dataset` for the season. Every page in the sitemap carries a
  `dateModified` equal to its sitemap lastmod. The About page links
  `/llms.txt` (DECISIONS 0034).
- Subordinate station pages are indexed and in the sitemap: 2,022 of the
  2,024, which takes the sitemap from 1,577 to 3,599 URLs. Each page now
  says which reference station NOAA predicts it from, how far away, and
  NOAA's published time and height corrections. The 2 whose corrections
  leave every time and high tide as the reference's (Cabrillo Beach and
  Great Diamond Island) stay noindex with a canonical link to the reference
  station's page. `check_site.py` checks the noindex and the canonical of
  every station page (DECISIONS 0033, superseding 0013's noindex).
- A high or low in the first 30 minutes of a GMT year (7:00 to 7:30 PM
  Eastern, 4:00 to 4:30 PM Pacific on New Year's Eve) now matches NOAA's
  published one. NOAA finds it with the old year's lunar-node constants; the
  engine used the new year's, which put Bar Harbor's 2028-01-01 00:09 GMT
  low at 00:07 and 0.465 ft against NOAA's 0.377 ft. Measured at 18 stations
  around the 2027 and 2028 new years; the tide curve is unchanged, as NOAA's
  is (DECISIONS 0031).
- A station's page can link to that station's printed tide-table booklet
  on Amazon. `src/tidehours/copy/booklets.json` lists the booklets on sale
  (station id, ASIN, year, title) and ships empty, which leaves the build
  byte for byte as it was. A listed station's page carries one sentence with
  one plain link, `https://www.amazon.com/dp/ASIN`, with no tag even when
  the affiliate switch is on, until the booklet's year is over; the privacy
  page says where it goes and the terms page names Amazon. `check_site.py`
  allows that one link on that one page and nothing else (DECISIONS 0030).
- A link to the Tide Hours print shop on Etsy, off by default. With the
  repository variable `PRINT_SHOP_URL` set to the shop's address, the About
  page and the English king-tide page each carry one sentence with one plain
  link, the privacy page says where it goes, and the terms page names Etsy.
  Unset, the build has no trace of it. `check_site.py --print-shop-url`
  fails the build if the link is missing, repeated, on another page or not
  the configured address (DECISIONS 0029).
- King-tide calendars open with the answer: "When are the king tides in
  Washington?", one line per month with the days and peak days. Their titles
  and descriptions name the places people search (Seattle, Puget Sound, the
  Oregon coast, San Francisco, San Diego). The king-tide pages define "king
  tide" as a popular, non-scientific name and link the three calendars
  under the lead, as does the home page. The sitemap's `lastmod` is now the
  date a page last changed, not the build date (DECISIONS 0028).
- The king-tide page's title names Washington, Oregon and California in
  full, and its description leads with the next dates and names Seattle,
  Puget Sound and the Oregon coast, the words people search with
  (DECISIONS 0025).
- Winter king-tide calendars by month for Washington, Oregon and California
  (`/king-tides/washington/`, `/king-tides/oregon/`,
  `/king-tides/california/`): each place's runs of predicted king tides from
  November 2026 to February 2027, with dates, Pacific times and heights above
  MLLW and MHHW. Linked from the king-tide pages, the three state pages and
  king-tide and nearby station pages (DECISIONS 0024).
- Region pages that shared a label now say which part they are, from
  NOAA's coordinates: "Outer Coast (north)" and "(south)" in Maine and South
  Carolina, "Gulf Coast (north)" and "(south)" in Florida and "Delaware River
  (north)" and "(south)" in New Jersey. Five St. John, Virgin Islands station
  names say "St. John", not "St. Johns". No URL changes (DECISIONS 0023).
- Station names are corrected for display: 40 NOAA misspellings backed by
  USGS GNIS names (Chickahominy, Sergius Narrows, Frederiksted), Spanish and
  Hawaiian diacritics (Mayagüez, Nāwiliwili), casing, punctuation and "St."
  slips, and four pairs of stations that shared a title. Station titles drop
  " | Tide Hours", then "today", when needed to fit in 60 characters. Region
  labels read as names ("East Coast", not "FLORIDA, East Coast"; "Hawaiian
  Islands"). No URL changes (DECISIONS 0020).
- Stations NOAA lists without a state are filed under a state: by a hand
  map for island stations (GU, AS, and new U.S. Minor Outlying Islands and
  Northern Mariana Islands pages), by the state their NOAA name ends in, or
  by their reference station's state, unless a border check rules it out.
  Tanapag Harbor, Saipan moves from GU to MP, and Apia (independent Samoa)
  leaves American Samoa and takes Samoa's time zone. Chelsea (Arthur Kill)
  is filed under New York. Ten western Aleutian stations now filed under
  Alaska use America/Adak, so their summer times are no longer an hour early. 186 stations change
  state, including Apra Harbor, Guam, Cape Hatteras and Key Largo; 11 stay on
  "Stations without a state". Names no longer repeat their state ("Apra
  Harbor, Guam", not "Apra Harbor, Guam, GU"). Old region pages send visitors
  to the new ones (DECISIONS 0018).
- Region pages that list only one or two stations (66 of 370, about 130
  words each, the same list their state page shows) carry noindex and are
  left out of the sitemap and lastmod.json. They keep their URLs and links;
  station and state pages are unchanged (DECISIONS 0022).
- The 12 U.S. Virgin Islands stations that NOAA codes PR (Cruz Bay, Magens
  Bay, Salt River Bay and others) are listed under the U.S. Virgin Islands,
  in America/St_Thomas, instead of on the Puerto Rico page. Station URLs are
  unchanged; the three `/states/pr/st-*-island/` region pages now send visitors
  to the matching `/states/vi/` region pages, which the stations join
  (DECISIONS 0017).
- Station pages label "Today" and "Tomorrow" from the station's own date
  when the page is read, not when it was built. Before dawn on the East
  Coast, and for most of the day in Guam, the page used to call yesterday
  "Today". Days that have passed are hidden, and when today is not on the
  page at all it says so in words. Without JavaScript the headings are
  plain dates.
- Amazon affiliate links for the English king-tide page, off by default:
  four tagged category searches after the method section with Amazon's
  disclosure, and matching privacy, terms and about lines, all only when
  `--amazon-tag` (repo variable `AMAZON_ASSOCIATE_TAG`) is set (DECISIONS 0016).
- The king-tide pages lead with the runs coming up: their title names the
  month and year ("King tides November 2026"), and the first section gives
  the dates by state and each place's highest tide with its local time and
  height, in English and Spanish. Station pages show their own run near the
  top, and WA, OR and CA stations within 15 miles of a king-tide station
  show the nearest one's run, labeled as that station's. Region, state and
  home pages link to the dates. All of it appears only while a run starts
  within 30 days or is under way, and all of it is computed (DECISIONS 0015).
- Each harmonic station's page states its type of tide (semidiurnal; mixed,
  mainly semidiurnal; mixed, mainly diurnal; or diurnal) with one plain
  sentence on what it means. It is computed from the station's own NOAA
  constants with the form factor (K1 + O1) / (M2 + S2) and NOAA's glossary
  thresholds: 1,230 of 1,232 harmonic stations. The two whose constants list
  no S2, and the subordinate stations, show none (DECISIONS 0014).
- Search engines are asked to index the 1,232 harmonic station pages and the
  hub pages, not yet the 2,024 subordinate station pages, which are near
  copies of their reference station's page. Those keep their URLs and links
  but carry `noindex,follow` and are left out of the sitemap and IndexNow.
  Reference station pages list the stations predicted from them, with the
  time corrections, and NOAA names in capitals ("SAN FRANCISCO") are shown
  as place names (DECISIONS 0013).
- A plain-language terms of use page at /terms/ (English, like the privacy
  and about pages), linked from every page's footer next to Privacy, with
  the link label in Spanish on the Spanish king-tide page. It names who runs
  the site, says in bold that the predictions are not for navigation, says
  they can be wrong or late, and sets California law. Not reviewed by an
  attorney.
- After each deploy, the pages whose HTML changed are announced to IndexNow
  (Bing and the other participating engines), so they are crawled sooner.
  The build writes `lastmod.json`, a SHA-256 per page, to compare with the
  live one; a failed announcement only logs a notice (DECISIONS 0011).
- The deploy role accepts GitHub's immutable OIDC subject for main, which
  this repository's tokens use (DECISIONS 0012).
- The daily build runs on a hosted runner, because the Mac runner is asleep
  at 4:20 AM Pacific and missed two days (DECISIONS 0010).
- First version: a page per NOAA tide prediction station (3,256) with today's
  and tomorrow's highs, lows and tide curve; state and region pages; the
  2026-27 West Coast king-tide pages in English and Spanish, computed rather
  than copied.
- The Tide Hours app's prediction engine, ported to Python, checked in
  `make verify` against NOAA's published predictions at 81 stations.
- Removes NOAA-style stands that the app's engine shows (DECISIONS 0004).
- GA4 hook, off by default. Sitemap, robots.txt, canonical URLs.
- Hosting as code (`infra/site.yaml`: S3, CloudFront, ACM, Route 53, the
  OIDC deploy role) and a deploy job in `publish.yml` (DECISIONS 0009).
