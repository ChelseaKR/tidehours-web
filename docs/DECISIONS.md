# Decisions

Owner decisions are marked **(owner, date)**. Everything else is a build
decision made while carrying them out, and can be changed.

## 0001: A website for Tide Hours at tidehours.com (owner, 2026-10-31)

Tide Hours gets its own site at tidehours.com. The owner checked the
trademark search and is buying the domain. This repository was private until
the owner made it public on 2026-11-12.

The product split:

- **Free on the web:** a page per NOAA tide prediction station with today's
  and tomorrow's highs and lows and a simple tide curve; state and region
  index pages; and the king-tide pages, moved here from chelseakr.com.
- **App only:** 7-day tables, favorites, widgets and offline use.

Every page links to the app, marked "Coming soon to the App Store" until it
is approved. Every page says the numbers are predictions, not observations,
not for navigation, and not a NOAA product, and credits NOAA.

## 0002: Compute at build time, not in the browser

Each page is rendered once a day with that day's numbers in the HTML.

- **Search:** the reason the site exists is to be found by someone typing
  "Monterey tide times". The answer has to be in the HTML that a crawler
  reads, not computed by a script after load. The title and description of
  every station page carry today's highs and lows.
- **Correctness:** one engine, in one place, tested against NOAA in
  `make verify`. A browser engine would be a third copy (after Swift and
  Python) running on every visitor's device and time zone setting.
- **Cost:** a full build of all 3,256 stations takes about 9 seconds on the
  Mac and writes about 54 MB in 3,741 pages, so a daily rebuild is cheap.
  The pages are static files with no server, no API and no per-visit compute.
- **The trade-off:** a page is only as fresh as the last build. Each station's
  "today" is its own local date at build time, every table is headed with its
  date, and a small script on the page says so if the visitor's date at the
  station is later than the page's. The build runs at 11:20 UTC, when every
  US station's local date is the same calendar day (American Samoa, UTC-11,
  has just passed midnight; the one UTC+12 station has not reached it).

## 0003: The app's engine, ported line for line

`src/tidehours/engine.py` is a port of the app's TideCore (`Astronomy.swift`,
`Constituents.swift`, `Prediction.swift`): the same Schureman arguments, node
factors at July 2, compound constituents, 6-minute search with bisection,
NOAA's subordinate method and the cosine curve between subordinate highs and
lows. The data file is the app's own `stations.json`, byte for byte
(docs/DATA.md). numpy vectorizes it; the formulas are unchanged.

## 0004: Stands, the one place the site differs from the app

Measured 2026-10-31 against a month of NOAA's published highs and lows at 81
stations: where the tide barely moves, the harmonic sum has a low and a high
minutes apart and a few thousandths of a foot apart. NOAA's tables leave
these pairs out; the app's engine (and so the app) shows them. At 14 small-
range Gulf and Caribbean stations the app's method produced 24 such events
in November 2026, at Galveston, Dog Island, Port Isabel, St. Louis Bay and
Charlotte Amalie among others.

The site removes a pair as a **stand** when a low and a high are less than
120 minutes apart and less than 0.06 ft apart, flattest pair first
(`engine.drop_stands`). The evidence for the thresholds: every pair NOAA
omitted was 7 to 125 minutes apart and up to 0.07 ft; the closest pairs NOAA
kept were 120, 122, 125 and 127 minutes apart (0.011 to 0.022 ft). There is
no rule that separates all of them, because near a flat peak our time and
NOAA's can differ by a few minutes, so 120 minutes, the edge of what NOAA
keeps, was chosen.

Subordinate stations: NOAA derives them from every reference high and low,
stands included (Christmas Bay, TX lists a low at 06:58 between two highs at
07:30 and 11:00 on 2026-11-13, the shifted image of a Galveston stand), so the
site shifts the reference's raw events and then removes the stands that
result at the subordinate station.

What remains, all listed in `tests/test_golden.py`: of NOAA's 8,406 highs
and lows, 8,366 match within 3 minutes and 0.05 ft, 39 are flat peaks
(within 15 minutes, and the tide at NOAA's minute within 0.01 ft), and one
is a flat double high where the site keeps the other peak. The site shows
three stands NOAA omits (pairs 121 and 125 minutes apart, and a subordinate
pair 99 minutes apart and 0.07 ft).

**For the app:** the app shows these stands today. Porting `drop_stands`
to TideCore is a recommended follow-up, so the app and the site agree
everywhere.

Update, 2026-11-11: the app made this change in ChelseaKR/tide-hours#2, so
the site and the app no longer differ here.

## 0005: States, regions and stations NOAA lists without a state

States come from the station bundle; regions are NOAA's own region names
from its tide prediction station list. 194 stations have no state in NOAA's
metadata. They are not assigned one by guessing from coordinates: they are
listed on "Stations without a state", grouped by NOAA's region. 32 stations
are missing from NOAA's region list; they are listed under "Stations without
a region in NOAA's list" on their state page, with no region page.

Station URLs are `/stations/<NOAA id>/`: stable when NOAA renames a station.

## 0006: King tides: computed, one season at a time

The king-tide pages use the app's ranking (ported from personal-site's
`king-tides-rank.mjs`) over the site's own computed highs, not NOAA's
published list, so the site depends on nothing but its committed data. The
test compares them to NOAA's published predictions (the old page's data):
the same days at all 31 stations, times within a minute, heights within
0.02 ft.

The season (`kingtides.SEASON_START`, 2026-11-01) and its copy (the
Coastal Commission's 2026-27 dates and El Niño note) are fixed, not rolled
by the clock: a new season is an edit to that constant and the copy, before
November each year. No test reads the wall clock, so the gate cannot go red
on a date.

The pages are in English and Spanish, as they were on chelseakr.com. The
rest of the site is English for now.

## 0007: Google Analytics hook, off until the owner supplies an ID

Following the portfolio's "GA4 everywhere" decision (2026-09-17) and Lake
Notice's implementation: `--ga4-id` (empty by default) adds the GA4 tag with
Global Privacy Control and Do Not Track respected, an opt-out button in the
footer, consent mode denied in the EEA, UK and Switzerland, and Google
signals and ad personalization off. The privacy page describes analytics
only when the ID is set, and says "collects nothing" when it is not.

The property is "Tide Hours" (properties/561756091, stream G-JCCFJNV1CV),
created 2026-10-31 with Lake Notice's settings: Pacific time, USD, Google
signals off, 14-month retention, `purchase` as a key event. Its ID is the
repository variable `GA4_MEASUREMENT_ID`.

## 0008: CI on the Mac runner; hosting is the owner's

`make verify` is the gate, run by `ci` on the runner chosen by the
`CI_RUNS_ON` repository variable (the portfolio's self-hosted Mac runners;
hosted when unset). The accessibility checks (axe-core and pa11y-ci over a
sample of pages, `tools/site-checks/run.sh`) run locally with `make
site-checks`; in CI they need Chrome, which the arm64 Mac runners do not
have, so `site-checks` runs on pull requests only, on a hosted runner, and
on a sample.

`publish` builds the whole site daily at 11:20 UTC, runs the build checks,
and deploys it (0009). A scheduled run is inert unless the repository
variable `PUBLISH_ENABLED` is `true`.

## 0009: Hosting: S3 and CloudFront in the tidehours account (owner, 2026-10-31)

The owner approved putting tidehours.com live on 2026-10-31. The site is
served from a private S3 bucket behind CloudFront in its own AWS member
account, `tidehours` (932775612205), per the portfolio's one-account-per-app
rule. All of it is one CloudFormation stack, `infra/site.yaml`
(infra/README.md). CloudFormation rather than CDK: this is a Python
repository, and one template needs no Node toolchain and no CDK bootstrap
resources in the account.

- **Pattern:** the same as chelseakr.com's `ChelseaStaticSiteStack`: Origin
  Access Control, a viewer-request function for www and directory indexes,
  a response-headers policy, the 404 page for 403 and 404, and a GitHub OIDC
  role that can only sync this bucket and invalidate this distribution.
- **Trust:** the role trusts `repo:ChelseaKR/tidehours-web:ref:refs/heads/main`
  only, with no GitHub environment (an environment would change that
  subject).
- **Who holds credentials:** `build` stays on the shared Mac runner with no
  AWS access; `deploy` runs on a hosted runner (about 2 minutes a day).
- **Caching:** pages change daily, so browsers keep HTML 10 minutes and
  CloudFront a day, and every deploy invalidates `/*` (one path, inside the
  free 1,000 a month). `style.css` is not fingerprinted, so an hour and a day.
- **Canonical URLs:** `/path` redirects to `/path/` (the form the canonical
  links and sitemap use), www redirects to the apex, http to https.
- **CSP:** enforced, not report-only. Scripts and styles allow
  `'unsafe-inline'` because the pages carry small inline scripts (the
  analytics guard and the stale-date note) and inline SVG curves. Network
  access is this site plus Google Analytics.
- **Not used:** a logging bucket and WAF (cost; the owner's brief).
- **Cost:** about $1.20 a month (infra/README.md), plus the domain.


## 0010: The daily build runs on a hosted runner (2026-11-02)

The scheduled publish failed on 2026-11-01 and 11-02 with "The self-hosted
runner lost communication with the server". The Mac was asleep on battery at
11:20 UTC (4:20 AM Pacific), so the `build` job on the Mac runner never ran
and the live tide tables went a day stale. The schedule can't move, because
11:20 UTC is the only hour when every US station's local date is the same day
(0002).

`build` now runs on `ubuntu-latest`. The build takes about a minute, about
45 hosted minutes a month, well inside the plan's free minutes. CI on pull
requests stays on the Mac runner (0008), since a missed CI run only delays a
merge and never leaves the live site stale.


## 0011: Announce new and changed pages to IndexNow after each deploy (2026-11-03)

ChatGPT search leans on Bing's index, and IndexNow is how a site tells Bing
(and the other participating engines) that a page is new or changed instead
of waiting for the next crawl. Trout Truck and Next Home Game have run the
same `indexnow.py` since 2026-10-23 and get HTTP 200 on their daily runs.

What changed is judged by each page's HTML, not the sitemap: every sitemap
`lastmod` is the build date, so it would call every page changed every day.
The build now writes `lastmod.json`, a SHA-256 per sitemap page, and the next
build compares its own with the live one. Measured on two builds a day apart
(2026-11-01 and 11-02): 3,256 of 3,741 pages differed (every station page,
because today's and tomorrow's tides are new), and the 485 state, home, about,
privacy and king-tide pages did not; a rebuild of the same day differed in
none. So a normal day announces about 3,256 URLs, under the 10,000 per
request limit, and the first deploy with this change announces every page
once, because there is no live `lastmod.json` yet.

`publish.yml` picks the list in `build`, before `deploy` replaces the live
site, and a separate `indexnow` job submits it only after `deploy` and its
live check succeeded. If the live manifest cannot be read, nothing is
announced. The script exits 0 on any problem and prints a notice, so there is
no `continue-on-error` (the standards ban it) and the deploy is never blocked.
The job holds no AWS credentials and no secret: the key file at the site root
is public by design, and only a tidehours.com build carries it. To stop
announcing, delete the `indexnow` job and the two IndexNow steps.

## 0012: The deploy role trusts GitHub's immutable OIDC subject (2026-11-02)

The first automated deploy failed with "Not authorized to perform
sts:AssumeRoleWithWebIdentity". This repository's OIDC tokens use GitHub's
immutable subject, which carries the owner and repository ids
(`repo:ChelseaKR@3114598/tidehours-web@1441166194:ref:refs/heads/main`), but
the role trusted only the legacy name form. `GitHubSubjects` now lists both,
and both name main only, so the scope is unchanged.

## 0013: Index the harmonic stations first; subordinate pages are noindex (2026-11-03)

Measured 2026-11-03, three days after launch. Search Console had downloaded
the sitemap (3,740 URLs, 0 errors) and listed 0 indexed, but URL Inspection
on 32 pages found 17 already indexed, all crawled that day, and 15 not yet
known to Google. Google was indexing the site page by page that day, so what
it was about to index mattered.

What it was about to index: 3,256 station pages from one template. Measured
on a full build, about 87% of the words on a median station page are words
that appear on at least half of all station pages; what differs is the name,
the numbers and the nearby list. 2,024 of the 3,256 are subordinate
stations, whose highs and lows are one of 91 reference stations' moved by
fixed minutes and scaled, so each is close to a copy of another page here
(the top reference has 149). 1,070 stations have another station within 2
miles. Trout Truck, a young domain with about 1,300 indexed template pages,
lost about 97% of its Google impressions in one sitewide re-rank on
2026-10-22 (growth/tt-google-drop-2026-11-03.md). Its cause is not
determined, but a young site made mostly of near-identical template pages
is the leading explanation.

So, for now:

- **Indexed:** home, about, privacy, terms, the king-tide pages, the 30
  state and 449 region pages, and the 1,232 harmonic station pages: 1,717
  pages, all in the sitemap.
- **Served but noindex:** the 2,024 subordinate station pages carry
  `noindex,follow` and are left out of the sitemap and `lastmod.json`, so
  IndexNow (0011) never announces them. They keep their URLs and canonical
  links, and are linked from their state and region pages and from their
  reference station's page.
- **Reference pages list them:** each harmonic page that NOAA uses as a
  reference lists the stations predicted from it, nearest first, with the
  published time corrections ("Santa Cruz, Monterey Bay, CA, 25 mi: high
  tide 6 min earlier"). That is real data a visitor can use, and it makes
  those 91 pages different from every other page.
- **Names:** 105 NOAA names are written in capitals (NOAA's convention for
  the long-running reference stations: "SAN FRANCISCO (Golden Gate)",
  "BOSTON", "HONOLULU"), which put capitals in the titles of the most
  searched pages. `catalog.tidy_name` writes those words as place names and
  keeps abbreviations (ICWW, USCG, N.J.). Display only: ids, URLs and the
  data file are NOAA's. The app shows NOAA's names as they are.

The cost: some well-known places exist here only as subordinate stations
(Santa Cruz, Tybee Light, East Pass (Destin), Daytona Beach Shores and
Ocean Beach, NJ), so those pages will not be found in search until the
rule changes. `site.indexable` is the one place to change it.

When to widen: when the indexed pages earn impressions for four straight
weeks without a sitewide drop, allow subordinate pages back, a state or a
named list at a time, and re-measure. Allowing a page back is a code change
that adds it to the sitemap and `lastmod.json`, so IndexNow announces it.

Superseded on 2026-11-12 by 0033: subordinate pages are indexed, except
the two whose corrections make them copies of their reference station's.

## 0014: Each harmonic station's type of tide, from its own constants (2026-11-04)

The 1,232 indexed station pages (0013) differ mostly in names and numbers. A
station's type of tide is a real fact that differs by station, is computed
from data already here, and tells a visitor what to expect: whether there are
two highs a day or one, and whether they are alike.

**Definition.** The form factor F = (K1 + O1) / (M2 + S2), the sum of the
amplitudes of the two main daily constituents over the two main twice-daily
ones. NOAA CO-OPS's Tide and Current Glossary, under "type of tide"
(quantitative classification after Dietrich): under 0.25 semidiurnal; 0.25
to 1.5 mixed, mainly semidiurnal; 1.5 to 3.0 mixed, mainly diurnal; over 3.0
diurnal. The page shows F to 2 decimals and classifies that shown value, so the number and the label never disagree (0.2466 shows
as 0.25 and is mixed). At the edges: 0.25 and 1.5 belong to the class above,
3.0 to mixed, mainly diurnal.

**Only where the data has it.** The amplitudes are the station's NOAA
harmonic constants in `stations.json`. A station gets a type only when K1,
O1, M2 and S2 are all listed and M2 + S2 is positive; nothing is estimated.
Of the 1,232 harmonic stations, 1,230 qualify: 313 semidiurnal, 641 mixed and
mainly semidiurnal, 107 mixed and mainly diurnal, 169 diurnal (data
retrieved 2026-10-24). Two list no S2 (8653244 Pungo River, NC and 8773896
Shoalwater Flats, TX) and show no type. Subordinate stations have no
constants of their own and show none; they are noindex anyway.

**On the page:** a short "Type of tide" section with one plain sentence on
what it means and the form factor with the thresholds. It says this is the
usual pattern and that each day's highs and lows are the ones to go by.
`scripts/check_site.py` checks every station page shows exactly the
computed type, or none, with a negative control in the tests.

**For the app:** display only; the prediction method is unchanged. The app
does not show a type of tide.

## 0015: Lead with the king tides coming up, and link to them in season (2026-11-04)

People search for king tides by place and month ("king tides Seattle
November 2026") in the days before a run. The king-tide pages opened with
the Coastal Commission's text and listed each station's whole season far
down the page, under a title that named only "2026–27".

**What counts as coming up.** A station's next run is the first of its
computed runs (0006) that has not ended on the build day, in Pacific time
(every king-tide station is on Pacific time; `kingtides.season` refuses one
that isn't). It is coming up when it starts within `kingtides.LEAD_DAYS`
(30) days or is under way. Built 2026-11-04, all 31 stations' next runs are
coming up: Nov 23 to Dec 1, 2026, peaking Nov 25 to 27 (Washington's Puget
Sound stations run latest). Measured over the season, the set is empty from
2027-02-25 to 2027-05-04 and from 2027-08-04 to 2027-09-27, and then nothing
below renders.

**While runs are coming up:**

- **King-tide pages (English and Spanish):** the title names the month and
  year ("King tides November 2026: WA, OR and CA dates and times"; "Mareas
  reales (king tides) noviembre de 2026") and the description the dates. The
  first section after the lead gives the dates, one line per state, and a
  table of each place's run, highest tide with its local time, and height.
  The "prediction, not a flood forecast" warning moved up to follow it. A
  station with no run coming up is left out of the table, and the page says
  how many are left out.
- **Station pages:** a king-tide station shows its run near the top, in
  place of the section lower down. A WA, OR or CA station within
  `kingtides.NEAR_KM` (15 miles) of a king-tide station shows the nearest
  one's run, named and with its distance, and says these are that station's
  predictions, not this one's. 212 stations get that link (54 harmonic),
  plus the 31.
- **Region pages** list the king-tide stations nearest their stations, and
  the WA, OR and CA state pages and the home page give the dates.

The months in a title are each run's peak month, or the build month for a
run still under way after its peak, so on Nov 28 the title reads "November
and December 2026" while Seattle's run lasts.

**Still computed, still pinned.** Every date, time and height is the
engine's (0006); nothing is copied from another site, and no affiliate
links are added. Which run is "next" depends on the build day, as the
station pages' king-tide line already did, and tests pass the day in, so
the gate does not read the wall clock. `scripts/check_site.py` recomputes
the runs coming up for the day the page was built (`data-kt-today`) and
checks both king-tide pages' tables and titles, and every station page's
link or its absence, with a negative control in the tests.

**For the app:** nothing changes. The app does not show king tides yet.

## 0016: Amazon affiliate links on the English king-tide page, off by default (2026-11-04)

The owner approved a small affiliate test on 2026-11-02: Phase 1 only, four
Amazon links on `/king-tides/` in English, built with the switch off and
turned on no earlier than 2026-12-01, and only if Gate A passes (indexing
and impressions thresholds, kept in the owner's growth notes). The expected
money is cents a season; the point is the Associates account's qualifying
sales count, not revenue. Don't expand it without new data.

**The switch.** `Config.amazon_tag` (`--amazon-tag`, the repository
variable `AMAZON_ASSOCIATE_TAG` in `publish.yml`) is empty by default, and
empty means off: the build is byte-identical to the build before this
change, with no Amazon link, no disclosure, and the privacy, terms and about
pages unchanged. The CLI accepts only a tracking ID shaped like
`tidehours-20` (`^[a-z0-9][a-z0-9-]*-2[0-9]$`, matched in full). Switching
on means setting the variable to the Associates tracking ID `tidehours-20`
after the owner adds tidehours.com to the Associates website list and
creates that ID. The kill switch is emptying the variable: the next daily
build removes every link. Turning it on or off changes the HTML of the
English king-tide, privacy, terms and about pages, so IndexNow (0011)
announces those four; that is expected.

**Where.** Website only: never in the iPhone app, a widget or an email.
Only the English king-tide page; the Spanish page, station, state, region,
home and about pages get no links. The block comes after the method
section, whose last paragraph is the app line, so the page's answer, method
and app come before Amazon.

**What.** Four plain category searches, `https://www.amazon.com/s?k=<terms>&tag=<tag>`
built with `urlencode`, with no redirect, shortener or script rewriting:
phone tripod, waterproof phone pouch, rubber boots (`waterproof rubber
boots`), rain jacket. They fit the Coastal Commission's King Tides Project,
which asks for shoreline photos at these tides, in rain season. No brand,
price, rating, image, "best" or "deal": Amazon's Program Policies allow
prices only from its product APIs, and searches avoid naming products.
`rel="sponsored nofollow noopener"` follows Google's guidance on paid links.
Nothing implies safety, flood protection, prediction or navigation.

**Excluded.** A tide clock: it follows the 12 h 25 min semidiurnal cycle,
and every king-tide station is a mixed tide (0014), so it drifts from the
real highs and lows. That is a prediction claim the page cannot stand
behind, and it competes with the app. Also excluded: headlamps (they read
as gear for walking out at night), traction footwear, life jackets, radios,
sandbags or flood barriers, printed tide tables, charts and GPS (safety,
flood or navigation implications, or they compete with the app).

**Disclosure.** Amazon's required sentence, byte for byte ("As an Amazon
Associate I earn from qualifying purchases."), sits in the paragraph right
before the list, with a plain statement that the links earn a commission
and that neither NOAA nor the California Coastal Commission endorses them.
When on, the privacy page says "no display ads" instead of "no ads" and has
an "Affiliate links" section (`/privacy/#affiliate`); the terms page names
Amazon among the trademarks; the about page points to Privacy.

**Analytics.** When GA4 is on (0007), a click on one of these links sends a
`gear_click` event with its placement, link type and host only, read from
data attributes, never the link's address, so the tracking ID and search
terms never reach Google. The handler runs after the Global Privacy
Control, Do Not Track and opt-out guards, and is rendered only on the page
that has the links.

**Checked.** `scripts/check_site.py --amazon-tag` fails the build if, with
no tag, "amazon" appears anywhere; or, with one, a link appears outside the
English king-tide page, before the end of the method section, without the
configured tag or the three `rel` values, in JSON-LD, the sitemap,
robots.txt or lastmod.json, or without the disclosure right before it.
`tests/test_affiliate.py` covers both states with negative controls.

## 0017: U.S. Virgin Islands stations are listed under VI, not PR (2026-11-05)

NOAA's station metadata (the mdapi station record's `state` field, and so
the app's `stations.json`) codes 12 U.S. Virgin Islands stations PR:
9751082, 9751084, 9751219, 9751274, 9751389, 9751417, 9751419, 9751472,
9751561, 9751574, 9751693 and 9751749. Each was checked on 2026-11-05: its
coordinates are on St. Croix, St. John or St. Thomas, and NOAA's region for it
is "St. Croix Island", "St. Johns Island" or "St. Thomas Island". The site
listed them on the Puerto Rico page.

`catalog.territory` lists any station in one of those three NOAA regions,
and any station NOAA codes VI, under VI with the time zone
`America/St_Thomas`. It is the same clock as `America/Puerto_Rico` (UTC-4,
no daylight saving time), so no prediction or time changes; the station page
names the islands' own zone. The data files are not edited: `stations.json`
is copied byte for byte from the app's bundle, so the root fix belongs in the
app's pipeline (ChelseaKR/tide-hours, `pipeline/build_bundle.py`), and until
then this is a difference between the site and the app.

URLs: station pages stay at `/stations/<id>/`. The state page `/states/vi/`
and its three region pages already existed and are in the sitemap; the
moved stations join them. `/states/pr/st-croix-island/`,
`/states/pr/st-johns-island/` and `/states/pr/st-thomas-island/` were in
the live sitemap, so they must not 404. The site is static files on S3
behind CloudFront, whose one viewer-request function handles only www and
trailing slashes, and changing it is an AWS change. So each old path is
built as a stub (`site.MOVED_REGIONS`, `moved.html.jinja`): a meta refresh,
`rel=canonical` to the VI page, a plain link, and noindex, so it is out of
the sitemap and lastmod.json. A stub is built only when its VI page is. `tests/test_site.py` checks that no
station NOAA codes VI, no pinned station, and no station inside the islands'
bounding box is listed under PR.

## 0018: File stations NOAA lists without a state by their reference station (owner, 2026-11-05)

Supersedes the "no guessing" part of 0005. 194 stations have no state in
NOAA's metadata (checked again against the mdapi station list on
2026-11-05): 188 subordinate stations and 6 harmonic ones. They were all on
"Stations without a state", including Guam's reference station (Apra
Harbor), Cape Hatteras, Ocracoke Inlet and Key Largo. The owner chose to
file them from NOAA's own data, not from coordinates. `catalog.file_state`
takes the first of these that applies:

1. **A hand map from NOAA's station names**, `catalog.TERRITORY_STATES`:
   Apra Harbor and Pago Bay are GU; Pago Pago is AS; Johnston Atoll, Midway
   (Sand Island) and Wake Island are UM, the U.S. Minor Outlying Islands;
   Saipan Harbor, Tinian, Rota and Pagan are MP, the Northern Mariana Islands.
   UM and MP are new state pages. `catalog.PLACE_STATES` adds Chelsea
   (TEC1645, Arthur Kill), which is on Staten Island, NY, though its
   reference station, Sandy Hook, is NJ.
2. **The state the NOAA name ends in** ("Clifton Beach, Smith Point, Md.",
   "Harrington Point, Wash."), from `catalog.STATE_NAMES` and the older
   abbreviations in `catalog.STATE_ABBREVIATIONS`. It comes before the
   reference station's: Harrington Point is predicted from Astoria, OR.
3. **The reference station's state**, after that station's own state is
   settled (so a reference in a U.S. Virgin Islands region gives VI, 0017).

Rules 2 and 3 are vetoed when the station's coordinates are across an
obvious border from the state (`catalog.BORDERS`): the 49th parallel and Juan
de Fuca (WA and British Columbia), Dixon Entrance and Pearse Canal (Alaska
and British Columbia), 42°N (CA and OR), the Columbia (OR and WA), the
St. Marys and Savannah rivers, Little River Inlet (SC and NC), the Pearl
River (LA and MS), the District of Columbia's box, and the line between Guam
and the Northern Mariana Islands. The checks are coarse on purpose. Every
station NOAA itself codes with a state passes its state's checks, except
Tanapag Harbor, Saipan (1633227), which NOAA codes GU. A vetoed station keeps
no state; it is not moved to the neighbor, because that would be a guess
from coordinates.

Two stations NOAA codes wrongly are corrected (`catalog.STATE_CORRECTIONS`):
Tanapag Harbor is MP, not GU, and Apia (1778000) is in independent Samoa,
not American Samoa (AS), so it has no state here. Apia also takes Samoa's
own time zone, `Pacific/Apia` (UTC+13), instead of American Samoa's
UTC-11 from NOAA's offset: same clock time, one day later. Its predictions,
which are in UTC, do not change.

Region names: NOAA puts Apra Harbor and Pago Bay in "Northern Marianas
Islands", Johnston Atoll and Midway in "Hawaiin Islands" and Wake in
"Marshall Islands". Those five are listed under their own island's name
(`catalog.REGION_CORRECTIONS`): Guam, Johnston Atoll, Midway Islands and
Wake Island.

Names: a station's display name no longer repeats its state. When the name
already ends in the state's name or abbreviation, the code is not appended
("Apra Harbor, Guam", "Burlington, N.J.", not "Burlington, N.J., NJ"), and
"Wake Island (U.S.)" drops "(U.S.)" before its UM code. This changes 93
station names, 86 of them NOAA-coded stations, most on the Delaware and Potomac
rivers. Words inside a name are left alone ("N.C. State Fisheries, NC").
Rewriting names more broadly is left for a later change.

Result: 186 stations change state from main: 184 of the 194 (11 by the hand
maps, 4 by name, 169 by reference station) plus the two corrections. 11
stations are on "Stations without a state": Apia, Wales Island (British
Columbia), 4 Oregon stations predicted from Crescent City, CA, and one each
on the GA/SC, SC/NC and LA/MS lines and two on the FL/GA line. The list is
pinned in `tests/test_site.py`, with a negative control that drops the border
checks and sees Wales Island land on the Alaska page. The golden sample
gained six NOAA-compared stations so it still covers every state
(docs/DATA.md).

Each filed or corrected station's page says what NOAA's list says and why it
is listed where it is. Time zones: each station keeps the zone in the bundle,
except Apia (above) and the ten western Aleutian stations now filed under AK
(Kiska, Attu, Amchitka and others). The bundle gives them `Pacific/Honolulu`
from NOAA's UTC-10 offset, which has no daylight saving time, so their summer
times were an hour early. They take `America/Adak` (`catalog.ALEUTIAN_TZ`),
as the app already does for stations NOAA codes AK. URLs: station pages stay at
`/stations/<id>/`. Each region page whose stations all moved, by NOAA's own
state and region for them, is built as a noindex stub (`site.moved_regions`,
`moved.html.jinja`). If the region moved whole, the stub sends visitors to its
new page, as in 0017. If it split, the stub does not pick one part: it lists
each new region page with the stations it holds, with no redirect and its
own canonical URL. NOAA's "Hawaiin Islands" split into Johnston Atoll and
Midway Islands; "Northern Marianas Islands" (without a state) into Guam and
the Northern Mariana Islands; and the stateless "Columbia River" stations into
Oregon and Washington. A region that still has a station keeps its page.

The data files are not edited. The same rules belong in the app's pipeline
(ChelseaKR/tide-hours, `pipeline/build_bundle.py`); until then this is a
difference between the site and the app.

## 0019: Sunrise, sunset, twilight and the moon on station pages, computed (2026-11-05, finished 2026-11-12)

Each station page's two days (today and tomorrow, as now; DECISIONS 0001's
free-web line is unchanged) carry one line: sunrise and sunset, civil dawn
and dusk, the moon's phase with the share of it lit, and moonrise and
moonset, all in the station's own time zone. For example: "Sunrise 6:40 AM,
sunset 5:07 PM. Civil dawn 6:12 AM, civil dusk 5:34 PM. Moon: waning
crescent, 12% lit at noon. Moonrise 3:06 AM, moonset 3:06 PM." The day's
tide curve shades the hours the sun is down (`aria-hidden`, like the rest of
the drawing; the line carries the facts).

**Computed, not fetched (0002).** `src/tidehours/sky.py` has no data file and
makes no request. Sunrise and sunset use NOAA's Solar Calculator equations
(NOAA GML, after Meeus) at the station's latitude and longitude, with the
sun's center at -0.833 degrees, the U.S. Naval Observatory's definition;
civil dawn and dusk are the sun's center at -6 degrees, also USNO's. The
altitude is sampled every minute from the station's local midnight to the
next, in its IANA zone, so a daylight saving day has 23 or 25 hours, and
each crossing is interpolated between two samples. The moon uses the main
terms of Meeus chapter 47 and the phase angle of chapter 48. The share lit is
at local noon. The phase name follows USNO's convention: new or full moon
when the share rounds to 0% or 100%, a quarter at 50%, otherwise waxing or
waning, crescent or gibbous. A primary phase whose instant falls on the day
is named with its local time ("full moon at 6:53 AM"). Moonrise and moonset
turn the same series into right ascension and declination, take the
station's local sidereal time (Meeus 12.4), and put the moon's center at a
geocentric altitude of 0.7275 times its horizontal parallax less 0.5667
degrees (Meeus 15): the upper limb on the horizon after refraction, as USNO
defines them. A subordinate station uses its own position, not its
reference station's.

**Absence is words.** A day the sun does not rise says "The sun does not
rise on this day (polar night)." A day it does not set says "The sun does
not set on this day (midnight sun)." A day with only one of them names the
missing one ("No sunrise on this day."). The same holds for civil twilight
("It does not get darker than civil twilight on this day." or "No civil
twilight on this day: the sun stays more than 6° below the horizon.") and
for the moon, which skips a moonrise or a moonset about once a month
everywhere ("No moonrise on this day.", "The moon is up all day.", "The
moon does not rise on this day."). No page ever shows a stand-in time. At
Prudhoe Bay (9497645) the sun stays down from November 23 to January 18 and
up from May 15 to July 28 in the fixture years.

**Checked.** `tests/fixtures/usno-sky-2026.json` holds USNO's
`api/rstt/oneday` answers for 186 station-days: 22 stations covering every
time zone in the catalog and latitudes from Pago Pago (14°S) to Prudhoe Bay
(70°N), 7 of them in Alaska (Guam, Pago Pago, Wake, Adak, Shemya across the
date line, Puerto Rico, the Virgin Islands, Hawaii, the Arctic), on 7 dates
(both ends of US daylight saving time, a new moon, a full moon, both
solstices), plus 32 days at Prudhoe Bay on both edges of polar night and the
midnight sun. Fetched by hand with `scripts/fetch_sky.py` (aa.usno.navy.mil
has no robots.txt, 404 on 2026-11-05 and 2026-11-12; requests a second
apart, with `ID=` and a User-Agent that name the site). First fetched
2026-11-05 with sunrise and sunset only; fetched again 2026-11-12 for
twilight and the moon, when every earlier value came back the same except
Shemya's two summer-time days, which moved with 0018's zone change.
Measured on 2026-11-12: all 350 sunrises and sunsets are within 2 minutes
of USNO's (348 within 1; the two are grazing days at Prudhoe Bay); all 334
civil dawns and dusks and all 310 moonrises and moonsets are within 1
minute; the days without one are exactly USNO's; and the phase name, the
share lit and the 55 primary phases on those days match. `tests/test_sky.py`
holds 2 minutes for every time. On a daylight saving day USNO's day (24
hours at the noon offset) and the station's (23 or 25) differ by an hour,
so the moon test compares where they overlap. `scripts/check_site.py`
recomputes each station page's line for both of its days and fails the
build if it is missing, different, or shows "00:00"; negative controls in
`tests/test_sky.py` remove the line, replace polar night with a "00:00"
sunrise, and move a sunrise, a civil dusk, a moonrise and the moon's phase,
and assert the check fails each time. USNO is a test oracle only: its values
are not shown on the site or redistributed.

**Not checked against "12:00 AM".** A real sunset or moonrise can fall at
12:00 AM, so the gate does not ban that text; it compares every line with
the computed one instead, which catches a stand-in time.

**Time zones.** Times use `Station.tz`, so they follow whatever zone the
catalog gives a station, including 0018's `America/Adak` for the western
Aleutians.

**Reuse.** `sky.sun_times(lat, lon, tz, date)` returns the day's sunrise and
the sunset after it as POSIX seconds, or None, the same contract as
`lowtides.sun_times` on the `feat/low-tides` branch (DECISIONS 0021 there),
which carries its own copy of the solar equations because this module was
not on `main` yet. Once both merge, low-tides should call this one and drop
its copy, so the site has one sun.

**Differences from the app.** The app (ChelseaKR/tide-hours) does not show the
sun or moon yet. When its 7-day view adds them, it should port this method
and the same fixture, or record a difference here.

**Not done.** Nautical and astronomical twilight, the moon's transit, a
tide-movement line ("Rising until 12:30 PM"), and anything beyond the two
days on the page.

## 0020: Correct NOAA's station names for display, and fit titles in 60 characters (owner, 2026-11-05)

(0019 is reserved for another branch.) An audit of every station page
(2026-11-05) found NOAA spelling and punctuation slips in the names, lost
diacritics, two pairs of indexed stations with the same title, and 380 of
the 1,232 indexed titles over 60 characters, where search results cut them
off. The owner chose the recommended fix for each:

- **Names** (`tidehours/names.py`, applied after `tidy_name`): 88 stations,
  each entry pinned to the exact name NOAA gives now, so a refresh that
  changes the name drops the correction and fails `tests/test_names.py`.
  - 40 misspellings, each backed by the USGS GNIS official name of a
    feature near the station ("Chicahomny" to "Chickahominy", "Serguis" to
    "Sergius", "Fredericksted" to "Frederiksted"). For Beacon (8518934),
    GNIS has no "Flushkill", so the station takes NOAA's harmonic-constants
    name, "Beacon, Hudson River".
  - Spanish diacritics for 5 Puerto Rico names (Peñuelas, Guánica, Boquerón,
    Bahía Salinas, Mayagüez) and Hawaiian ʻokina and kahakō for 13 Hawaii
    stations (Nāwiliwili, Hanapēpē, Waiʻanae and others), as GNIS writes
    them. Names GNIS does not confirm are left alone.
  - 12 casing or truncated words ("Myrtle beach", "Vineyard Hvn Hbr",
    "Deception Pass St. Park", where St. is State), 4 punctuation slips
    ("Brighton Beach. May River", "St, Croix", a period after a full word),
    and 8 names written "St." for Saint ("Port Saint Joe", "St Croix").
  - 6 names that told no two stations apart, with NOAA's own current name or
    region for each: "Freeport" (8772440) next to "Freeport Harbor"
    (8772471), "Anchor Point, Cook Inlet" and "Anchor Point, Wrangell
    Narrows", "Little Torch Key", and "Tinicum National Wildlife Refuge 3"
    and "4". No two station pages now share a title.
- **Titles:** the longest of "{name} tide times today | Tide Hours", "{name}
  tide times today" and "{name} tide times" that fits in 60 characters
  (`site.station_title`). `og:title` follows; the H1 and description do not
  change. 410 of the 1,232 indexed titles change (55 of them because the
  name changed); 5 indexed titles stay over 60 at 61 to 64 characters.
- **Region labels** (`site.region_label`): NOAA's region names out of
  capitals, without its page-break "-cont." and ", etc.", without a leading
  state part on that state's own pages ("FLORIDA, East Coast" is "East
  Coast" on the Florida page), and with NOAA's typos fixed ("Hawaiin
  Islands", "St. Johns Island" for St. John, and "western shore" in step
  with "Eastern Shore"). Rename only: no regions merge, so Maine and South
  Carolina each show two "Outer Coast" regions, and Florida two "Gulf Coast"
  and New Jersey two "Delaware River", as NOAA splits them.
- **URLs do not change.** Station pages stay at `/stations/<id>/`, and a
  region page's path is still made from NOAA's region name.

The state that a name ends in ("Bladensburg, Md.") is still handled by 0018.
The same corrections belong in the app's pipeline (ChelseaKR/tide-hours);
until then this is a difference between the site and the app.

## 0022: Region pages of one or two stations are noindex (2026-11-05)

Measured 2026-11-05 with Search Console URL Inspection
(growth/indexing-gaps-2026-11-05.md): 11 of 14 well-known harmonic stations
(San Francisco, the Battery, San Diego, Seattle, Honolulu and others) were
still unknown to Google five days after the domain went live, and Google
reaches station pages through state and region pages. Meanwhile some region
pages carry about 130 words: `/states/md/tred-avon-river/` and
`/states/pa/schuylkill-river-pennsylvania/` each list two stations. A region page is
a heading and a list of its stations, and its state page shows the same
heading and the same list, so a one- or two-station region page is a
near-empty copy of part of its state page. On the full catalog, with the
stations filed by 0018, 66 of the 370 region pages list one or two
stations (127 of 446 before 0018).

So `site.region_indexable` asks for at least `site.REGION_MIN_STATIONS`
(3) stations. A smaller region page is still built at its URL, linked from
its state page and followed, with its own canonical, but carries
`noindex,follow` and is left out of the sitemap and `lastmod.json`, so
IndexNow (0011) does not announce it. `scripts/check_site.py` fails the
build if a region page's noindex does not match the rule.

What does not change: every station page keeps its own rule (0013), so a
harmonic station in a small region is still indexed and is linked from its
state page. State pages stay indexed, including the shortest territory
pages (`/states/as/`, `/states/gu/`, `/states/dc/`): the home page links
only state pages, so a state page is the one path to its stations, and
American Samoa has no region page at all. No template changes.

When to revisit: when region pages are filed differently, the count
changes on its own. If a small
region page starts earning impressions anyway, or the station pages are
indexed well, lower the threshold and re-measure.

## 0023: Tell apart the region pages that 0020 left with one label (owner, 2026-11-05)

(0021 and 0022 are reserved for other branches.) 0020 renamed region labels
without merging regions, so four states each showed two region pages with
the same label and title: Maine and South Carolina "Outer Coast", Florida
"Gulf Coast" and New Jersey "Delaware River". In each pair NOAA's own names
differ only by its page-break "-cont." ("MAINE, outer coast" and "MAINE,
outer coast-cont."), which says "continued", not where. The owner chose to
tell them apart with NOAA's own detail, and geography only where NOAA's
data supports it:

- **North and south, from NOAA's coordinates** (`site.tell_apart`). In all
  four pairs every station of one part is north of every station of the
  other, so the parts read "(north)" and "(south)", in NOAA's own style for
  qualifiers ("(inside)", "(outside)"). Maine's Damariscove to Friendship
  Harbor part is north of its Seapoint to Pine Point part; South Carolina's
  North Inlet to Little River part is north of its Edisto to Folly Creek
  part; Florida's Indian Rocks Beach to Panhandle part is north of its Cape
  Sable to Venice Inlet part; and New Jersey's Mantua Creek to Trenton part
  is north of its Stow Creek to Oldmans Creek part. "Upper" and "lower" are not used: "Upper Delaware" names
  the non-tidal river above Port Jervis. If a refresh gives two parts that
  overlap north to south, or three parts with one label, the build stops.
- **URLs do not change.** The pages stay at NOAA's region paths
  (`maine-outer-coast-cont/` and so on).
- **St. John station names.** Five Virgin Islands stations that NOAA's
  bundle calls "St. Johns" now say "St. John", like the region label: GNIS
  names the island "Saint John" and has no "Saint Johns" on it, each
  station's named feature is on it within 0.7 km, and NOAA's own current
  names write "St. John" or "St John" for two of them. That makes 45 GNIS
  misspellings and 93 name corrections, and "Leinster Point, Leinster Bay,
  St. John Island, VI tide times" now fits in 60 characters, leaving 4
  indexed titles over 60.

`tests/test_names.py` checks that no two region pages in a state share a
label or a title, and that without `tell_apart` the four pairs come back.

## 0024: A winter king-tide calendar for each state, by month (2026-11-05)

People plan king-tide visits by month and place ("Washington king tides
December 2026"). The king-tide page lists each station's whole year, and its
summary shows only the runs within 30 days (0015), so on November 5 nothing
on the site named the January or February dates in one place.

**Pages.** `/king-tides/washington/`, `/king-tides/oregon/` and
`/king-tides/california/`, in English (the Spanish king-tide page links to
them, marked as English). Each lists, for November 2026 through February
2027 (`kingtides.CALENDAR_FIRST` and `CALENDAR_LAST`), the runs from 0006
whose highest tide falls in that month, filed under that month: place,
days, highest tide with its Pacific time, height above MLLW and height above
MHHW, with the MHHW epoch from the committed datums (1983–2001 for all 31).
The runs are the same objects as on the king-tide page, so the two cannot
disagree; nothing is copied from another site and nothing is new data.

**Absence.** A month in which no station in the state has a run is still
listed and says in words that no run of the year's highest tides peaks then,
and that this is not a prediction of no high tides (California's February
2027). A month in which some stations have none says the others' high tides
are predicted, but lower than the peak of each of their runs on the page.
The count is of stations, not runs: some Washington stations have two
December runs.

**Pinned, not rolled.** Like 0006, the window is a constant edited once a
season; no run is hidden or marked as past by the build date, so the pages
change only when the data does. Runs that have ended stay listed under their
month.

**Links.** The king-tide pages (under each state's heading), the WA, OR and
CA state pages (always, not only in season), each king-tide station's page,
and each station page that shows a nearby king-tide station's run (0015).
Region and home pages are unchanged. Structured data is a plain `WebPage`
about the state; no `Event` markup, because a predicted tide has no
organizer, place or tickets and the rich result would overstate it.

**Checked.** `scripts/check_site.py` recomputes each state's calendar and
compares every row (`data-kt-cal`), the list of months, and the sentence for
each empty month; `tests/test_king_calendar.py` checks Seattle's February run
against Washington Sea Grant's table and California's peaks against the
Coastal Commission's dates, with a negative control for the check.

**For the app:** nothing changes.

## 0025: Name the states in full in the king-tide page's title (2026-11-07)

(0019 and 0021 are reserved for other branches.) Search Console for
sc-domain:tidehours.com, Oct 10 to Nov 7, 2026 (data from Nov 3 on): 289
impressions, 0 clicks, average position 33.6. The English king-tide page had
84 of 306 page impressions at an average position of 8.1, the only page with
real volume on Google's first page. Its queries name a month or a place in
full and ask when: "king tides november 2026", "when are the king tides this
year", "king tides oregon 2026 schedule", "king tides puget sound 2026",
"king tides seattle 2026", "washington state king tides 2026". The title said
"WA, OR and CA", and the description led with "West Coast" and "Bellingham to
San Diego".

- **Title (in season):** "King tides {months}: Washington, Oregon and
  California" (54 characters for "November 2026", under 0020's 60), in place
  of "King tides {months}: WA, OR and CA dates and times". The months still
  come from 0015, and `scripts/check_site.py` still checks them.
- **Title (out of season):** "King tides 2026–27: Washington, Oregon and
  California dates".
- **Description (in season):** answer first: "The next West Coast king tides
  are {range}: the peak day, local time and height at {count} NOAA stations,
  from Seattle and Puget Sound to the Oregon coast and San Diego." Seattle,
  Tacoma, Olympia and five Oregon coast stations are on the page, so each
  name is something the page has.
- **Not changed:** the Spanish page (no Spanish queries yet), the H1 and
  body (the dates already lead, 0015), and station and region titles. Station
  pages averaged position 40 to 100, beyond Google's second page, where a
  title cannot earn a click; their fix is time and links, not copy.

At position 8 an 84-impression sample would expect about one to three
clicks, so 0 clicks is weak evidence on its own. Recheck the page's
click-through rate after the Nov 23 run.

**For the app:** nothing changes.

## 0028: King-tide pages answer the winter searches first; sitemap lastmod is the date a page changed (2026-11-09)

(0026 and 0027 are reserved for other branches.) Search Console for
sc-domain:tidehours.com, Aug 10 to Nov 7, 2026 (data from Nov 3 on): the
English king-tide page had 112 impressions, 1 click, average position 8.3,
the only page with real volume. Its named queries ask when, by month or
place: "king tides november 2026", "when are the king tides this year",
"king tides oregon 2026 schedule", "king tides puget sound 2026", "king
tides washington coast 2026", "washington state king tides 2026", "king
tides december 2026", "king tides seattle 2026". The three state calendars
(0024) had no impressions yet. Every sitemap `lastmod` was the build date, so
the king-tide pages claimed a change every day though their HTML had not
changed.

- **State calendars, title and description:** named for the places on
  them that people search ("Washington king tides 2026–27: Seattle, Puget
  Sound, coast"; "Oregon king tides 2026–27: coast schedule by month,
  Nov–Feb"; "California king tides 2026–27: San Francisco to San Diego"),
  from `kingtides.CALENDAR_SEARCH`. Every place named is a king-tide
  station's place or its catalog region (Puget Sound is Seattle's, Tacoma's
  and Olympia's region; San Francisco Bay is Golden Gate's, Alameda's and
  Redwood City's), checked by `tests/test_king_calendar.py`, with a
  negative control. Titles stay within 60 characters (0020).
- **Answer first:** each calendar opens with "When are the king tides in
  {state}?", one line per month: the days, the peak days and how many
  stations, from the same `CalendarMonth.span` the month's sentence uses,
  so the two cannot disagree. A month without a run says so in words. Still
  pinned to the season, never rolled by the build date (0024).
- **Definition:** the king-tide pages (English and Spanish) say that "king
  tide" is a popular, non-scientific name, as NOAA does, give NOAA's reason
  for higher tides, say what it means on the page, and say it does not
  forecast storms, waves or flooding.
- **Links:** the king-tide pages link the three calendars right under the
  lead, and the home page's king-tide paragraph links them too.
- **No region pages.** Puget Sound and San Francisco Bay have three
  king-tide stations each, all already on their state's calendar; a page of
  its own would repeat those rows (0022's thin-page concern). The titles and
  descriptions name them instead.
- **Sitemap lastmod:** `publish.yml` saves the live `sitemap.xml` and
  `lastmod.json` before the build, and `tidehours --previous` keeps a page's
  live `lastmod` when its SHA-256 matches the live one (0011); a changed or
  new page gets the build date. If either file is missing or unreadable, or a
  date is later than the build, every page gets the build date, as before.
  Station pages still change daily (today's tides), so they still carry the
  build date.

Not changed: the king-tide page's title and description (0025), the Spanish
title, URLs, and the app.

**For the app:** nothing changes.

## 0029: A link to the Tide Hours print shop on Etsy, off by default (2026-11-10)

(0026 and 0027 are reserved for other branches.) On 2026-11-10 the owner
opened an Etsy shop, TideHours, with one listing: a made-to-order print of
the tide at one place on one day, drawn by this site's engine. Each print's
footer names tidehours.com. The owner asked for a link back from the site.
The site's traffic is small (0028: the English king-tide page is the only
page with real volume), so this is a courtesy to a reader who wants the
print, not a traffic plan.

**The switch.** `Config.print_shop_url` (`--print-shop-url`, the repository
variable `PRINT_SHOP_URL`). Empty, the default, means off, and off leaves no
trace: no link, no section, and the privacy and terms pages as they were.
The value must be an Etsy shop's own address
(`https://www.etsy.com/shop/Name`): no listing, query string or tracking
parameter. A listing address changes when a listing is renewed or replaced;
the shop's does not.

**On.** The About page and the English king-tide page each end with a
"Prints" section of one sentence and one link (`rel="noopener"`). The copy
is in `src/tidehours/copy/print_shop.json`. The Spanish king-tide page has no
link, because the sentence has had no native-Spanish review. Station, state
and region pages have none: they are a reference, and 3,700 links to a shop
would read as an ad on every page. The privacy page says where the link goes
and that this site sends nothing to Etsy; the terms page adds Etsy to the
names and trademarks.

**Not an affiliate link.** The shop is Tide Hours' own. There is no tag, no
click event and no `sponsored` rel, and the sentence states no price and
makes no claim (a test refuses the same words 0016 refuses). The privacy
page's "no ads" sentence is unchanged: this is the site naming its own
print, as it names its own app.

**Checked.** `scripts/check_site.py --print-shop-url` fails the build if,
with no address, "etsy" appears in any page, the sitemap, robots.txt,
lastmod.json or llms.txt; or if, with one, either page lacks the link, has
it twice, or has another address or rel, or any other page links to or
mentions Etsy (the privacy and terms pages may name it). `publish.yml`
passes the same variable to the build and the check.
`tests/test_print_shop.py` covers both states and has negative controls for
each rule, each asserting the sabotage changed the build.

**What it changes for the print test.** Views that arrive from this site
count toward Etsy's view total, so the 2027-01-15 read of the listing is no
longer a read of Etsy's search alone.

**Reversible.** Yes: empty the variable and the next build has no link. To
remove the code, drop `printshop.py`, the copy file, the template and its
two includes, the privacy and terms lines, and the check.

**For the app:** nothing changes.

## 0030: A station page links to its own printed booklet on Amazon (2026-11-10)

(0026 and 0027 are reserved for other branches.) On 2026-11-10 the owner
published printed 2027 tide-table booklets through Amazon KDP under the
author name Tide Hours, one station each, computed by this site's engine:
Bar Harbor (station 8413320) and Half Moon Bay (9414131) are in Amazon's
review, and Garibaldi (9437540) and Brewster Flats (8447241) follow. The
reader of a station's page is the reader that station's booklet is for, so
the page says the booklet exists. None is on sale yet, so the list ships
empty.

**The list.** `src/tidehours/copy/booklets.json` maps a station id to its
booklet's ASIN, year and title. It ships empty, and empty leaves no trace:
the full build with the pinned clock is byte for byte the build before this
change (3,761 files compared, with the switches off and with all of them
on). There is no repository variable. An entry is added by a pull request
when a booklet is live, so an ASIN is reviewed like code and the same list
is what `check_site.py` reads. `--booklets FILE` on the build and on
`check_site.py` names another list; it is for tests.

**What the list refuses.** An ASIN that is not ten characters of "B0" and
eight capitals or digits, or an ISBN-10 whose check digit is right (a KDP
paperback has one or the other), matched in full, so a whole address, a
tag or a trailing space stops the build. A year that is not a whole number
from 2000 to 2099. A title that is not "YEAR Tide Tables: Place" with the
entry's own year. Any other key. One ASIN under two stations. A station id
the catalog does not have.

**The title is the booklet's own.** The first proposal was to build the
link text from the station's name ("Bar Harbor Tide Tables 2027"). The
titles the owner approved for the covers are "2027 Tide Tables: Bar Harbor",
"2027 Tide Tables: Half Moon Bay" and so on, and this site's names for two
of the stations are "Pillar Point Harbor, Half Moon Bay, CA" and "Sesuit
Harbor, East Dennis, MA" (the Brewster Flats booklet). A title built from
the station's name would be one no booklet has, so each entry carries the
title printed on its cover, and its shape is checked.

**The link.** Exactly `https://www.amazon.com/dp/ASIN`, with nothing after
it: no Associates tag, no query string, no tracking parameter, no click
event, `rel="noopener"` as in 0029. This is Tide Hours linking to its own
book, not an affiliate link, and it stays untagged when the affiliate switch
(0016) is on. Whether the Associates Operating Agreement asks for anything
when a site in the program also links to its own book without a tag was not
read for this change; that is with the owner. (Reversed on 2026-12-09 by
0076: the link now carries the Associates tag `tidehours-20`.)

**Where.** Only on that station's own page: one sentence with one link,
after the tide tables and the paragraph about the app and NOAA's own
predictions, before the type of tide, the nearby stations and the closing
notes. "A printed 2027 tide table for this station is sold on Amazon as
2027 Tide Tables: Bar Harbor." with the title as the link. It states no
price and makes no claim (a test refuses the words 0029 refuses). Not on
state, region, home or king-tide pages, and not in the page's title,
description or JSON-LD, the sitemap, robots.txt or llms.txt. `lastmod.json`
changes only in that page's fingerprint.

**When it leaves.** The link shows while the first day on the page, which
is the station's own date when the site was built, is in the booklet's year
or earlier. A 2027 booklet shows from the day it is listed until
December 31, 2027 at the station, and the build of January 1, 2028 has no
trace of it, with nobody editing a file. The entry can be removed whenever.

**Privacy and terms.** While at least one page in the build shows a link,
the privacy page has a "Booklet links" section (`/privacy/#booklets`) that
says Tide Hours publishes the booklet, that the link is plain, where it
goes and that this site sends nothing to Amazon; and the terms page names
Amazon among the trademarks, once, whether or not the affiliate switch is
also on. The sentence for every earlier combination of switches is
unchanged. The privacy page's "no ads" sentence is unchanged, as in 0029:
this is the site naming its own book.

**What changed in 0016's check.** Before: with no tag, "amazon" appears
nowhere; with one, an Amazon link appears only on the English king-tide
page. Now `check_site.py` reads the list, works out from each listed
station page's own date which pages are due the sentence, checks that
sentence by itself, takes it out of the page, and runs 0016's rules,
unchanged, on everything that is left. With no booklet listed the only
difference is that llms.txt joins the files that may never mention Amazon.
With one listed, the build fails if a due page has no sentence or two; if
the sentence has more than one link, an address that is not exactly the
booklet's, a rel other than `noopener` or a click event; if it sits before
the tide tables or after the closing notes; if a sentence is on any page
that is not due one, which covers a booklet whose year is over; or if
Amazon is linked or named anywhere else. With no tag, the privacy and terms
pages may name Amazon in words while a link shows, never with a link.

**Analytics.** The link has no event of its own. If the GA4 property's
Enhanced measurement counts outbound clicks, Google Analytics records a
click on any link that leaves the site, with its address; that is a
setting in the property, not in this repository, and it is with the owner
to check.

**What it changes elsewhere.** Listing a booklet, or its year ending,
changes that station's page and the privacy and terms pages, so their
sitemap `lastmod` moves and IndexNow announces them (0011, 0028); that is
expected.

**Tests.** `tests/test_station_booklets.py`: the empty list leaves no
trace; one booklet changes that page, privacy, terms and their
fingerprints and nothing else; bad entries are refused; the link leaves at
the year's end by the station's date; the affiliate switch and a booklet
together pass; and a negative control for each rule above, each asserting
the sabotage changed the build. `tests/test_site.py` builds California
with an empty list, so its tests do not change when a California booklet is
listed.

**Reversible.** Yes: empty the list and the next build has no link. To
remove the code, drop `booklets.py`, the two copy files, the template and
its include, the privacy and terms lines, and the check.

**For the app:** nothing changes.

Update, 2026-11-16: the owner approved the first two entries after holding
her own copies, and they are added to the list: Bar Harbor (8413320, ASIN
B0HRK68249, "2027 Tide Tables: Bar Harbor") and Half Moon Bay (Pillar Point
Harbor, 9414131, ASIN B0HRJ4XF7W, "2027 Tide Tables: Half Moon Bay"). Each
link goes on the page of the station its booklet is computed from, with the
sentence and the privacy paragraph above, unchanged. Garibaldi, Brewster
Flats and the others are not listed until the owner has held them. The tide
gifts page (0041) does not list them: a book there would change the privacy
paragraph to `privacyBooksAndBooklets`, which is not the approved one, so
that is with the owner. Those two station pages and the privacy and terms
pages change, with their `lastmod` and IndexNow (0011, 0028).
`tests/test_station_booklets.py` pins the list to these two entries and
checks, on a Maine and California build with the committed list, that each
of the two pages has exactly its own sentence and link, that no other file
links to Amazon, that the privacy page carries the paragraph and the terms
page names Amazon once, and that the build of January 1, 2028 has no trace
of either. `tests/test_gifts.py`'s published build, which uses every
committed list, now expects the booklets' privacy section and Amazon named
only on those two pages, privacy and terms, where it expected no Amazon.

Update, 2026-11-16 (later): the owner asked for all seven live books, so
the other five are added: the Garibaldi booklet (9437540, B0HRT487NL), the
Brewster Flats booklet (Sesuit Harbor, 8447241, B0HRTL7GPY), and three
hardcovers of six towns each, "2027 Tide Tables: Maine Coast" (B0HRP6Z64Q:
8410140, 8413320, 8415490, 8418150, 8418911, 8419317), "2027 Tide Tables:
Massachusetts" (B0HRTG9CCK: 8440466, 8441841, 8446166, 8446493, 8447241,
8446121) and "2027 Tide Tables: Washington and Oregon Coast" (B0HRTYK4FR:
9435380, 9437540, 9440581, 9441102, 9442396, 9446807). The station ids
are the ones in each book's own packet. Nineteen station pages link to a
book, and three of them to two.

**What changed for a book of several stations.** A hardcover is one book
for six stations, which the list refused ("one ASIN under two stations").
Now a station's entry is one book or a list of books, and a book for
several stations is listed under each of them with the same ASIN, year and
title. The list refuses one ASIN with two years or titles, one ASIN twice
under a station, and an empty list of books; everything else it refused it
still refuses. A page carries one sentence per book, the same sentence as
before, in the order of how many stations each book covers, so a station's
own booklet comes before the hardcover (Bar Harbor, Brewster Flats and
Garibaldi), whatever order the file lists them in. Each book leaves the
page when its own year is over. `check_site.py` expects exactly the page's
books, in that order, each with its own address, and the calendar and
poster sentences after all of them. A page with one book is byte for byte
what it was. The privacy paragraph is unchanged: the owner kept it.

**Tests.** `tests/test_station_booklets.py` pins the committed list to the
seven books and the nineteen stations, builds Maine, Massachusetts, Oregon,
Washington and California with it, and checks every page's sentences, in
order and word for word, and that nothing else links to Amazon. On Guam, a
booklet and a hardcover listed hardcover first show booklet first; a book
whose year is over leaves while the other stays; the refusals above; and
three negative controls (a sentence missing, the order swapped, the
hardcover gone from its other station), each asserting the sabotage
changed the build.

## 0031: Highs and lows keep a year's constants for 30 minutes into the next (2026-11-10)

**What was wrong.** The engine picks each instant's lunar-node constants (f
and V0 + u) by its GMT year, as the app does, so its curve steps at 00:00
GMT on January 1 and it found every high and low on that stepped curve.
NOAA's published highs and lows do not all step there. At Bar Harbor
(8413320) NOAA's low on 2028-01-01 is at 00:09 GMT and 0.377 ft; the engine
said 00:07 and 0.465 ft. No test looked at this hour: the fixtures were
November 2026 and June 2031.

**Measured (2026-11-10).** 20 requests to NOAA's predictions API, each for
two days, two seconds apart (`scripts/fetch_golden.py --year-boundary`,
`tests/fixtures/golden-year-boundary.json`): the highs and lows at 18
stations, the 6-minute heights at one, and Bar Harbor's highs and lows
again, asked for from January 1. The stations were chosen with
the engine: harmonic stations with a high or low near 00:00 GMT on
2028-01-01 or 2027-01-01, spread over the first hour, where the two years'
constants give heights at least 0.04 ft apart. Each row is NOAA's tide
nearest midnight, where each year's constants, held, put that tide (minutes
after 00:00 GMT), and how far each is from NOAA's height.

2028-01-01:

| Station | NOAA (GMT) | Old year puts it at | and is off by | New year puts it at | and is off by | NOAA's is |
|---|---|---|---|---|---|---|
| Wauna, OR 9439099 | 23:55 H 6.820 ft | -4.94 min | +0.003 ft | -4.24 min | -0.107 ft | old |
| Popokamute, AK 9466057 | 00:02 H 5.444 ft | +2.39 min | +0.001 ft | +0.02 min | +0.188 ft | old |
| Bar Harbor, ME 8413320 | 00:09 L 0.377 ft | +8.86 min | +0.001 ft | +7.18 min | +0.088 ft | old |
| Oceanville, ME 8414249 | 00:25 L -0.251 ft | +24.96 min | -0.007 ft | +22.63 min | +0.130 ft | old |
| Fire Island, AK 9455912 | 00:26 L 5.634 ft | +25.88 min | -0.004 ft | +25.37 min | -0.273 ft | old |
| Wells, ME 8419317 | 00:29 L 0.125 ft | +29.17 min | -0.000 ft | +27.15 min | +0.072 ft | old |
| Kodiak, Womens Bay, AK 9457292 | 00:30 H 8.700 ft | +29.96 min | -0.001 ft | +30.71 min | -0.073 ft | old |
| Ouzinkie, AK 9457287 | 00:31 H 8.136 ft | +30.28 min | +0.061 ft | +31.04 min | +0.003 ft | new |
| Milbridge, ME 8412581 | 00:30 L 0.647 ft | +30.44 min | -0.040 ft | +29.45 min | +0.006 ft | new |
| New Haven, CT 8465705 | 00:31 L 0.164 ft | +31.64 min | -0.059 ft | +30.69 min | -0.000 ft | new |
| Pettegrove Point, ME 8410834 | 00:34 L 0.866 ft | +35.27 min | -0.237 ft | +34.09 min | +0.005 ft | new |
| Birch Islands, ME 8410875 (subordinate) | 01:33 L 0.461 ft | +93.00 min | -0.005 ft | +91.63 min | +0.104 ft | old |

2027-01-01:

| Station | NOAA (GMT) | Old year puts it at | and is off by | New year puts it at | and is off by | NOAA's is |
|---|---|---|---|---|---|---|
| Anchor Point, AK 9455606 | 00:02 L 3.252 ft | +1.87 min | -0.003 ft | -1.22 min | -0.179 ft | old |
| Port Angeles, WA 9444090 | 00:19 L 1.763 ft | +18.88 min | +0.007 ft | +16.40 min | -0.117 ft | old |
| Lomavik, AK 9466328 | 00:28 L 0.162 ft | +28.52 min | -0.001 ft | +25.75 min | -0.146 ft | old |
| Dolgoi Harbor, AK 9459758 | 00:32 L 1.561 ft | +33.77 min | +0.067 ft | +31.72 min | +0.005 ft | new |
| Platinum, AK 9465396 | 00:35 H 8.262 ft | +36.17 min | -0.227 ft | +35.42 min | -0.009 ft | new |
| Goodnews Bay, AK 9465438 | 01:01 H 8.317 ft | +61.68 min | -0.210 ft | +60.96 min | +0.009 ft | new |

Three rows measured earlier the same day and not in the fixture agree:
Eastport (8410140) 2028-01-01 00:20 L 0.615 ft is the old year's (-0.007
ft), and Anchorage (9455920) 00:37 L 5.904 ft and 06:05 H 27.812 ft are the
new year's. Every other tide in the two days at the 18 stations, 108 of
them, is the year's own to 0.010 ft: all of December 31 the old year's,
all from 05:54 GMT on January 1 the new year's.

**The rule that fits every row.** A high or low that the old year's
constants put before 00:30 GMT on January 1 is published with the old
year's constants. Otherwise it is published with the new year's. What
decides is where the old year's constants put the tide, not where the new
year's do and not NOAA's printed minute: Kodiak, Womens Bay (old year
00:29.96, new year 00:30.71) is the old year's, and Milbridge (old year
00:30.44, new year 00:29.45) is the new year's, though NOAA prints both at
00:30. The cutoff is between 29.96 and 30.28 minutes in 2028 and between
28.52 and 33.77 in 2027; 30 minutes is the one round number in both.

Also measured:

- **Before midnight.** No tide before 00:00 GMT uses the next year's
  constants (Wauna, five minutes before; every December 31 tide).
- **NOAA's curve is different.** NOAA's 6-minute heights at Fire Island,
  AK follow the old year's constants through 23:54 and the new year's from
  00:00 on, each to 0.007 ft. Its own curve reads 5.37 ft where its
  published 00:26 low says 5.634 ft. So NOAA's curve steps at midnight, as
  this engine's does, and only its list of highs and lows runs on.
- **Subordinate stations follow the reference's tide.** Birch Islands'
  01:33 low, 93 minutes after midnight, is the old year's: it is Eastport's
  00:20 low moved 73 minutes.
- **The answer does not depend on the request.** Bar Harbor asked for from
  January 1 gives the same 00:09 low, 0.377 ft, as asked for from December
  31.

**What changed.** `engine.py`, highs and lows only. `raw_events` finds
them year by year, each year's constants held from 30 minutes after its
start to 30 minutes after its end (`YEAR_CARRY`, `tide_year`), on a curve
with no step in it. At the hand-over (00:30 GMT) the two years can
disagree on whether the tide is rising (`_hand_over`):

- The old year has just passed a high or low and the new year has not
  reached it (Kodiak): the old year's stands, and the new year's copy of
  the same tide, which follows within the stand rule's 120 minutes and 0.06
  ft (0004), is left out.
- The new year has passed it and the old year has not reached it
  (Milbridge): neither finds it, so it is put at 00:30 with the new year's
  height there. NOAA prints that low at 00:30, half a minute after the new
  year's own 00:29.45.

`heights`, `height` and `curve` are unchanged: they step at 00:00 GMT, as
NOAA's 6-minute heights do. So for up to 30 minutes a year a high or low
can sit off the drawn curve by the size of the step (0.08 ft at Bar Harbor,
0.27 ft at Fire Island), as NOAA's does. Subordinate stations needed no
change: they take the reference station's highs and lows.

Finding highs and lows on a curve without a step also removes what the
step made. At Hanbury Point, WA on 2028-01-01 the old engine listed a
"low" of 6.148 ft followed by a "high" of 6.062 ft, one from each year's
constants; now the old year's 0.018 ft pair is a stand and is dropped.

**How much.** Over the ten new years 2026 to 2035 at the 1,232 harmonic
stations, 1,055 of 12,320 station-years change. In 1,053 one tide changes:
274 by 0.05 ft or more, 98 by 0.10 ft or more, the largest 0.27 ft. In the
other two (Hanbury Point and Telegraph Bay, WA, 2028) the pair above is no
longer listed. The changed tides are between 10 minutes before and 47
minutes after midnight, except 12 flat tides in Florida, Alabama,
Mississippi and Louisiana that the two years' constants put 22 minutes to
three hours apart, where the old year's is now the one kept (South Pass,
LA 2035: two minutes before midnight, not 51 after). A build on New Year's
Eve 2026 changes a row in the tide table of 147 station pages, and moves a
chart coordinate by half a unit or less on 879 more. The pinned build that
`make verify` makes (2026-11-01) is byte for byte the same, so no page's
HTML changes today.

**Tests.** `tests/test_golden.py`: each of the 18 stations passes the
existing comparison (3 minutes, 0.05 ft, same count) over its two days,
and its tide nearest midnight is within a minute and 0.02 ft of NOAA's,
which tells the two years apart at every station. Negative controls set
the carry to 0 (10 stations miss, Bar Harbor by 0.088 ft), 29.9 minutes
(Kodiak misses), 30.5 (Ouzinkie and Milbridge miss) and 60 (six of the
seven new-year stations miss). The 6-minute heights pin the curve to the
calendar year. On the engine before this change the tests of the 10
stations whose tide NOAA takes from the old year fail. No existing test
changed, no tolerance was loosened, and nothing was added to
`KNOWN_DIVERGENCES`: no divergence remains in the fixture.

**Not known.**

- Whether the cutoff is exactly 30 minutes, and whether a tide at 00:30:00
  itself is the old year's. Kodiak is 2.3 seconds inside it.
- Whether NOAA prints a tide the hand-over puts at 00:30 at that minute.
  It does at Milbridge, but there the new year's own low is only half a
  minute earlier. Kings Point, NY (8516945) on 2028-01-01 would settle it
  and narrow the cutoff: the old year puts the low at 00:30.21 and the new
  year at 00:27.40, 0.068 ft apart. The rule says NOAA's is the new year's,
  and the engine prints it at 00:30; NOAA prints 00:27 or 00:30. One
  request (add the station to `YEAR_BOUNDARY`); the 20 allowed for this
  measurement were used before the station was noticed.
- What NOAA publishes where the two years put one flat tide more than 30
  minutes apart on either side of 00:30 (12 station-years in ten above).
  The engine keeps one tide, never two or none; NOAA was not asked.
- Why NOAA does it. One mechanism reproduces every row, Milbridge's
  printed minute included: a search for changes of sign in the rate on
  6-minute steps, with a year's constants used through the 00:30 step.
  That is what `raw_events` now does, but it is a fit to what NOAA
  publishes at two new years, not NOAA's description. A third
  (2029-01-01) would be a cheap check: the same script with a new list of
  stations.

**For the app.** TideCore still finds highs and lows on the stepped
curve, so on New Year's Eve (the 30 minutes from 7:00 PM Eastern, 4:00 PM
Pacific, 3:00 PM Alaska, 2:00 PM Hawaii) the app can show a tide a few
minutes and up to 0.27 ft from NOAA's and from this site. To stay in step,
`HarmonicPredictor.events` in `Prediction.swift` would have to:

1. Evaluate dh/dt and the height in the search with one year's constants
   held, the year of `t - 1800 s`, not each instant's own year; and split
   the search at `yearStart(Y) + 1800 s`, so no 6-minute step or bisection
   straddles two years.
2. At each split point inside the range, or less than two hours before its
   start, compare the sign of dh/dt there under the old year's and the new
   year's constants. If they agree, do nothing. If they differ, take the
   new year's first high or low after the split point: when it is less
   than 120 minutes later and less than 0.06 ft from the new year's height
   at the split point, drop it (the old year already found that tide);
   otherwise add an event at the split point with the new year's height
   there, a low if the old year's curve was falling and a high if rising.
3. Leave `height(at:)` and the curve alone: they change constants at 00:00
   GMT, as NOAA's do.
4. Copy `tests/fixtures/golden-year-boundary.json` into TideCore's
   fixtures and assert the 18 tides nearest midnight to a minute and 0.02
   ft. The subordinate predictor needs no change.

The app is not changed here. Until it is, this is the second stated
difference between the site and the app, after 0004.

Update, 2026-11-11: the app made the same change the same day
(ChelseaKR/tide-hours DECISIONS 0006, #16); both engines give the same
highs and lows at the fixture's 18 stations and on three ordinary days at
three more, so
the site and the app no longer differ here.

## 0032: Station, state and region pages answer first (2026-11-12)

Search Console, 28 days to 2026-11-11 (876 impressions, 2 clicks): 557
impressions went to station pages, at a weighted position of 58. Of the 280
station impressions that came with a query, people typed the town, beach or
water body with "tides" (129), "tide chart" (47), "high tide" (32), "tide
schedule" (15), "tide table" (9), "tide times" (8) and "low tide" (7). They
named the place as NOAA's station name starts ("nantasket beach ma", "hull
tide chart", "duxbury tides", "high tide in ocean city md"). Pages are not
yet on page 1 or 2, so this is for the click once they are.

- **Station titles** (amends 0020's tiers; the 60-character fit stays): the
  longest of "{name} tides today: high and low tide chart", "{name} tides
  today: high and low", "{name} tides today" and "{name} tides" that fits
  (`site.station_title`). The name stays first because NOAA's names already
  start with the town or beach. The brand is left to `og:site_name`. Every
  indexed title now fits in 60 characters (four did not), and no two
  stations share one.
- **Station H1 and first screen:** the H1 is "{name} tides today". Then
  two plain questions, "When is high tide at {name} today?" and the same for
  low tide. Each lists today's and tomorrow's times in local time with
  heights, by date. The page's script adds "Today" or "Tomorrow" and hides a
  day that has passed, as it does for the day tables (0002). A day without a
  high or a low says so.
- **Meta description:** generated per station from the same numbers, in
  155 characters at most (`site.station_description`). Both days when they
  fit, else today's with a pointer to tomorrow, else today's alone. Dates,
  not "today", so it is true whenever it is read. The king-tide sentence is
  added only when it fits.
- **Nearby:** other stations in the same state within 25 miles, nearest
  first, at most 6, with distances (`site.neighbors`). A station with none
  shows no list. Before, every page listed the 6 nearest stations at any
  distance, across state lines.
- **State and region pages:** the title is "{state} tides today: tide times
  at {n} stations" and "{region}, {state} tides today: tide times", each
  fit to 60 characters. One line of lead, then the list. The king-tide
  callout moves below the list.

- **Searched names** (`copy/place_names.json`, `site.place_name`): five
  stations are searched by a name their page did not carry. Their title, H1
  and questions lead with that name, then the station: "Maui (Kahului,
  HI)", "Oʻahu (Honolulu, HI)", "Kauaʻi (Nāwiliwili, HI)", "St. Simons
  Island (St. Simons Light, GA)" and "OCMD, Ocean City (Fishing Pier), MD".
  Each entry names the Search Console query it comes from and what ties
  the name to the station (NOAA's region, or the station's own name). Like
  names.py, each entry is pinned to the station's current display name and
  stops applying when NOAA renames the station.
- **Six more searched names (owner, 2026-11-13).** Search Console,
  2026-10-16 to 2026-11-13, by the same rules, plus where the station
  stands by the Census Bureau's place boundaries: "Crystal River (Kings Bay,
  FL)" (NOAA's own name for 8727343 is "CRYSTAL RIVER, KINGS BAY"; 11
  impressions for Crystal River searches went to its region page),
  "Piankatank River (Dixie, VA)" (NOAA region), "Tybee Island (Tybee Light,
  GA)" (0.1 mile from the city of Tybee Island), "Folly Beach (Folly River
  Bridge, Folly Island, SC)" (inside the city of Folly Beach), and "OCMD,
  Ocean City Inlet, MD" and "OCMD, Ocean City (Isle of Wight Bay), MD",
  the two other Ocean City pages that "ocmd tides" reached. A longer name
  can push a title to a shorter tier (Kings Bay's loses "tide chart",
  Folly Beach's keeps only "tides"). Not added: queries for a place that
  has its own station page (Sebastian Inlet, Panama City Beach, Clearwater
  Beach, Sewells Point), queries with nothing tying the place to the
  station that Google showed (Port St. Lucie, Dennis Port, Englewood Beach,
  Boundary Bay), Hood Canal (14 stations share that NOAA region), and
  shop towns with no query yet (Newport, OR; Fort Bragg), since every
  entry names its query.

Other station names are not split into "town, then station". The catalog
has no town field, and guessing one from the name would be wrong for names
like "Sesuit Harbor, East Dennis".

## 0033: Index the subordinate station pages, except the twins (2026-11-12)

Supersedes 0013's noindex on subordinate station pages. (0026 and 0027 are
reserved for other branches.) 0013 held the 2,024 subordinate pages back on
2026-11-03 because each "is close to a copy of another page here". Measured
on a full build for 2026-11-12, that is true of two of them and not of the
other 2,022:

- **The answer differs.** A subordinate page's highs and lows are its
  reference's moved by NOAA's published minutes and scaled or shifted by its
  height corrections, so the table rows differ from the reference page's on
  2,023 of the 2,024 pages. Ano Nuevo Island, CA against San Francisco
  (Golden Gate): high 12:51 AM 3.9 ft against 2:15 AM 4.6 ft, and no row in
  common over the two days. Sebastian, FL against Government Cut, Miami:
  high 11:48 AM 0.4 ft against 10:16 AM 2.8 ft. Long Beach, Inner Harbor,
  CA against Los Angeles (4 and 5 minutes later, x0.96) still differs in
  every row.
- **The rest of the page is its own.** Name, title, description, region,
  breadcrumbs, coordinates, NOAA's own predictions link and nearby list are
  the station's. Over the 2,022 pages, a median 40% of a page's text lines
  (at least 19%) appear nowhere on its reference station's page, curves and
  scripts left out.
- **New on each page:** a "How this station is predicted" section that
  names the reference station (linked), its distance, and NOAA's published
  corrections in words ("high tide 1 h 24 min earlier, low tide 1 h 4 min
  earlier; heights 0.7 ft lower at high tide and 0.1 ft lower at low tide").
  That is data the reference page does not carry for this station in that
  form, and it says plainly how the numbers are made.

**Twins.** A subordinate station is a twin when both time corrections round
to 0 minutes and the high-tide height is unchanged (x1.00, or 0.0 ft), so
every time and every high tide on its page is its reference's, every day
(`subordinate.is_twin`, `Station.twin_of`). Two are:

- Cabrillo Beach, CA (9410650) from Los Angeles (Outer Harbor) (9410660):
  0 min, 0 min, x1.00, x1.00. Its table rows are the reference's byte for
  byte.
- Great Diamond Island, ME (8417988) from Portland (8418150): 0 min, 0 min,
  x1.00, x1.03; only the lows' heights can differ, by 3%.

A twin's page is still built, linked from its state, region and reference
pages and followed, but carries `noindex,follow`, a canonical link (and
`og:url`) to its reference station's page, and a sentence saying why; it is
left out of the sitemap and `lastmod.json`. Windham Bay, AK (9451962) has
0-minute times but highs 1.1 ft lower than Juneau's, so it is not a twin.

**Counts.** Station pages in the sitemap go from 1,232 to 3,254; the
sitemap from 1,577 to 3,599 URLs (the full pinned build); noindex pages from
2,177 to 155 (the 2 twins, the small region pages of 0022 and the moved
region stubs of 0017 and 0018).

**IndexNow.** `lastmod.json` holds only indexable pages, and today's tides
change every station page daily, so a normal day now announces about 3,254
station pages instead of about 1,232, under the 10,000 per request limit
(0011). The first deploy announces the 2,022 newly listed pages within that
count.

**The risk 0013 named.** Trout Truck lost about 97% of its impressions in
one re-rank on 2026-10-22, with a young domain of near-identical template
pages the leading explanation. This change roughly doubles the indexable
station pages on a domain under two weeks old. Two things make it a
smaller bet than 0013 feared: the pages are not near-identical in what a
searcher came for (the numbers differ on every indexed page), and 66
subordinate pages already drew 90 of 306 impressions while noindex
(growth/th-noindex-links-audit-2026-11-07.md), with 22 of them at a page-one
average position. A later read (growth/th-seo-competitors-2026-11-12.md,
876 impressions to 2026-11-12) found the noindex subordinate pages earning
284 impressions at an average position of 52.5, against 273 at 63.8 for the
indexed harmonic pages, and 25 subordinate pages with 3 or more impressions:
Nantasket Beach (20), Sebastian (13), Hull (9), Kemp Channel Viaduct (8, at
position 6), Bush Point (4, at position 14) and Norfolk (6, at position 23)
among them. Google already wants these pages, by name. A smaller step was
weighed: index only those 25 and 0013's five named places. It was not
chosen because the test that matters, whether a page has its own answer,
holds for 2,022 pages, not 30, and a named list would hold back pages on a
rule they pass. That list stays the fallback. To watch: total impressions and indexed-page count in
Search Console for four weeks after the deploy. If impressions fall
sitewide by half or more for a week, revert this change (`site.indexable`
is still the one place) and re-measure.

**Checked.** `scripts/check_site.py` fails the build if a twin's page lacks
noindex or its canonical to the reference, or any other station page has
noindex or a canonical other than its own URL. `tests/test_site.py`: an
indexed subordinate page's answer lines differ from its reference's; a
negative control that Cabrillo Beach stays noindex with Los Angeles as its
canonical, with its rows equal to Los Angeles's, and that a 1% change to
its high-tide ratio ends the twin; the sitemap holds every station page but
the twins (3,254 over the catalog).

## 0034: Structured data restates the page; dateModified is the sitemap lastmod (2026-11-12)

(0032 and 0033 are reserved for other branches.) Machine-readable facts for
search engines and AI answer engines, held to what the page already shows.

**Emitted** (`src/tidehours/schema.py`, `templates/_jsonld.html.jinja`):

- **Station pages:** a `Place` (the page's station name, `geo` with the
  catalog's latitude and longitude, `containedInPlace` the state the site
  lists it under) and a `Dataset` for the two days on the page:
  `temporalCoverage` those two dates, `isBasedOn` NOAA's prediction page
  for the station, `creditText` "Source: NOAA CO-OPS station <id>,
  predictions computed by Tide Hours on <build date>", and a description
  that says MLLW, local time, predictions not observations, not for
  navigation and not a NOAA product. The existing `WebPage` and
  `BreadcrumbList` nodes are unchanged. A station without a usable position
  gets no `Place` and no `spatialCoverage`. A station NOAA lists without a
  state, or filed under its reference station's state (0018), claims no
  `containedInPlace`, because the listing says nothing about where it is.
- **King-tide pages (English and Spanish):** a `Dataset` for the season's
  window (`temporalCoverage`), Washington, Oregon and California, named and
  described by the page's own heading and lead, based on NOAA CO-OPS data.
- **Every page in the sitemap, and every station page:** `<meta
  name="dateModified">`, and the same date on each JSON-LD `dateModified`.
  It is the page's sitemap `lastmod` (0028), never the clock: the page is
  rendered with a placeholder, its fingerprint for `lastmod.json` is taken
  then, and `site.write` puts the decided date in. So an unchanged page
  keeps its date and its fingerprint. A noindex page that is not a station
  page has no lastmod, so it carries no date. The first deploy with this
  change alters every page's HTML once, so every page gets that day's date
  and IndexNow announces every page once.
- **`/llms.txt`** (#20) now links the state and territory index, and the
  About page links `/llms.txt`; no other page does.

**NOAA is the creator of the source data, not of the predictions.** Tide
Hours computes them and is not a NOAA product, so each `Dataset`'s
`creator` is Tide Hours. On a station page, `isBasedOn` is a NOAA CO-OPS
`Dataset` whose creator is NOAA CO-OPS and whose `license` is NOAA's
public-domain statement (disclaimers.html).

**Never emitted:** `Event`, `Product`, `Offer`, reviews or ratings (nothing
here is sold, scheduled or rated); a `SearchAction` (the site has no
search); a `license` on Tide Hours' own predictions (an owner decision);
an `FAQPage` (the king-tide pages do have "What is a king tide?", but with
the affiliate and print-shop switches on, the English page is within about a
kilobyte of check_site's 120,000-byte limit, and the question and answer
would repeat 760 bytes the page already shows; no other page has a question
with its answer under it); `datePublished` (no record of when each page
first went live exists, and a guessed date would be a value standing in for
"unknown"); a `BreadcrumbList` for a one-item trail (state pages, as #13
decided).

**Validated** by `tests/test_jsonld.py`, stdlib only: every block parses
with `json`, and every type and property is in a table checked against
schema.org's vocabulary file (release 30.1): the type exists and each
property's `domainIncludes` covers it or a supertype. Forbidden types fail
the test. JSON-LD is written compactly (`schema.dumps`) to save page bytes.

**Amended 2026-11-15:** a station page's `WebPage` node had kept the
title from before 0032 ("{name} tide times") and the build date as its
`dateModified`. It now carries the page's own title (with a searched name
from `copy/place_names.json` where there is one) and the same
`dateModified` as the page's other nodes, its sitemap `lastmod`.
`tests/test_jsonld.py` checks the name on every station page, with a
negative control. No visible text changes.

**For the app:** nothing changes.

## 0035: A station page links to its own printable calendar on Etsy (owner, 2026-11-12)

(0032 to 0034 are reserved for other branches.) The Tide Hours shop on
Etsy (0029) now sells printable 2027 tide calendars, one town each,
computed by this site's engine: Bar Harbor (station 8413320), Half Moon Bay
(9414131) and Garibaldi (9437540). On 2026-11-12 the owner gave the three
listing ids from her live listings, approved the wording below, and asked
for each station's page to link to its own calendar, as 0030 does for the
printed booklets. The listings were not fetched for this change.

**The list.** `src/tidehours/copy/calendars.json` maps a station id to its
calendar's Etsy listing id, year and title, as `booklets.json` does (0030).
It ships with the three entries the owner gave. There is no repository
variable: an entry is added by a pull request when a listing is live, and
the same list is what `check_site.py` reads. `--calendars FILE` on the
build and on `check_site.py` names another list; it is for tests. An empty
list leaves the build byte for byte as it is without this change, apart
from the print shop's sentence below.

**What the list refuses.** A listing id that is not digits only (six to
fifteen, no leading zero), matched in full, so a slug
(`4614956632/2027-tide-calendar-bar-harbor`), a whole address, a query
string or a trailing space stops the build. A year that is not a whole
number from 2000 to 2099. A title that is not "YEAR Tide Calendar: Place"
with the entry's own year, or that carries one of the words 0030 refuses.
Any other key. One listing under two stations. A station id the catalog
does not have.

**The link.** Exactly `https://www.etsy.com/listing/ID`, with nothing after
the id: no slug (Etsy's own links add one, and it changes when a listing is
renamed), no query string, no tracking parameter, no click event,
`rel="noopener"` as in 0029. The shop is Tide Hours' own, so this is not an
affiliate link.

**Where.** Only on that station's own page, one sentence with one link, in
the place 0030 gives the booklet sentence (after the tide tables and the
paragraph about the app, before the type of tide, the nearby stations and
the closing notes), and after the booklet sentence when a station has both:
"A printable 2027 tide calendar for this station is in the Tide Hours shop
on Etsy: 2027 Tide Calendar: Bar Harbor." with the title as the link. No
price, no image, no claim. Not on state, region, home or king-tide pages,
and not in the page's title, description or JSON-LD, the sitemap,
robots.txt or llms.txt. The site has no Spanish station pages, so there is
no Spanish sentence, as in 0030; the Spanish king-tide page still has no
Etsy link (0029).

**When it leaves.** As 0030: the link shows while the first day on the page,
the station's own date when the site was built, is in the calendar's year
or earlier. The 2027 calendars leave the three pages with the build of
January 1, 2028, with nobody editing a file.

**The print shop's sentence.** With the print shop on (0029), the About and
English king-tide pages now say: "Tide Hours also sells a made-to-order
print of the tide at one place on one day, and printable 2027 tide
calendars for a few towns, all drawn from the same predictions as this
site. They are in the Tide Hours shop on Etsy." (owner's wording,
2026-11-12). The year is in the copy file, not computed; it needs an edit
when the calendars change year.

**Privacy and terms.** The privacy page's section on the Etsy links
(`/privacy/#shop`) says what the build shows, and `calendars.notice` picks
it, as `booklets.notice` does for 0030's section:

- No Etsy link: no section, as before.
- The print shop only (no calendar link shows, for example in 2028): 0029's
  sentence, unchanged, under "Shop link".
- The print shop and a calendar link, as the site is published: "The About
  and king tides pages, and the station pages of towns with a printable
  calendar, link to the Tide Hours shop on Etsy. This site sends nothing to
  Etsy. The link takes you to Etsy, where Etsy's own privacy policy
  applies." (owner's wording, 2026-11-12), under "Shop links".
- A calendar link with the print shop off: "The station pages of towns
  with a printable calendar link to that calendar in the Tide Hours shop
  on Etsy." and the same two sentences after it. This one is a build
  decision: it says nothing about the About and king-tide pages, which then
  have no link.

The terms page names Etsy among the trademarks, once, while any Etsy link
shows. The "no ads" sentence is unchanged, as in 0029 and 0030.

**What changed in 0029's check.** As 0030 did for 0016's: `check_site.py`
reads the list, works out from each listed station page's own date which
pages are due the sentence, checks that sentence by itself, takes it out of
the page, and runs 0029's Etsy rules, unchanged, on everything that is
left. The build fails if a due page has no sentence or two; if the sentence
has more than one link, an address that is not exactly the listing's, a rel
other than `noopener` or a click event; if it sits before the tide tables,
after the closing notes or before the booklet sentence; if a sentence is on
any page that is not due one, which covers a calendar whose year is over;
or if Etsy is linked or named anywhere else (with no shop address, the
privacy and terms pages may name Etsy in words while a calendar link shows,
never with a link). New: the privacy page's section must be exactly the one
`calendars.notice` gives for the build, so a section that names pages with
no link, or leaves out pages with one, fails.

**Accessibility sample.** `scripts/site_sample.py` adds the station pages
of the booklet and calendar lists to the pages `make site-checks` audits,
so the sentence is checked by axe and pa11y.

**Analytics.** As 0030: the link has no event of its own. Whether GA4's
Enhanced measurement records outbound clicks is a setting in the property,
with the owner.

**What it changes elsewhere.** The three station pages and the privacy page
change (the terms page already names Etsy while the print shop is on), and
with them their sitemap `lastmod`, so IndexNow announces them (0011, 0028).
So do the About and king-tide pages, for the print shop's sentence. Views
that arrive from these links count toward the listings' Etsy views.

**Tests.** `tests/test_station_calendars.py`: the committed list is the
owner's three; bad entries are refused (a letter, a slug, a URL, a query
string, a bad title, a claim word, a duplicate listing, an unknown
station); the empty list leaves no trace; one calendar changes that page,
privacy, terms and their fingerprints and nothing else; the three committed
calendars show on their three pages only, with the exact sentence and
address, and leave on January 1, 2028; the privacy section in each of the
four cases; the print shop's sentence; the booklet sentence first when both
show; and a negative control for each rule above, each asserting the
sabotage changed the build. `tests/test_site.py` builds California with an
empty calendar list, so its tests stay about the site without one.

**Reversible.** Yes: empty the list and the next build has no calendar
link. To remove the code, drop `calendars.py`, the two copy files, the
template and its include, the privacy notice's calendar cases, the terms
condition, the sample line and the check, and put back 0029's sentence in
`copy/print_shop.json`.

**For the app:** nothing changes.

Update, 2026-11-12 (evening): six more calendars went on sale and are added
to `copy/calendars.json` at the owner's request: La Jolla (9410230), Monterey
(9413450), Hull (8444351), St. Simons Island (8677344), Ocean City (8570283)
and Westport (9441102), with the listing ids the owner gave. Nothing else changes;
the sentence, the checks and the 2028 removal apply to all nine.

Update, 2026-11-12 (night): three more, Eastport (8410140), Brewster Flats
(Sesuit Harbor, 8447241) and New Smyrna Beach (8721164), bring the list to
twelve, with the listing ids the owner gave.

Update, 2026-11-13: sixteen more calendars went on sale and are added at the
owner's request, bringing the list to twenty-eight: Plymouth (8446493),
Portsmouth (Fort Point, 8423898), Kennebunkport (8418911), Portland (8418150),
Fort Bragg (Noyo Harbor, 9417426), Olympia (Olympia Shoal, 9446807),
Newburyport (8440466), Duxbury (8446166), Provincetown (8446121),
St. Augustine (St. Augustine Beach, 8720587), Hatteras Island (Cape Hatteras
Fishing Pier, 8654400), Seward (9455090), Gloucester (8441841), La Push
(9442396), Hood Canal (Union, 9445478) and Homer (9455558). Each link goes on
the page of the station its calendar is computed from. Nothing else changes.

Update, 2026-11-13 (night): twelve more calendars went on sale and are added
at the owner's request, bringing the list to forty: Long Beach (Cape
Disappointment, 9440581), Eureka (Humboldt Bay, North Spit, 9418767),
Ogunquit (Wells, Webhannet River, 8419317), Tybee Island (Fort Pulaski,
8670870), Fernandina Beach (8720030), Atlantic Beach (8656590), Old Orchard
Beach (Pine Point, Scarborough River, 8418445), Wrightsville Beach (8658163),
Newport (Southbeach, 9435380), Myrtle Beach (Springmaid Pier, 8661070), Cape
May (ferry terminal, 8536110) and Lewes (Breakwater Harbor, 8557380). Each
link goes on the page of the station its calendar is computed from, as
before. Delaware, New Jersey and South Carolina join the states whose pages
can show one. Nothing else changes.

## 0036: Near stands: fewer highs and lows NOAA does not list (2026-11-12)

**What was wrong.** The site's standard is that it shows no tide NOAA does
not list. The stand rule of 0004 removes a high and a low less than 120
minutes and less than 0.06 ft apart. Checks for the print shop found tides
it leaves in that NOAA leaves out: at Port Townsend, WA (9444900) in 2027
all 1,387 of NOAA's tides matched and the engine printed 12 more, six
pairs 90 to 114 minutes and 0.061 to 0.092 ft apart. The 0.06 ft came from
one month at 14 small-range stations (0004), where no pair NOAA omitted
was taller than 0.07 ft.

**Measured (2026-11-12).** NOAA's lists for 178 stations, 110,591 tides
(some days are in two lists): the golden fixtures, the lists saved by the
print shop's checks (43 station-years of 2027 and 52 months and days),
and 40 new requests to NOAA's predictions API, one at a time, two
seconds apart, none repeated, at 33 stations: 2027 at 31 stations picked
with the engine for near stands (Puget Sound and the San Juans, the Gulf
of Mexico, the Caribbean, San Francisco Bay, Alaska, and the double tides
of Maine, Cape Cod, Narragansett Bay and the East River), and nine shorter
ones. NOAA's public pages do not state a rule for predictions; the one
number found is in its hydrographic survey specifications (April 2017,
4.3.2), for tabulating observed tides: successive tides are tabulated only
when "greater than 2.0 hours apart in time and 0.030 meters different in
elevation".

What NOAA's own lists show:

- **In NOAA's own heights the line is 0.100 ft.** NOAA lists 257 pairs of
  a high and a low less than 120 minutes apart by its own printed times
  (65 in its to-the-minute lists at harmonic stations, 84 in its
  6-minute-grid lists, 108 at subordinate stations). The smallest
  difference between the two printed heights is 0.100 ft, four times; none
  is 0.099 ft or less. Subordinate stations follow the same line in their
  own times and heights, not their reference station's.
- **On the engine's heights the line is blurred by a few thousandths of a
  foot.** In NOAA's to-the-minute lists at harmonic stations the engine
  puts 1,077 pairs under 118 minutes apart. Under 0.09 ft, NOAA lists both
  tides of one pair in 919 (in a flat run of five tides at Magueyes Island,
  PR). From 0.09 to 0.0984 ft, of 2 in 25: both at Friday Harbor, WA,
  0.0977 and 0.0978 ft here and 0.101 and 0.103 ft in NOAA's heights. From
  0.0984 ft up, of 61 in 133; it omits both tides of two (Woods Hole, MA,
  0.0991 ft here, and Bangor, below) and one tide of the other 70, each
  time where that tide is also in a second, flatter pair.
- **The two hours are blurred by a minute or two.** NOAA lists pairs the
  engine puts 118.5 minutes apart (Point Au Fer, LA, subordinate, 0.071
  ft), 119.3 (Friday Harbor, 2027-03-17, 0.062 ft), 119.4 and 120.0 (Vaca
  Key, FL), and omits pairs the engine puts 119.3 (Port San Luis, CA,
  2027-03-15, 0.064 ft), 120.3 (Christiansted, VI), 121.8 (Captiva, FL)
  and 126.1 (Charlotte Amalie, VI) minutes apart. No line on the engine's
  clock separates them.
- **Three tides in question.** Where a high, a low and a high (or a low, a
  high and a low) are each under two hours and 0.10 ft from the next, NOAA
  lists one of the outer two. Which one was not found: it lists the later
  one in most cases (Vineyard Haven, MA six times of six; Vaca Key 11
  times) and the earlier one in others (Cape Cod Canal five times of seven,
  Levelock, AK four of four), and neither "flattest pair first", "first
  pair first" nor "shortest pair first" fits them all. A search for sign
  changes on a coarser grid (steps of 6 to 120 minutes, offsets every 6
  minutes) does not either.
- **NOAA has two answers for some stations.** Asked for all of 2027 at
  Vineyard Haven, Edgartown, Rumford, Providence, Worlds Fair Marina,
  Harlem River and Port St. Joe, NOAA answers with every time on a
  6-minute mark and a few tides its shorter answer does not have (two lows
  in a row at Rumford on 2027-07-12). Asked for nine days at Rumford or a
  month at Vineyard Haven and Edgartown, it answers to the minute, as it
  does for a year at the other 66 stations asked for a year. The site
  shows a week, and the print shop's order check asks for a day, so the
  to-the-minute answer is the one this decision follows; both were counted.

The cases that started this, each a pair the engine printed and NOAA
omits (times GMT, as the engine has them):

| Station | Day | The pair | Minutes apart | Feet apart | The 0.06 ft rule missed it on | Now |
|---|---|---|---|---|---|---|
| Port Townsend, WA 9444900 | 2027-01-18 | H 11:10 7.646, L 12:51 7.554 | 100.8 | 0.092 | height | removed |
| Port Townsend | 2027-03-30 | L 14:22 6.473, H 16:16 6.554 | 113.6 | 0.081 | height | removed |
| Port Townsend | 2027-04-28 | L 14:07 5.848, H 15:46 5.915 | 99.8 | 0.067 | height | removed |
| Port Townsend | 2027-07-28 | H 22:44 6.867, L 00:20 6.799 | 95.5 | 0.068 | height | removed |
| Port Townsend | 2027-10-08 | L 02:23 6.119, H 04:07 6.208 | 104.3 | 0.089 | height | removed |
| Port Townsend | 2027-11-06 | L 02:02 5.807, H 03:33 5.868 | 90.2 | 0.061 | height | removed |
| Rumford, RI 8453433 | 2027-07-17 | L 05:00 1.186, H 06:05 1.248 | 64.6 | 0.062 | height | removed |
| Redhook Bay, VI 9751540 (subordinate) | 2026-01-08 | L 00:58 0.237, H 02:52 0.304 | 114.5 | 0.067 | height | removed |
| Port San Luis, CA 9412110 | 2027-03-15 | H 00:44 2.743, L 02:43 2.679 | 119.3 | 0.064 | height | printed: inside the time margin |
| Anna Maria Key, FL 8726243 (subordinate) | 2026-01-18 | H 18:42 1.116, L 20:29 1.018 | 106.4 | 0.098 | height | printed: inside the height margin |
| Captiva, FL 8725383 | 2027-10-05 | H 23:01 1.888, L 01:03 1.857 | 121.8 | 0.032 | time | printed: over two hours on the engine's clock |
| Christiansted, VI 9751364 | 2024-09-20 | L 21:25 0.642, H 23:25 0.655 | 120.3 | 0.014 | time | printed: over two hours on the engine's clock |
| Bangor, ME 8414612 | 2027-08-13 | L 13:34 10.447, H 14:32 10.568 | 57.8 | 0.121 | height | printed: not explained |

**The rule.** NOAA's own: a high and a low less than two hours apart are
listed only when NOAA's heights for them differ by 0.100 ft or more. That
is one rule, and it does not fit the engine as it stands, because the
engine's times and heights are not NOAA's to the last digit: with 120
minutes and 0.10 ft the engine removes tides NOAA lists (six at Friday
Harbor alone). So the engine takes the part of it that removes no tide
NOAA lists anywhere it was tested: after the stands of 0004, a **near
stand** is removed, a high and a low less than 115 minutes and less than
0.095 ft apart, unless the tide before the pair or the tide after it is
itself within 120 minutes and 0.10 ft of its neighbor in the pair. The
margins are five minutes under NOAA's two hours and 0.005 ft under its
0.100 ft; the closest pairs NOAA lists are 118.5 minutes and 0.0977 ft
apart here. Where a neighbor is that close, three tides are in question
and all three stay, as before.

**What changed.** `engine.py`: `drop_stands` runs 0004's rule unchanged
and then `_drop_near_stands` (`NEAR_STAND_MINUTES`, `NEAR_STAND_FEET`,
`NOAA_STAND_FEET`). `STAND_MARGIN`, the time read on each side of a window
so that an answer does not depend on where the window starts, goes from
three hours to six: the pair, the pair beside it, and the pair that could
remove that one. Harmonic and subordinate stations both go through
`drop_stands`, so both change; a subordinate pair is judged in its own
times and heights, as NOAA's are. `raw_events`, the curve and the year
boundary (0031) are untouched.

**How much.** Against every list on hand, 316 lists at 178 stations,
110,591 NOAA tides: the engine printed 1,194 tides NOAA does not list and
now prints 584; NOAA's tides it does not print are the same 375 before and
after (271 at Port of West Sacramento, below), and none is newly left
out.

| NOAA's lists | Lists | Stations | NOAA tides | Extra before | Extra now | NOAA tides not printed, before and now |
|---|---|---|---|---|---|---|
| To the minute, harmonic | 222 | 125 | 84,394 | 314 | 102 | 32 |
| 6-minute grid (a year at seven stations) | 7 | 7 | 9,548 | 438 | 152 | 72 |
| Subordinate | 86 | 48 | 15,238 | 156 | 50 | 0 |
| Port of West Sacramento, CA | 1 | 1 | 1,411 | 286 | 280 | 271 |

Over all of 2027 at all 3,256 stations the engine printed 4,377,685 highs
and lows; 1,549 fewer now, at 146 stations (61 harmonic, 85 subordinate:
50 in Alaska, 34 in Florida, 34 in Washington, 8 in California, 7 in
Louisiana, 5 in Hawaii, 4 in Massachusetts, 2 in Rhode Island, 1 each in
Maine and the Virgin Islands), and none added. Most: Vineyard Haven and
Edgartown (104 each), Port St. Joe (58), Mangrove Point (46). In the nine
days around the pinned build (2026-11-01) 38 tides at 18 stations go. The
twelve stations with a printed calendar or booklet (0030, 0035) do not
change in 2027: not one tide.

**What is left**, in NOAA's to-the-minute and subordinate lists (152
tides):

- Pairs inside the margins: from 115 minutes up or from 0.095 ft up on the
  engine's numbers, which NOAA omits (Port San Luis, Anna Maria Key, two
  pairs at Friday Harbor).
- Pairs the engine puts just over two hours apart, 120.3 to 126.1 minutes,
  all very flat, which NOAA omits (Captiva, Christiansted, Charlotte Amalie,
  Corpus Christi). 0004 recorded these.
- Three tides in question, where the engine keeps all three, or keeps the
  other one of the outer two (Vineyard Haven, Vaca Key, Woods Hole, Cape
  Cod Canal, Galveston). Where it keeps the other one, a NOAA tide is not
  printed: the 32 above, all there before this change.
- Reference wiggles of 0.0024 ft or less that NOAA's subordinate lists do
  not show (Skan Bay, AK 12 tides, Christmas Bay, TX 6): whether such a
  wiggle exists at all turns on the fourth decimal of the reference curve.
- Bangor, ME, 2027-08-13: a low and a high 57.8 minutes and 0.121 ft
  apart, which NOAA omits, though it lists a pair 52.9 minutes and 0.102
  ft apart there on 2027-09-11. Not explained.

**Tests.** `tests/fixtures/extra-tides/`: eight of NOAA's answers, byte
for byte, with their SHA-256 in docs/DATA.md and in the test. In
`tests/test_golden.py`: Port Townsend's 2027 (1,387 tides), Rumford's nine
days and Redhook Bay's three now pass the accuracy gate whole (3 minutes,
0.05 ft, the same count); every tide still printed that NOAA does not list
is named with its cause (22, from 68 before); the two NOAA tides not
printed are the same two as before. Negative controls, each asserting
first that the sabotage changed the output: 0.08 and 0.09 ft leave Port
Townsend pairs; 0.10 ft removes the pair NOAA lists at Friday Harbor on
2027-12-29; 0.125 ft removes ten of NOAA's tides at Vineyard Haven; 110
minutes leaves pairs at Port Townsend and Redhook Bay; 120 minutes removes
the pair NOAA lists at Friday Harbor on 2027-03-17; 150 minutes, one rule
of 120 minutes and 0.095 or 0.10 ft, any height under two hours, 0.095 ft
at any spacing, and no guard each remove tides NOAA lists. On the engine
before this change 18 tests fail. One line of `KNOWN_DIVERGENCES` goes:
the Redhook Bay pair of 2026-11-06 is no longer printed. No tolerance was
loosened.

**Not known.**

- Whether NOAA's line is 0.100 ft or 0.030 m (0.0984 ft). No listed pair
  is printed 0.099 ft apart; about three would be expected if the line
  were 0.0984 ft.
- Which of the two outer tides NOAA lists when three are in question, and
  so how to remove the 32 NOAA tides the engine does not print.
- Why NOAA omits the Bangor pair of 2027-08-13.
- Why NOAA answers a year's request at seven stations on a 6-minute grid,
  and what rule that answer follows: it lists two lows in a row, which
  removing pairs cannot produce. Where the two answers differ, the engine
  now agrees with the to-the-minute one more often than with the other.
- Port of West Sacramento, CA (9416131): the engine's highs and lows are a
  median 18 minutes from NOAA's and 271 of NOAA's 1,411 have no engine tide
  within 45 minutes. This is not a stand; it was found here and not looked
  into.
- NOAA was asked about 2027 almost everywhere. Other years are only the
  saved lists and the fixtures (a day to a month each, 1946 to 2035, most
  of them November 2026), which agree.

**For the app.** TideCore has `dropStands` from 0004 (tide-hours #2) and
nothing for near stands, so the app shows the 1,549 tides in 2027 that the
site no longer does. To stay in step, in `Prediction.swift`:

1. After `dropStands` has removed every high/low pair less than 120
   minutes and less than 0.06 ft apart, flattest first, repeat until none
   is found: among adjacent pairs of a high and a low (either order) that
   are less than 115 minutes apart (strictly) and less than 0.095 ft apart
   (strictly), skip any pair where the event before it and the pair's
   first event are of different kinds, less than 120 minutes apart and
   less than 0.10 ft apart, or the pair's second event and the event after
   it are; of the pairs not skipped, remove the one with the smallest
   height difference, both events.
2. Read six hours of events on each side of the window before removing
   anything, not three (`STAND_MARGIN`), and for a subordinate station six
   hours plus the larger time offset plus 30 minutes, as now.
3. Apply it to subordinate stations after the offsets, to the sorted list,
   exactly as `dropStands` is applied.
4. Copy `tests/fixtures/extra-tides/` and assert the same lists: no extra
   tide at Port Townsend in 2027, four at Friday Harbor, and the named
   ones elsewhere.

The app is not changed here. Until it is, this is a stated difference
between the site and the app.

**Reversible.** Yes: set `NEAR_STAND_MINUTES` to 0 and the engine is 0004's
again (with the wider margin, which removes nothing by itself).

## 0037: Station pages link to their posters, and one page lists every calendar and poster (2026-11-13)

The Tide Hours shop on Etsy (0029) now also sells printable year-of-tides
posters, one town each, as digital downloads: Bar Harbor (station 8413320),
Eastport (8410140), Homer (9455558), Provincetown (8446121), La Jolla
(9410230) and Monterey (9413450). On 2026-11-13 the owner gave the six
listing ids from her live listings and asked for two things, to send more
of the site's readers to the listings: each of those station pages links
to its poster, as 0035 does for the calendars, and one page lists every
calendar and poster. The site had no such page. The listings were not
fetched for this change. The wording below is this change's, for the owner
to approve before it is merged.

**The poster list.** `src/tidehours/copy/posters.json` maps a station id to
its poster's Etsy listing id, year and title, as `calendars.json` does
(0035), and refuses what that list refuses: a listing id that is not digits
only, a year that is not a whole number from 2000 to 2099, a title that is
not "YEAR Tide Poster: Place" with the entry's own year or that carries one
of the words 0030 refuses, any other key, one listing under two stations,
and a station the catalog does not have. New: a listing that is also in the
calendar list stops the build. Each poster is listed under the station its
town's calendar is listed under; each of the six towns has exactly one
station in `calendars.json`. `--posters FILE` on the build and on
`check_site.py` names another list; it is for tests. There is no repository
variable.

**The poster sentence.** On that station's own page, right after the
calendar sentence (0035): "A printable 2027 year-of-tides poster for this
station is in the Tide Hours shop on Etsy: 2027 Tide Poster: Bar Harbor."
with the title as the link. The link is exactly
`https://www.etsy.com/listing/ID` with `rel="noopener"`, as in 0035: no
slug, no query string, no parameter of any kind, no click event, no price,
no image, no claim. It leaves with the build of January 1, 2028, as the
calendars do.

**The page.** `tide-calendars/` ("Printable 2027 tide calendars and
posters"), from `printables.py`, `copy/printables.json` and
`templates/printables.html.jinja`. It is built from the two lists and
nothing else: every town whose station page shows a calendar or poster
link in this build, under its state's name, states and towns in
alphabetical order. A town's name links to its station page, and after it
come the same links the station page carries, the calendar first:
"Bar Harbor: 2027 Tide Calendar: Bar Harbor, 2027 Tide Poster: Bar
Harbor". Above the list, two paragraphs: "Tide Hours sells printable 2027
tide calendars and year-of-tides posters, one town each, as digital
downloads in the Tide Hours shop on Etsy." and "They are listed here by
state. Each town's name links to its tide times on this site, and each
calendar or poster links to its listing on Etsy." The description is
"Printable 2027 tide calendars and posters from Tide Hours, one town each,
listed by state, with links to each town's tide times and its Etsy
listing." As published it lists 28 towns in 11 states and 34 listings.

- No price, image, claim, count or shop link on it, and no JSON-LD: nothing
  on this site is marked up as a product or an offer (0034).
- It is an indexed page: in the sitemap and `lastmod.json`, with the
  `dateModified` every sitemap page has. It is not in `llms.txt`, which
  still says nothing about Etsy (0029).
- The words follow what the build has, as the privacy section does in
  0035: with calendars only, "Printable 2027 tide calendars" and "each
  calendar"; with posters only, "Printable 2027 tide posters" and "each
  poster"; with calendars and posters of more than one year, no year. As
  published it is always the first form. The address stays
  `tide-calendars/` in each case.
- A build whose station pages show no calendar or poster link has no such
  page and no link to one. So the page leaves with the links on January 1,
  2028, and an empty pair of lists leaves no trace.

**The footer.** While the page exists, the footer of every English page,
the 404 page included, links to it after Privacy, Terms and About: "Tide
calendars and posters" ("Tide calendars" or "Tide posters" when the build
has one kind). The header's three links are unchanged. The Spanish
king-tide page's footer does not link to it: the page is in English and the
label has had no native-Spanish review (0029). 0029 kept shop links off
station, state and region pages because 3,700 links to a shop would read as
an ad on every page. This is one link to a page of this site, among the
footer's other page links, and no page links to Etsy that did not before
except the new one; it is still a pointer to things for sale on every page,
and the owner asked for it.

**What it changes in 0035.** "Only on that station's own page" now reads:
on that station's own page and on `tide-calendars/`. The privacy page's
section on the Etsy links (`/privacy/#shop`) is now picked by
`printables.notice`, which replaces `calendars.notice`, and its sentences
name the new page, so the two sentences the owner worded on 2026-11-12
change:

- No Etsy link: no section, as before.
- The print shop only (for example in 2028): 0029's sentence, unchanged.
- The print shop and a calendar or poster link, as the site is published:
  "The About and king tides pages, the tide calendars and posters page,
  and the station pages of towns with a printable calendar or poster, link
  to the Tide Hours shop on Etsy. This site sends nothing to Etsy. The
  link takes you to Etsy, where Etsy's own privacy policy applies."
- A calendar or poster link with the print shop off: "The tide calendars
  and posters page, and the station pages of towns with a printable
  calendar or poster, link to those calendars and posters in the Tide
  Hours shop on Etsy." and the same two sentences after it.

In the last two, a build with one kind names that kind only ("the tide
calendars page", "a printable calendar"). The last two sentences of each
are 0035's, word for word. The terms page names Etsy among the trademarks
as before. The print shop's sentence on the About and king-tide pages
(0035) is not changed: it still says "printable 2027 tide calendars for a
few towns" and does not name the posters or link the new page.

**Checked.** `check_site.py` reads the poster list as it reads the calendar
list, works out from each listed station page's own date which pages are
due the poster sentence, checks that sentence by 0035's rules (exactly one,
one link, exactly the listing's address, `rel="noopener"`, no click event,
between the tide tables and the closing notes, after the booklet and
calendar sentences), and takes it out before 0029's Etsy rules run on the
rest. New, `check_printables`: while any page is due a calendar or poster
sentence, `tide-calendars/` exists; its title, heading and two paragraphs
are exactly `printables.py`'s for those sentences; its towns are exactly
the due ones, in order, each with its station page's address and name and
each listing's exact address and title; it has one Etsy link for each
listing and no other, each `rel="noopener"` with no click event; and Etsy
is not in its JSON-LD. That page is the one page left out of 0029's rules.
Every page with `lang="en"` links to it exactly once and the Spanish page
not at all; with no sentence due there is no such page and no link to it
anywhere. The privacy section must be exactly `printables.notice`'s.
`check_page`'s rules (the required statements, the size limit, no broken
internal link) apply to the page as to any other.

**Accessibility sample.** `scripts/site_sample.py` adds the page, when the
build has it, and the station pages of the poster list to the pages
`make site-checks` audits. The page is a heading, two paragraphs, and a
heading and a list for each state. The list is styled as the station
lists are, in one column at every width: three selectors in `style.css`
gain `ul.printables`. It adds no script.

**Analytics.** None added. As in 0030 and 0035 the links have no event of
their own; whether GA4's Enhanced measurement records outbound clicks is a
setting in the property, with the owner.

**What it changes elsewhere.** The footer link changes the HTML of every
English page once, so the build that first carries it gives every page
that build's sitemap `lastmod`, and IndexNow announces the state, region,
king-tide and other pages that otherwise change rarely, along with the
station pages it announces every day (0011, 0028). The six station pages
gain the poster sentence, and the sitemap gains one URL. Views that arrive
from these links count toward the listings' Etsy views (0029).

**Tests.** `tests/test_station_posters.py`: the committed list is the
owner's six, each under its calendar's station, no listing in both lists;
bad entries are refused; the empty list leaves no trace; one poster puts
one link on its page and on the list page; the sentence after the calendar
sentence; the 2028 removal; and a negative control for each rule of the
sentence. `tests/test_printables.py`: the published page, word for word,
with its 28 towns and 34 listings in order, each town's links the same as
its station page's; the sitemap; the footer of every English page and not
the Spanish one; the words for each kind; no page and no link with nothing
to list or in 2028; the accessibility sample; and 21 negative controls for
`check_printables`. Each negative control asserts first that its sabotage
changed the build. `tests/test_station_calendars.py` now expects the list
page and the footer link wherever a calendar shows, and the new privacy
sentences. `tests/test_site.py` builds with an empty poster list too.

**Not checked.**

- The listings themselves: the ids are the owner's, and Etsy was not
  asked. The year, 2027, and the link text "2027 Tide Poster: Place" are
  this change's, written to match the calendars'; they were not read from
  the listings, whose own titles may differ.
- `make site-checks` (axe-core and pa11y) was not run on the machine this
  was written on; it runs on the pull request.

**Reversible.** Yes: empty `posters.json` and the next build has no poster
sentence; empty both lists and it has no list page and no footer link. To
remove the code, drop `posters.py`, `printables.py`, their three copy
files and two templates, the two includes, the footer link, the sample
lines and the checks, and put back `calendars.notice` and the two privacy
sentences in `copy/calendar_link.json` from 0035.

**For the app:** nothing changes.

Update, 2026-11-13 (night): with the twelve calendars added to 0035's list,
the page lists 40 towns and 46 listings. The page and its checks are
unchanged.

## 0038: Station pages: the next tide, and the chart above the table (owner, 2026-11-13)

On 2026-11-13 the owner approved the phase 2 layout proposal "all as
recommended". This is its first part, 2a, the station page (Q1, Q2, Q3 and
Q7, option A each). It changes the layout of the first screen and adds one
line. It does not change the look from PR #19, the H1, the two questions,
the king-tide callout's place or words, or the printable sentences' words,
place or count.

**The answer box** (amends 0032's first screen). The H1 and the two
questions keep 0032's exact wording, set smaller, in one box with both
days. Each listed time is wrapped (`span.times`, `span.ev`) so the script
can mark it; the text around the times, "Sunday, Nov 1: " and the
heights, is unchanged.

**The next-tide line** (amends 0002's role for the page's script). At
build time, `p#next` opens the answer box with the first day's highs and
lows in order, by date: "Friday, Nov 13, in order: high 2:25 AM, low
5:30 AM, high 11:34 AM, low 7:35 PM." A day with neither says "Friday,
Nov 13: no high or low tide predicted." It names the date, not "today"
(0032's rule for descriptions), so it is true whenever it is read; it is
what crawlers and readers without the script get (`Day.in_order`).

The script that already labels the days (0002) now also takes the first
high or low after the reader's clock from the times the build wrote in the
day tables, and replaces the line: "Next low tide: 7:35 PM (0.0 ft), in
2 h 5 min. The predicted tide is falling until then." After the day's last
tide it names tomorrow's first: "Next high tide: 3:29 AM tomorrow (3.7 ft),
in 7 h 29 min. The predicted tide is rising until then." It marks each time
in the answer that has passed (dimmed, with "passed: " for screen readers).
It never computes a tide, a height or a curve: the times, heights and
direction all come from the build's own table, and "in" is the clock's
difference to that time, so it is right across a daylight saving change.
When the next tide on the page is not the station's today or tomorrow, when
every tide on it has passed, or when the zone is unknown to the browser,
the build's line stays. The wording is the proposal's Appendix A; on
2026-11-13 the owner approved each line as written: the build sentence, the
absence sentence, the "tomorrow" form and the spoken "passed: ".

**The day cards.** The chart comes before the table in each day's card,
then the sun and moon line. From 60rem wide, the table and the sun and moon
sit beside the chart, and the two questions side by side. At 390×844 in
king-tide season, today's chart now starts about 1,065 px down Monterey's
page (the proposal measured 1,532 px before, on its mockup).

**King tides** (0015 unchanged). The callout keeps its place before day 1
and its words, with less padding and smaller type; its two links share a
line.

**The printable sentences** (0030, 0035, 0037 unchanged). A hairline and a
little space before the first of them, so they do not read as part of "The
rest of the week". No box, heading, icon or color.

**Header.** One row from 360 px wide; it wraps below that, as before.

**Weight.** Monterey's page grows by 3,514 bytes (1,090 gzip) and
`style.css` by 3,650 bytes (902 gzip). The largest station page in a
California build is 37,831 bytes, under check_site's 120,000.

**Checks.** `check_site.check_next`: every station page has exactly one
`p#next`, inside the answer box, and it is the first day's table's highs and
lows in order, written out in the check itself, or the absence sentence,
with no placeholder. `tests/test_next_tide.py` holds its negative controls
(the line removed, doubled, moved out of the box, reordered, a wrong time,
tomorrow's date, "Today", a placeholder, and a table that no longer
matches), each asserting first that its sabotage changed the page.
`tests/test_today.py` runs the shipped script under Node against the
built rows: before the first tide, between tides, at the minute of a tide,
after today's last (the "tomorrow" form), after every tide, a missed build
and a clock behind the build, an unknown zone, and the fall-back day in New
York. `test_station_title_shape_and_lead_answer` passes as written and
asserts the line.

**Not changed.** A high or low that rounds to midnight stays in the day
the table already lists it under, so the line can end "low 12:00 AM." as
the answer and the table do (for example station 9414811 on 2026-11-13).

**Reversible.** Yes: drop `p#next` and the wrappers, the script's
`tidehoursNext`, `check_next`, the new style rules, and put the chart back
after the table.

**For the app:** nothing changes.

## 0039: Hubs in coast order, with the day's tides on region pages (owner, 2026-11-14)

Phase 2b of the layout proposal the owner approved on 2026-11-13 (Q4 and
Q5, option A each). On 2026-11-14 she approved the California order and
every line of wording below as written. The look from PR #19 is unchanged.

**State pages: coast order** (`copy/region_order.json`, `site.coast_order`).
A state listed in the file has its regions in the file's order, and the
file must name each of its regions exactly once; the build stops on an
unknown or missing region, a region listed twice, a state the site does not
name, or the "other" group. Only California is listed, in the owner's
order: down the north coast, into San Francisco Bay and the Delta rivers,
then back out to the coast and south (Outer Coast, San Francisco; Humboldt
Bay; San Francisco Bay; San Pablo Bay; Carquinez Strait; Suisun Bay;
Sacramento River; San Joaquin River; Mokelumne River; Outer Coast, Port
San Luis; Monterey Bay; Santa Barbara Channel; Santa Barbara Islands; San
Pedro Channel; Southern California). Every other state's regions go north
to south by the average latitude of their stations; on Florida's page, that
interleaves the Atlantic and Gulf regions. The "other" group keeps its
alphabetical order. Stations without a region stay last.

- The lead ends ", north to south." when a state has more than one region.
- With more than three regions, a collapsed "Jump to a region, north to
  south (15)" lists them, linking to each region's section.
- Each region heading gains its count, "20 places" or "1 place".
- A find box, "Find a place in California", filters the names already on
  the page as you type: "1 place matches “half moon”.", "12 places match
  “bay”.", or "No place on this page matches “xyz”. Try the town, beach or
  bay name." It ignores case, accents and the ʻokina, and also matches a
  station's searched name from `copy/place_names.json` ("Maui"). The
  page's script adds the box, so a page read without the script has none.
  No request is made, and nothing typed leaves the page. The "other"
  group's page has no box, jump list or lead change.

**Region pages: the day's highs and lows.** Under the lead, "High and low
tides, Friday, November 13, 2026 (Pacific Time; heights on each place's
page)", then each place's row adds its times for that day, computed at
build time from the same `Day` as its station page: "High 2:25 AM, 11:34 AM
Low 5:30 AM, 7:35 PM". Times only, so no height appears without its datum.
A day without either says "no high or low tide predicted", and one without
a high or a low says "no high tide" or "no low tide", as the descriptions
do (0032). The 11 regions whose stations span two zones (on the Florida
panhandle, in Alaska and one in Texas) say "(local time at each place; heights on
each place's page)". A region whose stations have different dates gets no
heading and no times, as before; at 11:20 UTC no region does (0002). The
rows stay alphabetical.

**Amends 0028:** region pages now change every day, so their sitemap
`lastmod` moves daily and IndexNow announces the 304 indexable region pages
each day, about 3,560 URLs a day against its 10,000 limit. Whether that
changes how often search engines crawl them was not studied.

**Weight,** on a full build pinned to 2026-11-13: the largest region page,
Florida Keys, goes from 24,300 to 60,352 bytes (3,779 to 7,048 gzip). The
California state page goes from 19,186 to 23,003 bytes, and `style.css`
grows by 2,475 bytes (503 gzip). The largest page of the build is still
the Spanish king-tide page, at 96,591 bytes, under 120,000.

**Checks.** `check_site.check_hubs`: each state page lists every region once,
in `coast_order`'s order, with the stations without a region last; each
region page lists exactly its stations; and under a dated heading each
row's times are its station page's first-day highs and lows, written out in
the check itself. The station page's date must be the heading's. Without a
heading, no row shows times. `tests/test_hubs.py`: the owner's order, the
order file's refusals, north to south for the rest, the built pages' words,
the find script under Node (matches, no match, an empty box, case and
spaces, accents and the ʻokina, a searched name), and eight negative
controls for `check_hubs`. `tests/test_indexnow.py` now expects a new day to
change the region pages as well as the station pages, and nothing else.

**Reversible.** Yes: drop the order file, `coast_order`, the hub heading and
times, the find script and their styles and checks, and the state and
region pages are as before.

**For the app:** nothing changes.

**Added later (2026-11-14, wording pending the owner's approval): a passed
day says so.** A region page holds one day, its stations' date at 11:20
UTC, so from midnight at its stations until the next build that day has
passed: for a few hours before dawn on the mainland, and for about 21
hours a day in Guam and the Northern Mariana Islands. The station pages
already say so (0038); a region page now does too. An empty status box
above the dated heading carries the region's zones (`data-tz`, space
separated), and the page's script fills it when the date has passed in
every one of them (so a region in two zones waits for the later midnight):
"Today, Sunday, November 15, 2026, is not on this page yet. The times below
are for Saturday, November 14, 2026, which has passed. The site updates
once a day; each place's page also has the next day's tides." The heading
and times stay as built; a clock behind the build, an unknown zone or no
script shows nothing. `tests/test_today.py` runs the script under Node.

## 0040: A find box over a static list, and the home page by coast (owner, 2026-11-14)

Phase 2c of the layout proposal the owner approved on 2026-11-13 (Q6, option
A). On 2026-11-14 she approved every line of wording below as written.

**States by coast** (`site.COAST_GROUPS`). Under "Choose a state or
territory", the home page groups the states: "Pacific coast, north to
south" (Washington, Oregon, California); "Alaska"; "Hawaii and the Pacific
islands" (Hawaii, Guam, the Northern Mariana Islands, American Samoa, the
U.S. Minor Outlying Islands); "Atlantic coast, north to south" (Maine to
Florida, with Pennsylvania and the District of Columbia where their rivers
meet the coast); "Gulf Coast, east to west" (Florida to Texas); "Caribbean"
(Puerto Rico, the U.S. Virgin Islands); and "Other" (stations without a
state). Florida has a coast in two groups and is listed in both, with the
same link. A state in no group stops the build, so none can fall off the
page. Each group is an `h3` naming its `ul.states`.

**Find a tide station** (amends 0034's "the site has no search": the home
page now filters a static list, but there is still no search page and no
`SearchAction`). The build
writes `/places.json`: one row per station page, `[id, display name]`,
with the searched-for name from `copy/place_names.json` as a third item for
the five stations that have one. It is 132,997 bytes, 40,283 gzip (CloudFront
compresses it, `infra/site.yaml`), and is not in the sitemap. The home
page's script puts a box, "Find a tide station by town, beach or bay", under
the lead. It fetches `/places.json` from this site the first time the box
is focused, never before, and filters it in the browser. Nothing typed
leaves the page. From two letters on, it lists at most 12 stations, each
linking to its page, and says "1 station matches.", "2 stations match.",
"The first 12 of 40 stations that match. Type more to narrow them.", or
"No station name matches “xyz”. Try a nearby town, or pick a state below."
If the list does not load: "The list of places did not load. The states
below list every station." It ignores case, accents and the ʻokina, as the
state pages' box does (0039). Without the script, or without `fetch`, there
is no box, and the states list every station as before.

**Weight.** The home page goes from 7,195 to 10,985 bytes (2,097 to 3,497
gzip) with the groups and the script; the list costs nothing until someone
uses the box.

**Checks.** `check_site.check_places`: `/places.json` is exactly the
station pages of the build, in id order, each with its display name and
its searched name when it has one; and the home page shows
`site.coast_groups` for the states of the build. `tests/test_home_find.py`:
every state in a group and Florida in two, the built home page, the list,
the find script under Node with the full catalog's list (two matches for
"half moon", "Maui" by its searched name, nothing for one letter, the
first 12 for "bay", no match, a list that fails to load, and one fetch,
on first use), and seven negative controls for `check_places`.
`test_jsonld` still refuses `SearchAction`.

**Reversible.** Yes: drop the groups, the anchor, the script, the list and
their styles and checks, and the home page is as before.

## 0041: A tide gifts page lists every Tide Hours product, by kind and by town (2026-11-14)

The owner asked for more
Google visitors to the Tide Hours products for holiday gift searches ("tide
chart gift", "Bar Harbor tide calendar 2027", "tide art print"). The site
already had `tide-calendars/` (0037), which lists the printable calendars
and posters by state for a reader who wants a town's calendar. This page is
for a reader who wants a gift: every product the site can link to, grouped
by kind, and by town within a kind. The owner approved the page and its
wording on 2026-11-14 with two changes, both below: the Maine Coast
hardcover waits until she has checked her author copy, and the products
listed that day (two more tide rings prints and the winter solstice print)
are added. The listings were not fetched for this change.

**Nothing forbids it.** No decision here freezes the site or rules out a
new page. 0029 kept shop links off station, state and region pages, and
0037 added one footer link to a page of this site on the owner's request;
this change adds a second footer link of the same kind and no link to a
shop from any page that did not have one, apart from the new page.

**The page.** `tide-gifts/` (the address follows `tide-calendars/` and
`king-tides/`), from `gifts.py`, `copy/gifts_page.json` and
`templates/gifts.html.jinja`. Title and heading "Tide chart gifts and tide
art prints" ("Tide chart gifts" when the build has no art print). A lead
that says each one is made by Tide Hours and that the tide gifts are "art,
not for navigation, and not a NOAA product", a sentence on how the page is
listed, then one section per kind, in this order, each with a sentence on
what the thing is:

- **Custom tide chart prints:** the print shop's made-to-order print
  (0029), with one link to the shop's own address. Shown only when
  `PRINT_SHOP_URL` is set, as it is on the live site. It links to the shop
  and not to a listing, because the listing ids of the custom print and its
  occasion versions are not marked live in the product notes the owner
  keeps for each listing.
- **Winter solstice print:** the made-to-order daylight print for the
  solstice of December 21, 2026, one line with its listing. Its sentence is
  the wording already approved on its live Etsy listing, with only its first
  two sentences of the second paragraph joined ("Made to order as a digital
  file" and the places it works): "The winter solstice in your city,
  December 21, 2026: the shortest day of the year, and the first bar on the
  page. After it come the 364 days to December 20, 2027, one thin bar for
  each, from midnight at the top to midnight at the bottom, so you can
  watch the light come back through spring to the long days of June and
  out again. Made to order as a digital file, for any city in the 50
  states, Puerto Rico or the U.S. Virgin Islands; not interior or northern
  Alaska, Guam, the Northern Mariana Islands or American Samoa." It shows
  sun, not tide, so the page's tide wording does not describe it.
- **Tide rings art prints, year-of-tides posters, printable calendars and
  tide blanket patterns:** one line per town, alphabetical: the town's
  name linked to its station page, the state, and the listing linked by
  its title.
- **Printed tide tables:** each book, linked by its cover title, with the
  towns it covers, each linked to its station page.
- **Moon phase calendars:** one line each, no town. The sentence says they
  show the moon, not the tide.

**The lists.** The calendars and posters are exactly the ones the station
pages of this build link to (0035, 0037); this page adds no id to them. The
other products are in `copy/gifts.json`, a list of entries of five kinds
(`daylight`, `rings`, `blanket`, `moon`, `book`) with the Etsy listing id or
ASIN, the year, a title in a fixed shape ("2026 Winter Solstice Print: The
Light Returns", "2027 Tide Rings: Bar Harbor", "2027 Tide Blanket Pattern:
Half Moon Bay", "2027 Moon Phase Poster: US Time Zones", "2027 Tide
Tables: Maine Coast"), the station for a town-bound entry, the format and
the towns for a book, **`live`, the date its listing was marked live**,
and, optionally, **`until`, the first day it no longer shows**, read in
Pacific time (the shop's own). A solstice print must carry `until`, and a
list may hold at most one, since its sentence names its dates. An entry without a `live` date, or with anything but a date
there ("draft", "LISTED", an empty string), stops the build, as do a slug,
a whole address, a claim word, a price, an unknown kind or key, a listing
listed twice or also in the calendar or poster list, and a station the
catalog does not have, an `until` that is not a date or not after `live`,
and a second solstice print. As committed it holds the ten entries marked
live in the owner's product notes on 2026-11-13 and 2026-11-14: the winter
solstice print (`until` 2026-12-22, the day the owner delists it), tide
rings for Bar Harbor, Half Moon Bay, Monterey and San Francisco, tide
blanket patterns for Bar Harbor and Half Moon Bay, and the three moon phase
calendars. The hardcover "2027 Tide Tables: Maine Coast" (ASIN B0HRP6Z64Q,
marked live) is left out until the owner has checked her author copy, so
the "Printed tide tables" section, the privacy page's "Book links" section
and Amazon's name on the terms page do not render; adding its entry back
brings all three. `booklets.json` (0030) is still empty. `--gifts FILE` on the build and
on `check_site.py` names another list; it is for tests.

**The links.** Exactly `https://www.etsy.com/listing/ID` or
`https://www.amazon.com/dp/ASIN`, `rel="noopener"`, as on the station pages
(0030, 0035): no slug, query string, Associates tag (even with 0016's
switch on), tracking parameter or click event. No price, sale, discount,
image, rating or claim anywhere on the page. The Etsy shop's 20% sale
(November 20 to December 2) is left out: the site states no prices, and the
daily build at 11:20 UTC would keep a sale sentence up for hours after the
sale ends in Pacific time, or longer if a publish failed.

**Structured data.** None added. The page carries the `dateModified` every
sitemap page has (0034) and no JSON-LD: there is nothing on it that
schema.org can describe accurately without `Product` and `Offer`, which
0034 rules out, and a `Book` or `ItemList` of other sites' pages would be
markup for things this site does not hold. Etsy and Amazon are never in
its JSON-LD.

**When it exists.** Only while an entry of `gifts.json` shows: its year is
not over by the build's date (UTC), its `until`, if any, has not come by
the build's date in Pacific time, and a town-bound one's station has a page
in the build. The solstice print leaves with the first build on or after
midnight, December 22, 2026, Pacific: the daily build of December 22 at
11:20 UTC. The December 21 build stays up until then, so the page lists it
for about three hours after midnight Pacific on December 22. The calendars, posters and custom print alone make no
page, because `tide-calendars/` and the print shop's own link already list
them. So the build of January 1, 2028 has no gifts page and no footer link
to one, with nobody editing a file; the About and king-tide pages keep the
shop link.

**Links to it.** The footer of every English page, the 404 page included,
links to it after "Tide calendars and posters": "Tide gifts". That is the
link from the home page and from every town's station page. The Spanish
king-tide page's footer does not (0029, 0037). No page body links to it,
and it is not in `llms.txt`, which says nothing about Etsy or Amazon.

**Indexing.** In the sitemap and `lastmod.json`. The footer link changes
the HTML of every English page once, so the first build with it gives every
page that build's `lastmod` and IndexNow announces every page once (0011,
0028), as 0037's footer link did.

**Privacy and terms.** The privacy page's Etsy section (`/privacy/#shop`)
names the new page while it links to Etsy (`gifts.shop_notice`); every
earlier case is unchanged. As published: "The About and king tides pages,
the tide calendars and posters page, the tide gifts page, and the station
pages of towns with a printable calendar or poster, link to the Tide Hours
shop on Etsy. This site sends nothing to Etsy. The link takes you to Etsy,
where Etsy's own privacy policy applies." While the page lists a book (none
as committed), the
Amazon section (`/privacy/#booklets`) reads, under "Book links": "The tide
gifts page links to printed tide tables that Tide Hours publishes and sells
on Amazon. They are plain links, not affiliate links, and this site sends
nothing to Amazon. A link takes you to Amazon, where Amazon's own privacy
notice applies." (with "Some station pages, and the tide gifts page, link
to ..." when a station booklet also shows). The terms page then names
Amazon and Etsy among the trademarks. The "no ads" sentence is unchanged.

**Checked.** `check_site.py` works out from the build what the page must
list (`gift_listing`: the calendars and posters due on the station pages,
the live entries whose year is not over on the date the station pages say
the build was made and whose `until` has not come on the date a Pacific
station page shows, and the custom print when the shop address is set),
and `check_gifts` fails the build if the page is missing or present when it
should not be; if its title, heading, two paragraphs, section headings or
section sentences differ; if its lines or their links differ or are out of
order; **if it links to any Etsy listing or Amazon book that it does not
list, which covers one not marked live**, or to one twice; if a link's rel
is not `noopener` or it has a click event; if Etsy or Amazon is in its
JSON-LD; if it names a price, sale, discount or claim; or if an English
page does not link to it exactly once or the Spanish page links to it.
0016's and 0029's rules leave this page to `check_gifts`, and still hold
for every other page; the privacy and terms pages may name Amazon and Etsy
in words while the page links to them, never with a link. The privacy
page's Amazon section must be exactly `gifts.book_notice`'s.

**Accessibility sample.** `scripts/site_sample.py` adds the page when the
build has it. It is a heading, two paragraphs, and a heading, a sentence
and a list for each kind, styled as `ul.printables`; no new CSS and no
script.

**Tests.** `tests/test_gifts.py`: the committed list is exactly the ten
listings marked live, with no book; 27 bad entries are refused, six of them
a missing or non-date `live` and six about `until` or the solstice print; the
published page word for word, its 57 outbound links (40 calendars, 6
posters, 10 gifts and the shop), towns in order; with no book entry, no
file of the published build links to or names Amazon; the solstice print
shown at 23:59 on December 21 Pacific and gone at midnight, and check_site
failing a page that still lists it past its `until`; no price, sale, rating
or product markup; the footer of every English page and not the Spanish
one; the sitemap and not `llms.txt`; the privacy and terms pages; the shop
off; a one-town book; a moon calendar alone; the 2028
build; an empty list, and calendars, posters and the custom print with no
gift, both without a page; the affiliate switch on; the accessibility sample;
and 25 negative controls, three of them links to a listing or book that is
not marked live. `tests/conftest.py` points `gifts.load()` with no path at
an empty list for the whole test session, so the other test modules stay
about what they test; `test_gifts.py` names the committed list wherever it
means the site as published.

**Not checked.** The listings themselves: their ids are from the owner's
notes, and Etsy and Amazon were not asked. The link titles are this
change's, written to match the calendars' and posters'; the listings' own
titles are longer. The Maine hardcover waits for the owner's author copy.

**Reversible.** Yes: empty `gifts.json` and the next build has no page and
no footer link. To remove the code, drop `gifts.py`,
its two copy files and template, the footer link, the privacy and terms
cases in `gifts.shop_notice` and `gifts.book_notice`, the sample line,
`check_gifts` and `tests/conftest.py`.

**For the app:** nothing changes.

Update, 2026-11-14 (evening): four more products went live and are added
at the owner's request ("Yes, add them"), with two new kinds in
`copy/gifts.json`:

- **`custom`**, a made-to-order print with no year and no town: "Your Year
  In Tides" (Etsy 4617340915) and "Beach Wedding Welcome Sign"
  (4617341518). They are listed under "Custom tide chart prints", after the
  print shop's own sentence and shop link when that link is on, and alone
  under the heading when it is off. With no year, only an `until` would take
  one off the page, so the page no longer leaves on January 1, 2028: from
  then it lists the custom prints alone.
- **`stitch`**, a cross-stitch pattern of a town's tide rings, one station
  each: San Francisco (4617334117, station 9414290) and Bar Harbor
  (4617336719, 8413320), under a new section, "Cross-stitch patterns",
  after the blanket patterns. The meta description's list of kinds gains
  "cross-stitch patterns".

Each entry of the two kinds carries `about`, one or two sentences shown
after its link, and each is the listing's own approved description, word
for word: the first sentence of the custom prints', the first two of the
patterns'. The section sentence for the patterns joins three sentences of
their shared description, word for word. `about` is refused if it is not
plain sentences or carries a price, a claim word or markup. `check_site.py`
now also checks each line's words (`gifts.line_text`), so a changed or
dropped `about` fails the build, as does a link to either new kind's
listing that the list does not carry. No new decision number: like 0035's
and 0037's later lists, this adds listings, and the two kinds follow this
decision's rules.

Update, 2026-11-14 (late): more listings went live that afternoon
and are linked at the owner's request, each id from the line "LISTED
2026-11-14 as ID" in its product notes. The listings were not fetched.

- **Seven in `copy/gifts.json`**, each marked live on 2026-11-14: tide
  rings for Ogunquit (station 8419317), Cape May (8536110), Myrtle Beach
  (8661070), Tybee Island (8670870), Newport (9435380) and Long Beach
  (9440581), and the made-to-order year-of-daylight print. Each town's station is
  the one its calendar is listed under, and the one its listing names as
  the NOAA station it is computed for; `test_gifts.py` now checks that a
  town is under one station in every list.
- **A new kind, `sun`**, a year-of-daylight print: no town, a year, a
  title "YEAR Year of Daylight Print: Place" ("Any City" for the
  made-to-order one) and `about`. It has its own section, "Year-of-daylight
  prints", after the solstice print, with the sentence "The 2027 hours of
  daylight in one city, day by day. They show the sun, not the tide.", as
  the moon calendars' sentence says they show the moon. The entry's
  `about` is the first two sentences of its listing's description, word
  for word. The meta description's list of kinds gains "year-of-daylight
  prints". The six one-city year-of-daylight prints of the same afternoon
  (Anchorage, Seattle, New York, San Francisco, Singapore, Sydney) are
  not listed: the site has station pages, not city pages, and the brief
  was to list only the made-to-order one.
- **Two in `copy/posters.json`** (0037): San Francisco (9414290) and Half
  Moon Bay (9414131). Their station pages carry the poster sentence, and
  `tide-calendars/` lists them, now 41 towns and 48 listings. San
  Francisco has no calendar, so its page has the poster sentence alone
  and its line on `tide-calendars/` the poster alone; 0037's code already
  handled a poster without a calendar, though its six towns all had one.
  The gifts page lists both under "Year-of-tides posters".

Station pages still link only their calendar and poster (0029, 0035,
0037): a tide rings print is linked from the gifts page, which every station page's footer links to, and not from its town's
station page. A sentence for those on station pages would be a new
decision.

Update, 2026-11-14 (evening): the owner paused every knit, crochet and
cross-stitch pattern listing on Etsy, to be sold elsewhere later, so
`copy/gifts.json` no longer lists the tide blanket patterns (Bar Harbor,
Half Moon Bay, Newport, Ogunquit, Tybee Island, Fernandina Beach) or the
cross-stitch patterns (San Francisco, Bar Harbor, Monterey, Half Moon Bay,
and the custom one), and the page's two pattern sections and their words
in its description leave with them; the `blanket` and `stitch` kinds stay
in the code for when they are listed again.

Update, 2026-11-14 (night): seven more digital listings went live that
day and are linked at the owner's request, each id from the line "LISTED
2026-11-14 as ID" in its product notes. The listings were not fetched.
Three new kinds in `copy/gifts.json`, none bound to a town and none on a
station page (the site has station pages, not city or river pages):

- **`sunrise`**, a printable sunrise and sunset calendar for one city: a
  year, a title "YEAR Sunrise and Sunset Calendar: Place" and `about`.
  Anchorage (4617494392) and Seattle (4617485993), of 2027, under a new
  section, "Sunrise and sunset calendars", after the year-of-daylight
  prints, with the sentence "The 2027 sunrise and sunset times in one
  city, a month to a page. They show the sun, not the tide." They are not
  put under "Year-of-daylight prints": they are calendars, not prints, and
  that heading would not describe them.
- **`sky`**, a night sky print for one city: a year, a title "YEAR Night
  Sky Print: Place" and `about`. New York (4617489617) and Seattle
  (4617500424), of 2027, under a new section, "Night sky prints", after
  the moon phase calendars, with the sentence "The 2027 night sky over one
  city. They show the sky, not the tide. Not a USNO or NASA product."
- **`river`**, a river year print: a title "Water Year YEAR Print: River"
  and `about`, and no `year`. Yellowstone River (4617481843), Russian
  River (4617492188) and Mississippi River (4617493412), each of the 2026
  water year (October 1, 2025 to September 30, 2026), under a new and last
  section, "River year prints" (the listings' own Etsy section is "River
  Year Prints"), with the sentence "Art from USGS daily streamflow data.
  They show a river, not the tide. Not a USGS product." A river print's
  water year is over before it is sold, so a year would take a live
  listing off the page on January 1, 2027; like a custom print, only an
  `until` ends it, and the build of January 1, 2028 lists the custom
  prints and the river prints.

Each entry's `about` is the first sentence of its listing's own
description, word for word. The source notes in the section sentences
("Not a USNO or NASA product", "Art from USGS daily streamflow data", "Not
a USGS product") are the listings' own words; the rest of those sentences
and the three headings are this change's, put to the owner in its pull request. The meta
description's list of kinds gains "sunrise and sunset calendars", "night
sky prints" and "river year prints". The page's title, intro and footer
link are unchanged: its intro already says the tide gifts are drawn from
the site's predictions, and each new section's sentence says what it
shows instead. The four other sunrise and sunset calendars (New York, San
Francisco, Singapore, Sydney) are drafts, not live, and are not listed.

Update, 2026-11-14 (late night): eight more river year prints went live
that day and are linked at the owner's request ("Add all 8"), each id
checked against the line "LISTED 2026-11-14 as ID" in its product notes.
The listings were not fetched. All are `river` entries after the first
three, in this order: Potomac River (4617545168), Delaware River
(4617536713), Merrimack River (4617547222), American River (4617564366),
Sacramento River (4617556217), "American and Sacramento" (4617567212, the
two rivers side by side), "American and Sacramento Map" (4617572373, the
Sacramento "Where They Meet" map) and "Arkansas and Little Arkansas Map"
(4617637616, the Wichita "Where They Meet" map). The titles after
"Water Year 2026 Print: " are the owner's; each `about` is the first
sentence of its listing's own description, word for word. No new kind,
section or sentence: a print of two rivers, or a map of where they meet,
is still a river year print of the 2026 water year, and the section's
sentence ("They show a river, not the tide") reads as well for two. The
page now lists eleven river prints, and the build of January 1, 2028
lists the custom prints and those eleven.

Update, 2026-11-15: the Harpers Ferry "Where They Meet" map, of the
Potomac and the Shenandoah, went live that day and is linked after the
Wichita map, its id checked against the line "LISTED 2026-11-15 ... as
Etsy listing 4617656280" in its product notes. The listing was not
fetched. Its title is "Water Year 2026 Print: Potomac and Shenandoah Map",
proposed for the owner's approval with this change, and its `about` is
the first sentence of its listing's own description, word for word. No
new kind, section or sentence. The page now lists twelve river prints,
and the build of January 1, 2028 lists the custom prints and those
twelve.

Update, 2026-11-15 (evening): sixteen more digital listings went live
that day and are linked at the owner's request, each id checked against
the line "LISTED 2026-11-15 as Etsy listing ID" in its product notes. The
listings were not fetched. One is a thirteenth river print, "Water Year
2026 Print: Two Rivers at Sacramento" (4618068249; "Two Rivers at
Sacramento" is the print's approved title), after the American and
Sacramento side by side and before the three maps. The other fifteen are
of five new kinds in `copy/gifts.json`, none bound to a town and none on a
station page. None has a `year`: like a river print, each is of a record
already made or is made to order, so a year would take a live listing off
the page, and only an `until` ends it.

- **`aurora`**, a year of geomagnetic storm days: a title "Northern
  Lights Print: Geomagnetic Storm Days MON YEAR to MON YEAR" and `about`.
  One listing (4618073834), of November 2025 to October 2026, under
  "Northern lights print", after the night sky prints, with the sentence
  "A year of geomagnetic storm days, from NOAA Space Weather Prediction
  Center data. It shows space weather, not the tide. A storm day does not
  mean the aurora was seen anywhere in particular. A record of the past,
  not a forecast. Not a NOAA product."
- **`sealevel`**, a tide station's whole record of monthly mean sea
  level: a title "Sea Level Print: Place" and `about`. New York
  (4618070585) and San Francisco (4618080886), under "Sea level prints",
  after the river prints, with the sentence "Art from NOAA tide station
  data. They show monthly mean sea level, not the tide. A picture of the
  record, not a chart for reading values. Not a NOAA product."
- **`seatemp`**, a year of daily water temperature at one station: a
  title "YEAR Sea Temperature Print: Place" and `about`. Cape May
  (4618086106), Lewes (4618083537), Myrtle Beach (4618088560), Tybee
  Island (4618088223) and Wrightsville Beach (4618085735), each of 2025,
  under "Sea temperature prints", with the sentence "Art from NOAA
  National Data Buoy Center data. They show the temperature of the water,
  not the tide. Each shows what its station recorded in one year; it does
  not say what the water will be on any day to come. Not a NOAA product."
- **`land`**, the land around one place as stacked elevation profiles: a
  title "In Profile Print: Place" and `about` ("In Profile" is the
  owner's name for the set, and "Land Prints" its Etsy section). Crater
  Lake (4618189896), Grand Teton (4618192599), Lake Tahoe (4618179625),
  Mount Hood (4618188565), Mount Rainier (4618192886) and Mount Shasta
  (4618197440), under "Land prints", with the sentence "Art made from U.S.
  Geological Survey elevation data. They show the shape of the land, not
  the tide. Not a USGS product."
- **`normals`**, the made-to-order "Your Town's Typical Year"
  (4618178774): a title in the listing's own words, as a custom print's,
  and `about`, under a last section, "Typical year prints", with the
  sentence "A year of normal weather in one U.S. town, made to order from
  NOAA's 1991–2020 climate normals. They show the weather, not the tide.
  Not a forecast and not the weather of any single year. Not a NOAA
  product." It is not put under "Custom tide chart prints", though that
  is its Etsy section: it is not a tide chart.

The sea temperature and sea level prints name towns the site has station
pages for, but they are not bound to them: a line that links a town's
name to its tide page says the gift is of that page's tides, and these
are of another record. Within each new section the lines are by place,
A to Z. Each entry's `about` is the first paragraph of its listing's own
description, word for word (for the Two Rivers print, its first
sentence). The section sentences are made of the listings' own words,
shortened: their source notes ("Art from NOAA tide station data", "Art
from NOAA National Data Buoy Center data", "Not a NOAA product", "Not a
USGS product") and their cautions ("A storm day does not mean the aurora
was seen anywhere in particular", "A record of the past, not a forecast",
"A picture of the record, not a chart for reading values", "it does not
say what the water will be on any day to come", "not a forecast and not
the weather of any single year"). What joins them, with "not the tide" as
each of this page's other sections says of its own kind, and the five
headings and the link titles are this change's, put to the owner in its
pull request. No price, image or claim, as before. The meta description's list of kinds gains "a
northern lights print", "sea level prints", "sea temperature prints",
"land prints" and "typical year prints". The page's title, intro and
footer link are unchanged. The page now lists 49 entries of
`copy/gifts.json`, and the build of January 1, 2028 lists the custom
prints, the thirteen river prints and the fifteen new prints.

Update, 2026-11-16: four made-to-order occasion prints that went live on
2026-11-15 are linked at the owner's request, each id checked against the
line "LISTED 2026-11-15 as Etsy listing" in its kit's `FIELDS.txt`. The
listings were not fetched. They are `custom` entries, after the wedding
sign under "Custom tide chart prints", in the order they were listed: "New
Home Tide Chart Print" (4618270033), "New Grandparents Tide Chart Print"
(4618271113), "Beach Vacation Tide Chart Print" (4618277948) and "Adoption
Day Tide Chart Print" (4618278782). Each link title is the occasion its
listing's title opens with and "Tide Chart Print", put to the owner in the
pull request; each `about` is the first paragraph of its listing's own
description, word for word, one sentence. The new home print's says "first
home", and "first" is a claim word (`booklets.CLAIMS`), so `gifts.py` now
takes the phrase "first home", and only it, out of an `about` before
looking for a claim; "The first print ... at your first home" is still
refused. These four add no kind, section, sentence or heading.

The same day, seven more listings went live and are linked at the
owner's request, with the ids the owner's session gave once they were
listed (2026-11-16); the kits' `FIELDS.txt` hold the approved wording.
The listings were not fetched.

- **Four `land` prints**, "In Profile Print: Place", under "Land prints"
  among the six of 2026-11-15, by place A to Z: Badwater Basin
  (4618905514), Denali (4618898243), Mount Whitney (4618904046) and
  Yosemite Valley (4618902572). Their data and their kind are the same
  as the six's, so the section's sentence holds for them.
- **A new kind, `depth`**, the land with the floor of its lake or bay
  ("Above and Below", the owner's name for the set; "Land Prints" is its
  Etsy section): a title "Above and Below Print: Place" and `about`, no
  town and no year. Crater Lake (4618908156), Lake Tahoe (4618909654)
  and Monterey Bay (4618902435), under a new section, "Above and Below
  prints", after "Land prints", with the sentence "Art made from U.S.
  Geological Survey and NOAA elevation and survey data. They show the
  shape of the land above the water and below it, not the tide. Not a
  USGS or NOAA product." They are not put under "Land prints": that
  section's sentence says USGS elevation data and the shape of the land,
  and the Monterey Bay print is mostly seafloor, from NOAA's CUDEM model.
  The sentence is made of the listings' own words ("art made from
  elevation and lake-floor survey data", "Not a USGS product", "Not a
  NOAA product", "above and below its surface"), shortened, with "not the
  tide" as the other sections say it.

Each `about` is the first paragraph of its listing's own description,
word for word. The heading, the sentence and the link titles are this
change's, put to the owner in its pull request. The meta description's
list of kinds gains "Above and Below prints". The page now lists 60
entries of `copy/gifts.json`, and the build of January 1, 2028 lists six
custom prints, the thirteen river prints and twenty-two other prints with
no year.

## 0042: A share image and home-screen icons (2026-11-14)

A link to tidehours.com shared in a message or a post showed no picture,
and a page saved to a phone's home screen had no icon of its own: the site
had `og:title`, `og:description` and `og:url`, and `/favicon.svg`, and
nothing else. The owner asked for one site-wide share image and the
icons, in the Tide Hours style.

**The share image.** `/share.png`, 1200 x 630, about 70 KB, in the print
shop's Night palette (night #0f2238, cream #f4efe2, water #1d4468, light
blue #9cc6ea) with Bitter for the wordmark and Archivo for the rest, as on
the shop's prints. It shows the Tide Hours mark (the clock-over-wave image
approved for Author Central on 2026-11-14), "Tide Hours", the line "Free
tide times for today and tomorrow at every NOAA tide prediction station in
the US.", which is the home page's description without its station count
and method, and "tidehours.com". Under them, the water is a real curve:
this engine's predicted tide at Bar Harbor, Maine (8413320), from local
midnight to midnight on January 1, 2027, drawn to fill the width, with the
caption "The predicted tide at Bar Harbor, Maine, on January 1, 2027". No
number is printed on it. Its alt text (`og:image:alt`) is "Tide Hours,
tidehours.com: the predicted tide at Bar Harbor, Maine, on January 1,
2027, drawn as a curve.", in English on the Spanish page too.

It is drawn once and committed, not built: `scripts/share_image.py` writes
the page that headless Chrome draws (its docstring has the commands), with
the fonts and the mark passed in from outside the repository. The build
only copies the files in `src/tidehours/static/` to the root. One image for
every page, not one per station: a per-station image would add 3,256 files
and a renderer to the daily build, and a station's day changes daily while
a shared picture is cached for weeks.

**The tags.** Every page, from `base.html.jinja`: `og:image` (absolute),
its type, width, height and alt, and `twitter:card`
`summary_large_image`; X reads the `og:` title, description and image. The
`og:title` and `og:description` are the page's own `<title>` and
description, as before.

**The icons.** `/apple-touch-icon.png` (180 x 180), and `/icon-192.png`
and `/icon-512.png` named by a small `/manifest.json` (name "Tide Hours",
`start_url` "/", `display` "browser", so a home-screen icon opens the site
in the browser and nothing presents it as the app). All three are the
Author Central mark scaled down. `/favicon.ico` (16, 32 and 48 px) is
`/favicon.svg` drawn small, for browsers and crawlers that ask for the
.ico; the SVG is still linked and unchanged. The manifest is `.json`, not
`.webmanifest`, so `deploy.sh`'s upload by extension serves it as
`application/json` without a type of its own. Nothing here is a script,
a request to another site or a font the site loads.

**Checked.** `check_site.py` fails a page without these tags, whose
`og:title` or `og:description` is not its own title or description, or
whose `og:url` is not its canonical URL, and a build whose images are not
at their sizes or are over 200 KB, or whose manifest names an icon at the
wrong size. `tests/test_site.py` checks the same on its build.

**Indexing.** The tags change every page's HTML once, so the first build
with them gives every page that build's `lastmod` and IndexNow announces
every page once (0011, 0028), as 0037's and 0041's footer links did.

## 0045: King-tide titles name the coming run's dates (2026-11-15)

(0043 and 0044 are reserved for other branches.) Search Console, US, Nov 3
to 15, 2026: `/king-tides/washington/` had 79 impressions at position 6.8
and no clicks, the site's best-ranked page; `/king-tides/` had 66 at 9.0;
`/king-tides/oregon/` had 5 at 14.4. Their queries name a state, a place
and the year ("king tides washington 2026", "puget sound king tides 2026",
"seattle king tides 2026", "king tides oregon 2026 schedule"). The state
calendars' titles named only "2026–27", and with " | Tide Hours" they were
70 to 72 characters, over 0020's 60; the king-tide page's was 72 and its
description 175, over 0032's 155.

**State calendars (0024, 0028).** While a month's runs are in season, the
title and description name that month's days, the same `CalendarMonth.span`
the page's own "When are the king tides" line gives, so the two cannot
disagree. The month is the first in the calendar with a run that has not
ended on the build day (Pacific time), while its first run starts within
`LEAD_DAYS` (30) or is under way, as 0015 counts "coming up"
(`kingtides.calendar_now`). Built Nov 15, 2026:

- "Washington king tides Nov 23–Dec 1: Seattle, Puget Sound" (56). With the
  year it is 62, so the title drops the year and keeps "Washington",
  "Seattle" and "Puget Sound".
- "Oregon king tides Nov 23–27, 2026: coast schedule by month" (58).
- "California king tides Nov 23–27: San Francisco to San Diego" (59).

The title is the first that fits in 60 characters of: the dates with the
year and the places, without the year, without the places, the season's
title. The description is "{State}'s next king tides are {dates}, highest
{peak days}. Predicted times and heights for {places}.", with as many of
0028's places as fit in 155. No place is new: each is 0028's, or Seattle,
Puget Sound, San Francisco or San Diego, which `tests/test_king_calendar.py`
already ties to a king-tide station.

The title moves on by itself. Washington keeps November's dates through
Dec 1, while Seattle's run lasts, and from Dec 2 reads "Washington king
tides Dec 8–30, 2026: Seattle, Puget Sound", the span of its December runs:
Cherry Point, Friday Harbor and Port Townsend have one from Dec 8 to 16, and
every Washington station has one between Dec 20 and 30. Oregon and
California name December's dates from Nov 28. A month with no run is
skipped (California's February), and when no month is in season, or after
February 2027, the page keeps its season title and description, without
" | Tide Hours" when that does not fit. The rest of the page is still
pinned to the season (0024): only the title and description read the build
day, so a calendar page's HTML, `lastmod` and IndexNow announcement (0011,
0028) change about once a month in season, when its dates do.

**The king-tide page (English).** The title still names the months (0015,
0025), and is the first that fits in 60 of "King tides {months}:
Washington, Oregon and California", the same with commas, and "...: WA, OR
and CA". " | Tide Hours" is dropped when it does not fit, as on station,
state and region pages (0020, 0032): "King tides November 2026: Washington,
Oregon and California" (59). The description is shorter, at most 155 on
every day of the season: "The next West Coast king tides are {range}: peak
day, time and height at {count} NOAA stations, from Puget Sound to Oregon
and San Diego." The range is still 0015's, as the page's summary gives it.
The Spanish page is unchanged (no Spanish queries yet, 0025).

**Checked.** `scripts/check_site.py` recomputes each calendar's title and
description for the day the build was dated and compares them, with a
negative control; the tests check every day from Oct 1, 2026 to Mar 31,
2027 (and the king-tide page's to Oct 31, 2027) against 60 and 155, and the
dates on Nov 15, Nov 28, Dec 1, Dec 2 and Dec 31.

**Not known.** Google does not publish how a title change moves rank or
clicks. Recheck the three pages' click-through rate in Search Console a
week or two after the Nov 23 run.

**For the app:** nothing changes.

## 0043: Hubs link along the coast: states to states, regions to regions (owner, 2026-11-15)

Measured on a full build pinned to 2026-11-15 11:20 UTC, from the built
HTML (growth/tidehours-seo-structure-2026-11-15.md). Every page is close
to the home page: the 32 state pages are one click from it, and every one
of the 3,256 station pages and the 370 region pages are two (home, state,
then the station or region). No indexable page is an orphan; the only
pages nothing links to are the 87 moved-region stubs of 0017 and 0018,
which are noindex and send visitors on. So depth was not the problem. What
was thin was the links between hubs: no state page linked another state,
and no region page linked another region, so a region page's only links
in were its state page and its own stations' breadcrumbs (median 7; 60 of
the 370 had 3 or fewer). Search Console (US, 28 days to 2026-11-14) gave
region pages 151 of 628 impressions, from searches such as "maui tide",
"tide st simons island" and "tides for crystal river florida".

Two lists, using only words already on the site:

- **A state page ends with its coast.** Under the king-tide links, each of
  the home page's coast groups (0040) that holds the state and another
  state: the group's own heading ("Atlantic coast, north to south") and
  its states in its order, each with its count as on the home page, the
  page's own state named without a link. Florida's page shows both of its
  coasts. Alaska and the stations without a state are alone in their
  groups, so their pages show none. (`site.coast_neighbors`)
- **A region page ends with its state's regions.** Below the day's list
  and any king-tide box, the state page's own jump list (0039), with the
  same words, "Jump to a region, north to south (17)", in the same order,
  linking each region's page, the page's own region named without a link.
  Not on a state of one region or on the stations without a state, whose
  regions follow no coast. (`site.sibling_regions`)

Both are below the answer, so the page still answers first (0032), and
both are left out when a page is printed, like Nearby.

**After,** on the same build: 30 state pages link to another state (0
before); 356 of the 370 region pages link another region (0 before; the
other 14 are in states of one region or among the stations without a
state); the median region page has 32 links in (7 before), and 8 have 3
or fewer, all among the stations without a state. Station pages are
unchanged. The built site grows by about 1% (0.9 MB); the largest region page, Florida Keys, goes from 62,429 to 64,883
bytes (8,252 to 8,876 gzip), Florida's state page from 56,680 to 58,868.

**Built but off: more places in the region.** 47 station pages have 2 or
fewer links in (their state and region pages), 30 of them in Alaska, and
145 have 3 or fewer, because Nearby (0032) lists only stations within 25
miles. A list under Nearby of up to 6 more stations of the same region,
nearest first, with distances as Nearby gives them
(`site.more_places`), takes that to 6 and 24 and the median station page
from 8 links in to 12. Its heading is new wording, so it waits for the
owner: the heading lives in `copy/more_places.json`, which is not
committed, and without that file no page has the list. Adding the file
with its heading, `{"heading": "..."}` naming `{region}`, turns it on. On
2026-11-15 the owner held it until 2026-12-15, so as not to change the
station pages while their indexing test runs (to about 2026-12-10).

**Not done:** an HTML sitemap page (not approved by the owner,
2026-11-15), and region links on the home page.
Neither makes any page closer to the home page than two clicks, and both
need new headings; the region links would add about 370 links to the
home page the owner approved in 0040.

**Checked.** `check_site.check_links`: each state page's coast lists are
`coast_neighbors` for the states of the build, itself unlinked; each region
page's list is its state's regions in `coast_order`, itself unlinked, and
a region page of a one-region state has none. `tests/test_links.py`: the
groups and regions on the full catalog, the built pages, more places off
without its file and right with one, and five negative controls for
`check_links`.

**Indexing.** The lists change every state and region page's HTML once;
region pages already change daily (0039), so the first build announces the
32 state pages once more than usual (0011, 0028).

**Reversible.** Yes: drop the two lists, their styles and their check.

## 0046: Region descriptions name the tide chart; llms.txt lists the calendars and gifts pages (owner, 2026-11-15)

Two wording changes the owner approved on 2026-11-15.

**Region page meta description.** It was "Today's tide times at {n} NOAA
tide station(s) in {place}." It is now "Today's high and low tide times
and a tide chart for each of {n} NOAA tide stations in {place}.", and for
a region with one station "Today's high and low tide times and a tide
chart for 1 NOAA tide station in {place}." `{place}` is
`site.region_place`, as in the title (0032). The words say what a visitor
finds a click away, the highs, lows and chart on each place's page, as the
lead already does. Every region in the catalog fits in `DESCRIPTION_MAX`
(155 characters, 0032); on 2026-11-15 the longest is 137 characters
(Northern Marianas Islands). `tests/test_site.py` checks the wording on
its build and the length for every region in the catalog.

**`/llms.txt`.** Amends 0037 and 0041, which kept both pages out of it.
Under "## Pages", after the California king-tide calendar:

- "[Printable 2027 tide calendars and posters](https://tidehours.com/tide-calendars/):
  every printable calendar and poster, by state"
- "[Tide chart gifts and tide art prints](https://tidehours.com/tide-gifts/):
  every Tide Hours product, by kind and by town"

Each line is there only when the build has that page (`llms.render`'s
`printables_page` and `gifts_page`), so the file never links to a page
that is not built. The lines link to this site's pages only; `llms.txt`
still never names Etsy or Amazon, and check_site still fails it if it
does (0029, 0030). The year in the calendars line is the owner's wording;
change it with the print shop's sentence when the year changes (README,
owner step 7).

## 0048: The build fails if a search or AI-answer crawler is shut out (2026-11-17)

(0047 is reserved for another branch.) Bing, Yahoo and DuckDuckGo sent 12
of the site's first 14 search visits (GA4, Oct 31 to Nov 17, 2026), and
ChatGPT is the largest source of visits to another of the owner's sites.
`robots.txt` is one line that allows everything, and nothing kept it that
way: the only crawler any check named was Bingbot, at the site root
(`indexnow.check_robots`), read with `urllib.robotparser`, which takes the
first matching rule. A file with a group for `OAI-SearchBot` and
`Disallow: /` passed.

**The rule** (`check_crawlers` in `scripts/check_site.py`, so it runs in
`make verify` and in the daily publish before the deploy):

- `robots.txt` must let Bingbot, OAI-SearchBot, ChatGPT-User, GPTBot,
  PerplexityBot and ClaudeBot fetch every page in `sitemap.xml`. It is read
  as RFC 9309 says and as those crawlers read it: the groups that name the
  crawler, else `*`; the longest matching rule wins; Allow wins a tie.
- No sitemap page may carry `noarchive`, `nocache`, `nosnippet` or
  `max-snippet:0` in a robots meta tag, or in one named for a crawler
  above. Bing documents `nocache` and `noarchive` as limits on its chat
  answers. A tag for Google alone (`googlebot`) is not counted.

**What does not change:** `robots.txt`, `sitemap.xml`, `lastmod.json`,
IndexNow and every page. `check_indexing` already holds that the sitemap
lists exactly the pages without noindex.

**The list is the owner's.** Blocking the training crawlers (GPTBot,
ClaudeBot) while keeping the search and answer ones is a decision the
owner has not made; making it means editing `CRAWLERS` and this entry.

**Tests:** `tests/test_crawler_access.py`: the build passes; five
`robots.txt` files that shut out one, two or all six crawlers each fail
with exactly those crawlers named; a file that shuts out OAI-SearchBot and
ChatGPT-User passes the old Bingbot check; seven meta tags, four that
fail and three that must not; a noindex page outside the sitemap is left
alone; and `check_site.main` calls the check.

**For the app:** nothing changes.

## 0049: Maine and Massachusetts each have a king-tide calendar (owner, 2026-11-17 and 2026-11-18)

(0044, 0047 and 0048 are reserved for other branches.) The king-tide pages
are the only pages of this site that reached page 1 of Google in its first
two weeks, and they took 13 of its 14 search visits
(growth/traffic-2026-11-17/tidehours.md). The engine's ranking works for
any harmonic station. In New England the year's highest predicted tides
fall in the same winter weeks as on the West Coast: November 24 to 28,
December 23 to 27 and January 21 to 25. On 2026-11-17 the owner asked for a
calendar page for Maine and for Massachusetts, the two states whose printed
tide tables and calendars she sells, in time for the January run. Hawaii
waits for May.

**The pages.** `/king-tides/maine/` and `/king-tides/massachusetts/`, from
the template the Washington, Oregon and California calendars use (0024,
0028, 0045): the same title and description rule, the same heading, lead,
summary, month sections, tables, warning and notes. What differs:

- **Stations** (`kingtides.EAST_STATIONS`, harmonic only): Eastport, Bar
  Harbor, Rockland, Portland, Kennebunkport and Wells; Newburyport,
  Gloucester, Boston, Plymouth, Provincetown, Chatham and Nantucket. Each
  row links its station page, as on the other calendars.
- **Time zone.** A calendar state has one zone (`kingtides.STATE_ZONES`),
  and `season()` refuses a station outside it. The page says "Eastern time"
  where the others say "Pacific time", and its title and description are
  written for the date in Eastern time (`kingtides.today_in`).
- **Not on the king-tide page.** `/king-tides/` stays the West Coast's: its
  31 stations, its counts, its title and description, the California
  Coastal Commission's dates and the three state programs. So these two
  pages do not say their runs "are the ones on the king-tide page". They
  say the runs "are picked the way the West Coast king-tide page picks its
  own", link that page's method, and end "Runs at other times of year are
  not listed on this page." Their last line links the other New England
  calendar, the West Coast page and the state's tide times. The West Coast
  calendars link each other as before and not these two.
- **Search words** (`kingtides.CALENDAR_SEARCH`), approved by the owner on
  2026-11-18 with every other new sentence on these pages
  (growth/traffic-2026-11-17/tidehours-W1-W2-FOR-APPROVAL.md):
  "Maine king tides 2026–27: Portland, Bar Harbor, Eastport" and
  "Massachusetts king tides 2026–27: Boston, Cape Cod"; in season, "Maine
  king tides Jan 21–25, 2027: Portland, Bar Harbor". Every place named is a
  listed station's place or its NOAA region (Chatham's is "Cape Cod"), as
  0028 requires. The descriptions say "Massachusetts's next king tides",
  as approved.

**Links in.** The English king-tide page gains one line under its calendar
links, "On the East Coast, by month: Maine · Massachusetts"
(`copy/king_tides.json`, `calendarLinksEast`); the Spanish page does not,
the line having had no native-Spanish review (as 0029). Each state page
links its calendar with the sentence the West Coast state pages use
(`kingtides.calendar_path_for`). `/llms.txt` lists both after California.
Station pages in Maine and Massachusetts are unchanged: the king-tide
callout and section on a station page (0015) are the king-tide page's.

**Accuracy.** `scripts/fetch_king_tides.py` (network, by hand) fetched
NOAA's published high and low predictions for the 13 stations for
2026-11-01 to 2027-10-31 and ranked them with this site's rule
(`tests/fixtures/king-tides-noaa-2026-27-east.json`).
`tests/test_king_calendar_east.py` holds the site's computed runs to them
with the West Coast test's tolerances: the same days at every station,
times within a minute, heights within 0.02 ft. Measured on 2026-11-17: no
day differs, the largest time difference is 1 minute and the largest
height difference 0.009 ft (Newburyport). Nothing was added to
`KNOWN_DIVERGENCES`.

**Data.** `datums.json` gains MHHW above MLLW and the datum epoch
(1983–2001) for the 13 stations, fetched with `scripts/refresh_data.py
--add-datums`, a new mode that adds only the stations the file lacks. The
31 entries already there and the file's `retrieved` date are unchanged;
each new entry has its own. `docs/DATA.md` has the new SHA-256.

**What this is not.** A king tide here is a prediction of the tide alone,
as 0006 says: no storm surge, waves or flooding, which in New England
winters decide whether water reaches a street. The pages carry the same
"A prediction, not a flood forecast" section as the others.

**Checked.** `check_site.check_king_calendar` covers the two pages (runs,
months, title and description on the state's own build day) and now fails
any calendar whose times are not named in its own zone. Tests read the
pages with `tidehours.htmlq` (the standard library's HTML parser).
`scripts/site_sample.py` adds every state calendar to the accessibility
sample.

**With 0048.** The owner decided on 2026-11-18 that the "Prints" section
0048 adds to the state calendars goes on all five, Maine and Massachusetts
included. 0048 builds its list of pages from `CALENDAR_STATES`, so once
both are merged the two new calendars carry it with no further change.

**Reversible.** Yes: remove the two states from `CALENDAR_STATES` and
`CALENDAR_SEARCH`.

## 0051: Prints near the top of the king-tide pages, and the calendar towns on the state calendars (owner, 2026-11-19)

(0049 and 0050 are reserved for other branches.) Search Console and GA4,
read 2026-11-19: in the 28 days to Nov 19 the king-tide pages took 11 of
the site's 14 Google clicks and 30 of its 34 search landings (Google,
Bing, Yahoo, DuckDuckGo), 23 of them on `king-tides/`. GA4 had recorded
no outbound click and no scroll event (90% depth) on any page since
launch, with both switched on. The hub's "Prints" section (0029) was its
last section, on phone screen 29 of 30 (375 × 812); the state calendars
had no shop link at all (0035 kept it off them). So no reader had seen
the shop link. The owner approved the three changes below on
2026-11-19, as drafted in
`growth/tidehours-landing-to-shop-2026-11-19/FOR-APPROVAL.md`.

**An exception to the freeze.** Nothing was to change tidehours.com
before 2026-12-16, to keep the station-page indexing read (0033, about
Dec 10) and the "More places" read (0043) clean. The owner made an
exception for the English king-tide page and the three state calendars
only, to ship before the Nov 23 to Dec 1 run. These pages already change
on their own (0045 titles; the next-run table daily). No station, state,
region, home, About, privacy or terms page changes, and no page gains a
link to a station page.

**1. The hub.** The "Prints" section moves, word for word, from the end
of `king-tides/` to right after the next-run section and before "What is
a king tide?" (phone screen about 5). When the next-run section is not
built, it falls just before the definition. English only, as before.
Amends 0029, which ended the page with it.

**2. The state calendars.** `king-tides/washington/`, `oregon/` and
`california/` (`printshop.CALENDAR_PAGES`) carry the same section, after
the safety box and before the months (phone screen about 1.5). The
words are the hub's, the owner's of 2026-11-12, as she approved them for
these pages on 2026-11-17 (W6 part 1); she approved this place on
2026-11-19 in place of "after the last month". Amends 0035 ("not on …
king-tide pages") for these three. `check_site.check_print_shop` now
requires exactly one shop link, with the shop's address and
`rel="noopener"`, on each of them as on About and the hub. Maine and
Massachusetts calendars, when they come (0049), are not in the list; adding
them is the owner's call.

**3. The calendar towns.** Inside the same section, after the shop
sentence: "Printable 2027 tide calendars for Hood Canal, La Push, Long
Beach, Olympia and Westport are listed under Washington on Tide calendars
and posters." (the owner's wording), with "Tide calendars and posters"
linking to `/tide-calendars/#p-wa`. Oregon and California follow the
same pattern. The towns, their order, the words for what the state has
("calendars", "posters", "calendars and posters"), the year and the link
label all come from `printables.state_lines`, which reads what
`tide-calendars/` lists for that state in this build, so a new listing
appears with no edit and a state with none gets no sentence. One item
reads in the singular ("A printable 2027 tide calendar for … is listed
…"); items of more than one year name no year. The frames are in
`copy/printables.json` (`stateLine`, `stateLineOne`). The sentence links
to this site's own page, not to Etsy; the listings stay one click away
there (0037).

**Privacy and terms.** Unchanged. The privacy page already says "The
About and king tides pages … link to the Tide Hours shop on Etsy", and
the three calendars are king-tide pages.

**Checked.** `tests/test_king_shop_link.py` reads the built pages with
`htmlq` (added here, the same file as on the Maine and Massachusetts and
January wording branches): the hub's section sits between the next run
and the definition; each calendar's sits between the safety box and the
first month, with the shop sentence and the towns sentence and their
links; Washington reads exactly as approved; each state's towns are the
towns `tide-calendars/` lists and the committed calendars and posters of
that state; the anchors exist; no word of the standing wording rules
(fishing, boating, surfing, clamming, tide-pool, swimming, diving words),
no urgency and no claim, with a negative control; nothing with the shop
off; no other page carries the towns; and `check_print_shop` passes the
build and fails a calendar with no link or two. `test_print_shop.py` and
`test_station_calendars.py` list the three calendars among the shop's
pages.

**Overlap.** `seo/jan-5-wording` (W6 parts 1 and 2, local) puts the same
section at the end of each calendar and changes the same lines of
`tests/test_print_shop.py` and `tests/test_station_calendars.py`.
Rebased onto this, it drops part 1 and keeps part 2, on the hub only (the
owner's default of 2026-11-19 once this is live). Its DECISIONS number,
0048, is taken on main.

**Measured next.** GA4 outbound clicks by page, read on Dec 2 and Jan 28.

**Reversible.** Yes: move the include back to the end of the hub, drop
it from the calendar template, `CALENDAR_PAGES`, `state_lines`, the two
copy keys and the tests.

**For the app:** nothing changes.

## 0053: The calendars page says what a calendar is; one home line to it; the gifts title leads with the custom print (owner, 2026-11-19)

(0049, 0050 and 0052 are reserved for other branches.) Search Console,
read 2026-11-19: `tide-calendars/` entered Google on Nov 18 and was shown
7 times on Nov 19 at an average position of 5.0, once for "tides 2027
schedule".
It is the one page where a search click lands one click from every Etsy
listing. Its title and description said where the calendars are listed,
not what a calendar holds. The owner approved the three changes below on
2026-11-19, word for word as drafted in
`growth/th-search-opportunities-2026-11-19/FOR-APPROVAL.md` (items 1, 3
and 5), to ship on Dec 18, the day after the December king-tide fixes.

**1. `tide-calendars/`.** With a calendar listed, the title is "2027 tide
calendars and tide charts by town | Tide Hours" (the owner's choice on
2026-11-29, in place of "2027 tide calendars by town, printable": the
page's searches say "tide chart" and "tide tables" as often as "tide
calendar"; ", printable" on the end would pass the 60-character limit)
and the description is "Every
predicted high and low tide of 2027 at one town, a month to a page:
printable tide calendars for 40 towns in 14 states, and 8 year-of-tides
posters." The counts are not written down: `printables.block` counts the
towns with a calendar in this build, the states they are in, and the
posters, so a new listing changes them with no edit. The poster clause
drops when there are none, and one item reads in the singular ("1 town
in 1 state"). Posters alone, a build whose items are not all of one year,
or calendars none of whose towns has a state keep 0037's title and
description. Under the intro, one sentence says what a calendar holds,
the gifts page's calendars sentence (0041) as approved on 2026-11-19:
"Every
predicted high and low tide of the year at one town, a month to a page,
with the lowest tides of each month marked. Printable PDFs in US Letter
and A4." 0061 has since lengthened the gifts page's sentence; on
2026-12-09 the owner chose to keep this one exactly as approved, so the
test pins the sentence itself (once, after the intro), not equality with
the gifts page. The heading is unchanged. `check_site` holds the title and
description to `printables.block`'s, at most 60 and 155 characters, and
the paragraphs to the heading, the intro, the sentence and the "how"
line. Amends 0037.

**2. The home page.** One line after the king tides section and before
"What these numbers are": "Printable 2027 tide calendars for 40 towns
are listed by state.", with "Printable 2027 tide calendars" linking to
`/tide-calendars/`. The number is the towns with a calendar in this
build (`printables.home`); with no calendar there is no line. It links
this site's own page, not Etsy, so 0029 and 0035 are untouched. The home
page now links to `/tide-calendars/` twice, this line and the footer;
`check_site` expects exactly that, and the line word for word. Amends
0040 by one line.

**3. `tide-gifts/`.** With the custom tide chart print on the page (the
print shop's link on, or a made-to-order print listed), the title is
"Custom tide chart prints and tide gifts | Tide Hours". The heading stays
"Tide chart gifts and tide art prints" (or "Tide chart gifts"), and a
page without the custom print keeps its heading as its title. The
description is unchanged here (0052 shortens it on Jan 5). Amends 0041.

**Wording.** No water-sport or harvest word, no urgency or deadline, no
timing claim, no price and no "no tracking"; tests read the built pages
back with `htmlq` and pin each string.

**Reversible.** Yes: drop `searchTitle`, `searchDescription`,
`searchPosters`, `about`, the `home*` keys and `counted` from
`copy/printables.json`, `searchTitleCustom` from `copy/gifts_page.json`,
`printables.home` and the template lines, and the checks and tests.

**For the app:** nothing changes.

## 0054: An Accessibility Conformance Report, and the gaps it found (2026-11-19)

(0052 and 0053 are reserved for other branches.) The owner asked for a
WCAG conformance report on each product she earns from,
with the gaps filled. `docs/accessibility/ACR.md` is that report for this
site: every WCAG 2.2 Level A and AA criterion, in the form of the ITI
VPAT 2.5 Rev WCAG edition, from axe-core and pa11y, measured reflow, text
spacing and keyboard focus on one page of every template in light and
dark mode, and a reading of every template. It says what still needs a
person with a screen reader and lists those steps.

**What it found.** One failure on the site and three gaps in the gate:

1. **Language of parts (3.1.2).** With analytics on, every page's footer
   has the opt-out button and its status lines, in English
   (`_ga4.html.jinja`). On `es/king-tides/`, a Spanish page, nothing
   marked them as English, so a screen reader read them with Spanish
   pronunciation. The footer's `#analytics-choice` now carries
   `lang="en"` on a page whose language is not English. No word changes.
2. **The sample left out two templates.** `scripts/site_sample.py` named
   home, about, privacy and the king-tide pages but not `terms/`, and not
   the state king-tide calendars (`king-tides/washington/`, `oregon/`,
   `california/`), which have a template of their own. Both are now in it.
3. **The gate's build had no shop and no analytics.** The Prints sections
   (About, the king-tide hub and the state calendars, 0029 and 0051) and
   the analytics opt-out appear only with a shop address and a GA4 ID,
   which the published build has and `run.sh`'s build did not, so axe and
   pa11y never saw them. `run.sh` now builds with a placeholder shop
   address and a placeholder GA4 ID. Its browsers already block Google
   Analytics, so nothing is sent.
4. **Dark mode was not checked.** The site has a dark palette; axe ran in
   light mode only. `axe.mjs` now runs axe's contrast rules again with
   `prefers-color-scheme: dark`.

**An exception to the freeze, as a fix.** Nothing was to change
tidehours.com before 2026-12-16 (0051). An accessibility fix counts as a
fix. Only item 1 changes a page: `lang="en"` on one footer element, on
`es/king-tides/` only. English pages, and every page built without
analytics, are byte for byte unchanged. Items 2 to 4 change the checks,
not the site. The owner decides when it ships.

**Not built.** No new page or footer link to the report: that would be
new words on the site, listed for the owner's approval with the rest in
`growth/acr-2026-11-20/tidehours-web/FOR-APPROVAL.md`.

**Tests:** `tests/test_accessibility.py`: the Spanish page's opt-out is
marked English and no English page's is; the sample has terms and the
three calendars; `run.sh` builds with a shop address and a GA4 ID; and
`axe.mjs` checks contrast in dark mode. Each fails on the code before.

**Reversible.** Yes: drop the attribute, the sample lines, the two build
options and the dark pass.

**For the app:** nothing changes. The app's own accessibility audit is in
its repository.

## 0055: The Next line on the West Coast calendars, and Prints on Maine and Massachusetts (owner, 2026-11-21)

(0052 and 0053 are reserved for other branches.) The owner approved the
king-tide plan for December and January on 2026-11-21
(growth/king-tides-january-2027, decisions D1 and D3, option A each), to
ship on Dec 17, after the freeze (0051) ends and before the Dec 20 to 30
run.

**Prints on the Maine and Massachusetts calendars (D3).** 0049 recorded the
owner's decision of 2026-11-18 that the Prints section goes on all five
calendars, and expected the list of pages to come from `CALENDAR_STATES`.
0051, which shipped first, names its pages in `printshop.CALENDAR_PAGES`
and left Maine and Massachusetts out as the owner's call. Both are now in
it. They carry the hub's shop sentence and 0051's calendar-towns sentence,
built by the same code from what `tide-calendars/` lists for the state, so
no word is new: "Printable 2027 tide calendars and posters for Bar Harbor,
Eastport, Kennebunkport, Ogunquit, Old Orchard Beach and Portland are
listed under Maine on Tide calendars and posters." The privacy page already
says the king-tide pages link to the shop. `check_site.check_print_shop`
holds each to exactly one shop link, as on the other three.

**The Next line (D1).** `/king-tides/washington/` takes most of the site's
search impressions, but from Dec 2 its "When are the king tides in
Washington?" box opens with a run that is over. The IA plan
(growth/ia-redesign-2026-11-21, phase 3) proposed one line at the top of
that box, written by the page's script; the owner moved it forward from
Jan 6 to Dec 17, for Washington, Oregon and California
(`kingtides.NEXT_LINE_STATES`). The words are the plan's:

- before a stretch: "Next: Dec 20–30, 2026, highest Dec 23–26 depending on
  the place." ("highest on Dec 24." when every station peaks the same day)
- during one: "Under way: Jan 18–27, 2027, highest Jan 20–25 depending on
  the place."
- after the calendar's last stretch, and without the script: no line.

How it works:

- **Stretches, not months.** A month line can hold two runs: Washington's
  December is Dec 8–16 at three stations and Dec 20–30 at all ten, and the
  month line says "Dec 8–30". `kingtides.stretches` merges the calendar's
  runs where they overlap or touch, so on Dec 17 the line names Dec 20–30.
  Each stretch's dates and peaks are its runs' own, the ones in the tables.
- **The build writes no words for the line.** The box gains one empty,
  hidden `<p data-kt-next-line>` carrying the state's zone, the two lead
  words from `copy/king_tides.json` (`nextLine`), and each stretch as
  [first, last, its dates, the rest of the sentence]. The HTML stays pinned
  to the season (0024), and the page needs no rebuild for the line to move
  on.
- **The script never computes a date or a tide.** It takes today on the
  state's own clock (its IANA zone), picks the first stretch not yet over,
  and leads with "Next:" or "Under way:", in bold, as the station page's
  next-tide line does (0038).
- Maine and Massachusetts have no line and no script.

**Checked.** `tests/test_king_next_line.py` runs the page's real script
under Node with a pinned clock: Dec 17 on each of the three calendars,
during and after the December run, the January run, February, after the
last stretch, and 11:30 PM against half past midnight Pacific time. The
dates expected are the ones checked against NOAA's published predictions
on 2026-11-21 (the plan's section 1). It also checks that the line is built
empty and hidden right under the box's heading, that every run in the
tables falls in one stretch, the wording rules (fishing, boating, surfing,
clamming, tide-pool, swimming and diving words, urgency, safety claims) with
a negative control, and no line on Maine or Massachusetts.
`check_site.check_king_calendar` now also requires, on each of the three,
exactly one line, empty and hidden, in the state's zone, with the build's
stretches, whose days are the page's own runs merged (worked out again
from the rows), and its script; and no line elsewhere. Negative controls
for each.

**Not changed.** No title, description, heading or body text. The IA
plan's buttons and the datum move stay on Jan 6 to 8. The Dec 17 search
fixes (growth/tidehours-search-fixes-2026-12) are a separate branch.

**Measured next.** Washington's engaged landings Dec 17 to 27 against 1 in
6 before (the Dec 28 read).

**Reversible.** Yes: empty `NEXT_LINE_STATES`, or drop the element, the
script, `stretches`, the copy key and the tests.

## 0057: A click on a link to the Tide Hours shop on Etsy is counted (owner, 2026-11-21)

(0055 and 0056 are reserved for other branches.) This entry supersedes one
point in 0029, 0035, 0037 and 0041: their **Analytics** lines, which said
that the Etsy links have no event of their own and left counting to GA4's
Enhanced measurement. Nothing else in those entries changes. 0030's line
for the Amazon booklet links stands as it is.

**Why.** GA4 had recorded no outbound click and no scroll event since
launch. On 2026-11-21 a read-only check found why. Enhanced measurement's
master switch on the property's web stream is off, as the owner decided,
so the Google tag that Google serves carries no scroll or click events.
In a headless browser with every collect request answered locally, so
nothing was sent, the live Washington calendar sent `page_view` and
`user_engagement` only, after a scroll to the bottom and a tap on the shop
link. The same harness on a property with Enhanced measurement on caught
`scroll` and `click`. So the zero was not a measurement of readers, and
the January king-tide reads (0051) had nothing to read. The owner chose a
count of the site's own, and approved the privacy sentence below word for
word (2026-11-21).

**What.** With GA4 on (0007), a page that links to Etsy carries one click
handler in `_ga4.html.jinja`. It runs after the Global Privacy Control,
Do Not Track and opt-out guards, so it sends nothing for a visitor whom
GA4 skips. A click on a link to `www.etsy.com` sends `shop_click` with one
parameter, `link_kind`: `listing` when the path starts with `/listing/`,
otherwise `shop`. It never sends the link's address, slug or query.
`page_location`, which GA4 sends with every event, says which page the
click came from; Etsy Stats names the listing. The links themselves do
not change: still `rel="noopener"`, still no `data-ga` attribute.
`site.py` renders the handler only on pages whose HTML links to Etsy
(`ETSY_LINK`), so no other page changes and their sitemap `lastmod` stays.

**Privacy.** While the site links to Etsy anywhere (the condition under
which the terms page names Etsy), the privacy page's first sentence is
followed by the owner's sentence: "It also counts a click on a link to the
Tide Hours shop on Etsy, noting only whether the link went to the shop or
to one listing, not its address." The privacy page's `dateModified` and
sitemap `lastmod` move to the build that first carries it, as 0034
provides. The shop section's "This site sends nothing to Etsy" stays true.

**GA4 property.** `link_kind` is registered as an event-scoped custom
dimension, "Link kind" (2026-11-21), so the reads can split by it.
Enhanced measurement's master switch stays off, as decided.

**Checks.** `check_print_shop` sets the handler aside before its Etsy
rules, because it names `www.etsy.com` in code, not as a link or in words.
It reports a handler on a page with no Etsy link, more than one handler,
and a handler that reads `.href` or a `data-ga` attribute.
`tests/test_shop_click.py` holds all of this. Its controls include a
build with the handler switched off, which is byte for byte the page
without it.

**Measured next.** `shop_click` by page and `link_kind` at the Dec 28,
Jan 25 and Jan 28 reads (0051). A count is a floor: GA4 does not load for
readers with GPC, DNT, an ad blocker or the opt-out.

**Reversible.** Yes: drop the handler, the `ETSY_LINK` re-render, the
privacy sentence, the check and the test.

## 0058: The king-tide calendars name the prints that draw January's king tides (owner, 2026-11-21)

(0055 and 0056 are reserved for other branches; 0057 is the shop_click
count.) The Prints section on the king-tide pages (0051) names no print a
king-tide reader would recognize. Five live 2027 tide rings prints draw
this January's king tides in their accent color: Long Beach (WA), Newport
(OR), San Francisco, Half Moon Bay and Monterey (CA). The owner approved
naming them on the West Coast calendars and the hub, linking straight to
each Etsy listing, on 2026-11-21 (growth/king-tides-january-2027, D2
option A), with the recommended wording of FOR-APPROVAL-dec29.md in that
folder. The plan had them ship on Dec 29, between the runs. The owner then
chose to ship them now ("Print links now", 2026-11-21), so the readers of
the Nov 23 to Dec 1 run see them. **This supersedes the Dec 29 date.**
"this January's" reads correctly from now through January.

**The sentences** (`copy/print_shop.json`, `kingPrints.lines`), inside the
Prints section, after its other sentences:

- Washington: "The 2027 tide rings print for Long Beach draws every
  predicted tide of the year at the south end of the Long Beach Peninsula,
  with the highest, this January's king tides among them, in an accent
  color." Oregon (Newport, "at Yaquina Bay") and California (San
  Francisco, Half Moon Bay and Monterey) follow the same pattern.
- Then, on each of the three: "A made-to-order tide print can show the
  predicted tide at a place you choose on one day, a king tide day
  included."
- The hub: "On the West Coast, the 2027 tide rings prints for Long Beach,
  Newport, San Francisco, Half Moon Bay and Monterey show this January's
  king tides in an accent color."

Each linked name goes to `https://www.etsy.com/listing/<id>`, with
`rel="noopener"` and no query string, as the station pages' calendar
links (0035). The links carry no attribute of their own: the page's
shop_click handler (0057) counts a click on one with `link_kind`
`listing`. The link text is the shop's own place name;
no NOAA, operator or park name is a link. The Spanish page and About
are unchanged.

**The claim is checked at build time.** `printshop.king_prints` fails the
build unless each print's station (Cape Disappointment 9440581 for Long
Beach, then 9435380, 9414290, 9414131 and 9413450) has a predicted high
tide at or above the threshold printed on the print during its state's
January king tides: the days the state's calendar gives for January
(`kingtides.calendar`, the month line's span). The
thresholds are the listings' own (9.2, 9.3, 6.6, 6.4 and 6.3 ft, read on
the live listings on 2026-11-21). This engine gives 10.11, 10.38, 7.11,
7.11 and 6.82 ft; NOAA's published predictions give 10.117, 10.390,
7.113, 7.109 and 6.816 ft.

**Checked.** `tests/test_king_prints.py`: each page reads exactly as
drafted, with its links in order; the sentences come last in the Prints
section; noopener and no `data-ga` attribute; none on the other pages or with the
shop off; the wording rules with a negative control; each print's January
high against its threshold and against NOAA; the build refuses a print
under its threshold or an unknown listing. `check_site.check_print_shop`
now holds each page's print sentences to the copy (words, listings, link
text, rel, no query string, inside Prints) and refuses them on any other
page; the shop-link rules (exactly one shop link) apply to the rest.
Negative controls for each.

**Privacy and terms.** Unchanged: the privacy page already says the king
tides pages link to the Tide Hours shop on Etsy, and these listings are in
it.

**Measured next.** `shop_click` with `link_kind` `listing` by page (0057),
and the five listings' Etsy views, at the Dec 2, Dec 28 and Jan 25 reads.

**Reversible.** Yes: empty `KING_PRINT_PAGES`, or drop the copy key, the
include's loop, `king_prints` and the tests.

**For the app:** nothing changes.

## 0059: The land and data prints sit together on the tide gifts page, with a line that links to them (2026-11-22)

(0055 and 0056 are reserved for other branches.) The shop's Land Prints
on Etsy are its listings with the most views. The site already linked 13
of them from `tide-gifts/` (0041: ten In Profile prints under "Land
prints", three under "Above and Below prints"), near the end of a page of
71 entries, with nothing near the top to say they are there. Eleven more
went live on 2026-11-21, each id from its line "LISTED: ... Etsy ID" in
the owner's product notes and the kit's `LISTED-2026-11-21.md`: Puget
Sound, Above and Below; three River in Profile prints; two Water Line
prints; four Typical Year of Snow prints; and one Ice Edge by Year print.
The listings were not fetched for this change. The wording below is this
change's, for the owner to approve before it is merged
(`growth/tidehours-land-prints-page-2026-11-22/FOR-APPROVAL.md`).

**On the gifts page, not a new page.** A page of its own would link to
Etsy, so the privacy page's Etsy section, which names each kind of page
that does (`gifts.shop_notice`), would need new words, and a footer link
to it would change every English page. The gifts page is already in that
sentence and already in every footer. So the prints get their home there.

**What.** In `copy/gifts.json`, Puget Sound (4622961766) joins `depth`,
and four new kinds, each with no town and no year (a record already
made, as 0041's land prints), follow "Above and Below prints" in this
order, each with a heading and a sentence on what it shows:

- `riverprofile`, "River in Profile Print: River": Colorado (4622968452),
  Mississippi (4622960293) and Snake (4622960705).
- `waterline`, "Water Line Print: Lake": Great Salt Lake (4622968904) and
  Lake Mead (4622970236).
- `snow`, "Typical Year of Snow Print: Place": Aspen (4622950721),
  Jackson (4622959306), Lake Tahoe (4622949353) and Park City
  (4622958854).
- `ice`, "Ice Edge by Year Print: Glacier": Grinnell Glacier
  (4622953483).

Each `about` is from the listing's own approved description, word for
word: the first paragraph, or for the snow prints its first sentence.
The Puget Sound paragraph names "the first peaks of the Olympic
Mountains". `gifts.NOT_CLAIMS` now takes that phrase, and only that
phrase, out before the claim check, as it does for "first home". The
sentences describe what each print shows (a lake's surface elevation
month by month, the mapped edge of the ice in each year printed on it).
They make no claim about drought, climate or the glacier.

**The line.** Right after the page's second paragraph: "Land and data
prints on this page: In Profile, Above and Below, River in Profile, Water
Line, Typical Year of Snow and Ice Edge by Year." Each name links to its
own section on the page (`#g-land` ... `#g-ice`). It names only the
sections the build lists (`gifts.FAMILIES`, `gifts.families`), and there
is no line when the page lists none. The meta description's list of
kinds gains the four new kinds' short names. Nothing else on the page
changes, and no other page changes.

**Links.** As 0041: exactly `https://www.etsy.com/listing/ID`,
`rel="noopener"`, no slug, query string, attribute or click event of
their own. The page's shop_click handler (0057) counts a click on one,
with `link_kind` `listing`.

**Privacy and terms.** Unchanged. The privacy page already names "the
tide gifts page" among the pages that link to the Tide Hours shop on
Etsy, and 0057's sentence already covers a click on one of its links.
The terms page already names Etsy.

**The freeze.** Nothing was to change tidehours.com before 2026-12-16
(0051), to keep the station-page indexing read and the "More places"
read clean. This changes `tide-gifts/` only: no station, state, region
or home page, no footer, and no new link to a station page. The sitemap's
`lastmod` moves for that one page. It still needs the owner's exception,
as she gave for 0051, 0054 and 0058.

**Checked.** `check_site.check_gifts` now also holds the line to
`gifts.families` (its words, each name's anchor, in order, right after
the two paragraphs), refuses a line on a page that lists no land or data
print, and refuses an anchor with no section. `tests/test_gifts.py`: the
committed list is the 71 listings marked live; the published page word for
word, with the line and each new section's sentence and first line, and
lines in order by place; the new kinds in the 2028 build; one of each new
kind on the Guam list; the wording rules, with no climate or drought
words, and a negative control; and eight new negative controls for
`check_site`.

**Measured next.** `shop_click` from `tide-gifts/` with `link_kind`
`listing` (0057), and the Land Prints listings' Etsy views, at the Dec 28
and Jan 25 reads.

**Reversible.** Yes: drop the eleven entries, the four kinds, the
`families` copy and line, the check and the tests.

**For the app:** nothing changes.

## 0060: Late in a king-tide run, the summaries name only the king tides under way (owner, 2026-11-22)

(0055 and 0056 are reserved for other branches.) Each station's row on
`king-tides/` is its next run within 30 days (`kingtides.coming_up`).
Once a station's run ends, its next run is the following month's. The
heading, the description and each state's line took the first and last
day over every row, so late in a run they reached into the next month:
on Nov 28, "King tides now: Nov 24–Dec 26, 2026" and "Washington: Nov
24–Dec 26, 2026, peaking Nov 26–Dec 24, 2026" for a run that ends Dec 1;
on Nov 27, "California: Nov 23–Dec 26, 2026" for one that ended that day.
The rows were right. The home page's king-tide sentence ("The next West
Coast king tides are …") and the WA, OR and CA state pages' ("Washington's
next king tides are …") took the same span. It affects Nov 27 to Dec 1,
Dec 26 to 30 and Jan 25 to 27. The owner approved the fix for the
king-tide page, English and Spanish, on 2026-11-22
(growth/king-tides-january-2027/CTR-2026-11-22.md, D1 A), and the same
day extended it to the home page and the three state pages.

**An exception to the freeze and to the in-run rule.** Nothing was to
change tidehours.com before 2026-12-16 (0051), and no king-tide template
was to change during a run. The owner made an exception for this date
fix only, before the Nov 27 build, as she did for 0051 and 0058 on the
king-tide pages. It covers the home page and `states/wa/`, `states/or/`
and `states/ca/` for these dates only. No words change.

**What.** While king tides are under way, the king-tide page's heading,
description and state lines, the home page's sentence and each state
page's use only those runs (`site.king_spans`). A state with none under
way keeps its next run's line, as before. The king tides under way are
each run that has begun and each run that begins before those have
ended (`site.king_under_way`): the stations'
runs start on different days, so on Nov 23 the runs that begin Nov 24
are part of it and Washington's line stays "Nov 23–Dec 1". With no run
begun, nothing changes. The station rows, the titles, the "not shown"
line, the region and station pages and the state calendars
(`king-tides/washington/` and the others, whose dates come from the
calendar's month, 0045) are unchanged. Besides the dates above,
Washington's line, the heading and the home and Washington pages read
Dec 8–16 instead of Dec 8–30 on Dec 8 to 16, while three Washington
stations' Dec 8–16 run is under way. When every run under way peaks on
one day (Dec 1, Dec 30), the home and state sentences use their existing
"highest on" form in place of "peaking … depending on the place".

**Checked.** `tests/test_king_hub_dates.py`: builds pinned to Nov 22,
Nov 27, Nov 28, Dec 1, Dec 2, Dec 17, Dec 27, Dec 30 and Jan 5 give the
heading, both descriptions and the three state lines in English and
Spanish, and the home and three state pages' sentences, word for word.
Each is also built with the old span: between runs every file is byte
for byte the same; late in a run only the two king-tide pages, the home
page, the state page concerned (and `lastmod.json`) differ, only in
those lines, and the 31 station rows are the same. Every day from
October to March, the span covers every run that has begun, starts no
later than today, and has no day that no run in it covers. Negative controls: the old code
fails 17 of the 29 tests, and counting only the runs begun so far fails
the staggered-start test (Nov 23–24, Dec 20–23 and Jan 18–21 would
have lost the runs that start a day later). A full build of `main` and
of this change on Nov 22 differ in no file; on Nov 28 only in those
lines of the two king-tide pages, the home page and `states/wa/`, and
their `lastmod.json` entries.

**Reversible.** Yes: build `king_span` and the per-state spans from every
run again and drop the two functions and the tests.

## 0061: Three-town poster sets on the tide gifts page, and the 2027 calendar and moon copy brought up to date (owner, 2026-11-28)

**What changed on Etsy.** On 2026-11-28 the shop listed four Year of
Tides poster sets, each the 2027 posters of three towns already sold one
at a time (Maine and Cape Cod 4628020559, San Francisco Coast 4628021007,
California Coast 4628032128, Big Tides 4628032394). The 40 printable 2027
tide calendars now show sunrise and sunset on every day and new and full
moons in bold, and come as a 12-month and a 14-month edition (December
2026 through January 2028), in US Letter and A4. The 2027 moon phase
calendars now mark the year's eclipses, the January 22 supermoon and the
traditional full moon names.

**Decision.** A new kind in `copy/gifts.json`, `sets`, with a title
"YEAR Year of Tides Poster Set: NAME", a year, `about` (the first
sentence of the listing's own description, which names its towns) and
`live`. A set has no town of its own, so it is listed with the kinds that
have none, in its own section after the single-town posters; it leaves
the page when 2027 is over, as the posters do. The station pages and the
tide calendars page stay one town each and do not list the sets. The
calendar sentence on station pages, the tide calendars page's first
paragraph and the gifts page's calendar and moon sections say what the
listings now include. Titles in `copy/calendars.json` keep the short
"2027 Tide Calendar: Place" form the link text is checked against.

**Reversible.** Yes: remove the four entries, the `sets` kind and its
section copy, and the added words.

**For the app:** nothing changes.

## 0062: The printed posters on the king-tide pages and the tide gifts page (owner, 2026-11-22)

**Status: approved by the owner on 2026-11-22 (all six decisions as recommended).** Drafted for the owner
(growth/king-tides-january-2027/POSTER-LINKS-FOR-APPROVAL.md, the
Recommended options only). It
joins the Dec 17 king-tide pull request (0067), after the freeze.

On 2026-11-22 the shop listed four printed posters, printed for each order
by its production partner and shipped to US addresses:
the San Francisco Tide Poster 2027 (4623311905), Lake Tahoe, Above and
Below (4623316311), the Moon Phase Calendar 2027 (4623323737) and Denali
In Profile (4623317837). The owner asked (2026-11-22, item 3 of her plan)
for one sentence and links on the king-tide pages, for her approval, in
the Dec 17 pull request.

**King-tide pages.** Only the San Francisco poster draws the tide, so only
it is named there: on the hub and the California calendar, inside the
Prints section, after the tide rings sentence (`copy/print_shop.json`,
`kingPrints.lines.poster`):

- "The San Francisco Tide Poster 2027 is printed on matte paper and
  shipped to US addresses: every predicted high and low
  tide of 2027 at the Golden Gate, with the year's highest marked, January
  21 and 22 among them."

Washington and Oregon are unchanged: no poster is of a place there. The
moon, Lake Tahoe and Denali posters are not tide products and are not
named on a king-tide page.

The claim is checked, never assumed (`printshop.year_highest_days`): the
build fails unless each day the sentence names is a day whose highest
tide rounds to the year's highest at 9414290 (7.1 ft on January 21 and 22,
July 3, July 31 and August 1, as the poster marks them), and falls in
California's January king tides (Jan 19 to 23).

**The tide gifts page.** A "Printed posters" section, second, right after
the custom prints, lists all four. Its sentence: "Posters printed on matte
paper for each order and shipped unframed to US addresses. Not digital downloads." Each line's words after its link are
the first sentence of the listing's own description. The 2027 tide poster
and moon calendar leave the page on 2028-01-01 (`until`). "first quarter"
(a moon phase) joins the claim-word exceptions.

**No date, no gift wording, no price, no packaging.** Printful ships smaller
sizes such as 8x10 flat, not in a tube, so no string names the packaging. The pages go live on Dec 17, after
the printer's Christmas order-by date (Dec 10), so no sentence names
Christmas, a delivery date, a gift or a price. Each reads the same on any
day.

**Privacy and terms.** Unchanged: the privacy page already names the king
tides pages and the tide gifts page among the pages that link to the shop
on Etsy, and 0057's sentence covers a click on any of these links, which
count as `shop_click` `listing`.

**Reversible.** Yes: drop `posters` and the `poster` line from
`copy/print_shop.json` and the `printed` entries, kind and section.

**For the app:** nothing changes.

## 0063: The made-to-order tide print on the king-tide hub and the tide gifts page (owner, 2026-11-23)

**Status: approved by the owner on 2026-11-23 (P1 and P2 as recommended; P3 not now).** Drafted in
growth/site-custom-print-2026-11-23/README.md after the shop's first customer sale, an order of the
original custom tide chart print (listing 4614557132), on 2026-11-23. It joins the Dec 17 king-tide
pull request (0067, 0062).

**P1, the hub.** `/king-tides/` now ends its Prints section with the made-to-order sentence the WA, OR
and CA calendars already carry (`kingPrints.lines.custom`, word for word, approved 2026-11-21): "A
made-to-order tide print can show the predicted tide at a place you choose on one day, a king tide day
included." `KING_PRINT_PAGES["king-tides/"]` is `("hub", "poster", "custom")`. The hub was the only
king-tide page that did not link the print and is the top search landing page of the site.

**P2, /tide-gifts/.** The original custom tide chart print is listed first among the custom prints in
`copy/gifts.json`, with the words "The predicted tide at a place and on a day you choose, with a line of
your own words, made to order as a digital file that you print." The page says it lists every Tide
Hours product; before this it reached that listing only through the shop link.

**Not done (P3).** No line on `/tide-calendars/`; look again after the Dec 3 `shop_click` read.

Both add listing links, not shop links, so every page keeps exactly one shop link. Tests:
`test_king_prints.py` (the hub now ends with the print's link, like the state calendars) and
`test_gifts.py` (seven made-to-order listings; 76 listings on the page).

## 0066: Each state page shows one place's highs and lows, and its description names them (owner asked for the pull request, 2026-11-29)

**Why.** Search Console, 28 days to 2026-11-27, all countries: state pages
are the site's next-nearest pages to page 1 after the king-tide pages
(Georgia 29 impressions at position 17.8, California 14 at 17.3, Delaware
49 at 27.1 and 24 at 14.9 in the last 7 days, Alabama 30 at 24.9, New
Hampshire 51 at 37.1), with no clicks. The queries near page 1 that name
no king tide are about today's times ("high tide today" at 5.8, "low tide
today" at 9.4, "what time is high tide" at 6.5, "california tides today"
at 12.7, "nh tides" at 30.2). A state page lists only station names, and
its description says only how many stations it has. This is fix 6 of the
search fixes approved on 2026-11-17 for a January PR with the exact words
shown first, narrowed to one place per state.

**Decision.** `copy/state_day.json` names one station per state: the
state's best-known NOAA reference station (Seattle, Astoria, San
Francisco, Anchorage, Honolulu, Portland, Fort Point, Boston, Newport, New
Haven, The Battery, Atlantic City, Philadelphia, Lewes, Baltimore,
Washington Channel, Sewells Point, Wilmington, Charleston, Fort Pulaski,
Dauphin Island, Ocean Springs, Grand Isle, Galveston, San Juan, Charlotte
Amalie, Apra Harbor, Pago Pago Harbor, Tanapag Harbor, Sand Island). Each
entry is pinned to the station's display name, as `copy/place_names.json`
is (0032), and its short `name` must be part of that display name, so no
new name is made up. Florida has no entry: no one place stands for both of
its coasts.

- Under the lead, one line: "High and low tides at San Francisco (Golden
  Gate), Sunday, November 29, 2026 (Pacific Time): High 4:03 AM, 2:32 PM
  Low 8:49 AM, 9:27 PM", linking to the station page. Times only, as on
  the region pages (0039): no height shows without its datum. The line is
  dated, so it stays true after the day has passed.
- The description: "California tides Nov 29 at San Francisco: high 4:03
  AM, 2:32 PM; low 8:49 AM, 9:27 PM. Tide times for 205 NOAA stations, by
  region." It drops the station count when that would pass 155 characters
  (0032), and keeps the description it had before when the place has no
  high or low tide that day, when the entry no longer applies, or for
  Florida and the "other" page.
- `scripts/check_site.py` `check_state_days` checks each line against its
  station page's first day and the description against the line, with
  negative controls in `tests/test_state_day.py`.

**Effect.** The state pages change every day, as region pages do (0039),
so the sitemap's lastmod and IndexNow follow them. The title, H1, region
lists and every other page are unchanged.

**Reversible.** Yes: delete `copy/state_day.json`'s entries and the
pages go back to the old description and no line.

**For the app:** nothing changes.

## 0067: King-tide search fixes and wording for the December and January runs, and the hub's Prints after the state lines (owner, 2026-11-17, 11-19 and 11-22)

**Number and date.** Drafted as 0061; renumbered 0067 when the poster-sets change took 0061 on main (#70). Held for Dec 17, it ships early: on 2026-11-29 the owner granted an exception to the December freeze for this change and the ones it carries (0049, 0055, 0062, 0063).

(0056 was reserved for the Dec 29 branch, whose change shipped early as
0058. It was not used.) This carries three approvals, to ship with 0055 on
Dec 17, before the Dec 20 to 30 run:

- search fixes 1 to 5 (owner, 2026-11-17; growth/tidehours-search-fixes-2026-12);
- their two amendments (2026-11-19; th-search-opportunities-2026-11-19 items 2 and 4);
- decisions D2 to D6 of growth/king-tides-january-2027/CTR-2026-11-22.md (2026-11-22, option A each).

Where they overlap, the 11-22 text is used. They build on 0060, which
names only the king tides under way late in a run.

**The next run and one place's highest tide (fix 1, with the 11-19
tails).** The Washington, Oregon and California descriptions name the
state's next run and one place's highest tide in it, from the page's own
table and datum: "Washington's next king tides are Dec 20–30, 2026.
Seattle's highest: Dec 26, 7:22 AM, 13.0 ft above MLLW. Times for 10
places, Puget Sound to Neah Bay." The places are Seattle, Newport (South
Beach) and San Francisco (Golden Gate), `lead_station` in
`kingtides.CALENDAR_SEARCH`. The tails keep the searched place words:
Oregon's ends "Times and heights for 5 places on the Oregon coast.", and
California's "Times and heights for 16 places.". When the place has no
run in the days named, the description is 0045's.

**Headings (fix 2, with the 11-19 season).** The three calendars' H1s read
"Washington king tide schedule 2026–2027, by month" (likewise Oregon and
California). The hub's H1 reads "King tides 2026–2027 on the West Coast",
and its next-run H2 before a run reads "When is the next king tide? Dec
20–30, 2026". "King tides now: …" stays during a run. The Spanish page,
Maine, Massachusetts and the `id` anchors are unchanged.

**Only the runs still ahead (fix 4).** A calendar's title and description
take the month's runs that have not ended on the build day, not the
month's whole span. On Dec 17 Washington's title is "Washington king tides
Dec 20–30, 2026: Seattle, Puget Sound", not "Dec 8–30". The page body stays
pinned (0024).

**The hub's state lines link to the calendars (fix 5).** Each English
state line goes on to "Washington king tide schedule by month", linking
`/king-tides/washington/`, and likewise Oregon and California. The line's
own link to the station list stays.

**The hub description (fix 3 and D3).** D3 amends fix 3. The hub
description is D3's, below, without Seattle's tide.

**"Now" in the calendar descriptions (D2).** On every day of a run, the
Washington, Oregon and California calendars' descriptions said "next king
tides are …", while the hub's heading said "King tides now". The searches
ask "today", "now" and "when is the next". While one of the page's own
stretches of king-tide days (`kingtides.stretches`, the Next line's of
0055) is under way on the state's clock, the description leads with
"Washington king tides now: Dec 20–30, 2026." and names that stretch's
days, as the Next line's "Under way:" does. Washington's Dec 8–16 stretch
is over by Dec 17, so "now: Dec 8–30" never occurs. The rest is fix 1's.
Otherwise it keeps fix 1's "Washington's next king tides are …". Late in a
run the title (fix 4, runs not ended) can start later than the
description (the stretch): on Dec 28, "Dec 22–30" and "now: Dec 20–30".
Maine and Massachusetts are unchanged (`kingtides.NOW_DESCRIPTION_STATES`).

**One date range per state on the hub (D3).** The English description
was one span for three states. It is now, before a run, "Next king tides:
Washington Dec 20–30, Oregon and California Dec 21–26, 2026. Day, time and
height at 31 NOAA stations." and, during one, "King tides now: …" with
only the states whose runs are under way (0060's runs): from Dec 27,
"King tides now: Washington Dec 22–30, 2026. …", never Oregon's January
dates after "now". States share a range only when theirs are equal; the
year is said once when every range is in one year. The Spanish page is
unchanged: it has had no native-Spanish review.

**Oregon's title (D4).** "Oregon coast king tides Dec 21–26, 2026: schedule
by month" (58 characters), from a per-state `title_name` in
`kingtides.CALENDAR_SEARCH`. "Oregon coast" is in 12 of the 29 visible
Oregon query impressions. All five stations, Astoria to Port Orford, are on
the coast. The season title is unchanged.

**California's title (D5).** No change.

**The hub's Prints (D6).** The Prints section moves, word for word, from
after the 31-place table to right after the three state lines (about
screen 2 on a phone, not 6.7), the order the calendars already use:
answer, Prints, detail. This amends 0051 item 1. Sections do not nest, so
the table, its note and the count of stations without a run follow in a
box of their own with the same look. `check_site` now refuses a hub whose
Prints is anywhere else (with a negative control).

**No new claims.** Every date, time and height is the page's own. The new
words are the approved strings: fix 1's and its tails, fix 2's headings,
fix 5's link text, D2's "now", D3's "Next king tides:" and "Day, time and
height at {count} NOAA stations.", and D4's "Oregon coast". No banned word,
deadline or price. "Now" appears only while the page's own runs are under
way, and switches by build date, as the hub's heading already does.

**Checked.** `tests/test_king_now_wording.py` covers:

- the calendars' titles and descriptions and the hub's English and Spanish descriptions, exactly, at Dec 17, Dec 21, Dec 28, Jan 5 and Jan 25, and on every day of the Dec 20 to 30 and Jan 18 to 27 runs;
- each named highest tide against the place's own run;
- the titles' runs still ahead, and "now" exactly on the days of each stretch, every day from October to March, never on Maine or Massachusetts;
- the headings and the hub's calendar links, on two builds (Dec 21 and Jan 25) read back.

**Measured next.** The Dec 28 read: king-tide pages Dec 17 to 27 against
Nov 23 to Dec 1, and the hub's `shop_click` against its Nov 23 to Dec 1
"before".

**Reversible.** Yes, piece by piece:

- empty `NOW_DESCRIPTION_STATES`;
- drop `title_name`, the `lead_*` and `h1` fields, `king_hub_states` and the new copy keys;
- restore the two headings and the month's whole span;
- move the Prints include back after the table.

**For the app:** nothing changes.


## 0068: Three more moon phase calendars on the tide gifts page, and the moon section names their time zones and colors (2026-11-29)

**What changed on Etsy.** On 2026-11-29 the shop listed three printable
2027 moon products: a full moon names poster (4628375641), desk calendar
cards (4628376323) and planner inserts (4628387650). The monthly moon
phase calendar (4616911593) now comes in white, Black and Silver, Sage and
Dusty Rose, and the moon phase poster (4616888829) in Navy, Gold, Cream,
and Black and Silver. Every US edition is for Eastern, Central, Mountain
and Pacific Time, in four or five colors.

**Decision.** The three join the `moon` kind in `copy/gifts.json` with
titles in its existing "YEAR Moon Phase Poster|Calendar: NAME" form ("Full
Moon Names", "Desk Cards", "Planner Inserts") and `live` 2026-11-29. The
moon section's sentence no longer says each title names its time zones,
since the new titles do not; it names the four US time zones, the color
count and the Southern Hemisphere poster's Australia and New Zealand. The
site shows no prices, so the night sky prints' new price changes nothing
here.

**Reversible.** Yes: remove the three entries and restore the sentence.

**For the app:** nothing changes.

## 0069: A 2027 moon calendar page, with a labeled section that links to the moon posters (2026-11-29)

**Status: drafted for the owner's approval; not merged.**

**Why.** The shop's search demand is in moon calendars, not tide
calendars, by about 50 to 1 (Etsy Marketplace insights, 30 days to
2026-11-29: "moon calendar 2027" 1.9k, "lunar calendar 2027" 1.2k, "moon
phase calendar 2027" 628, against "tide calendar 2027" 47;
growth/etsy-search-2026-11-29/REPORT.md). tidehours.com ranks for nothing
about the moon: in Search Console's 28 days to 2026-11-27 no query in the
reported list names the moon (growth/tidehours-search-2026-11-29.md), and `/tide-calendars/` is the one page that converts (8 clicks
in 106 impressions at 6.9) because it answers a year-and-calendar query
("2027 tide calendar" at 1.8). The site already computes the moon for every
station page (0019), so a year of full moons, phases and eclipses is a
page it can answer from its own engine.

**A new page, not a section.** The tide gifts page is a list of products
by kind, titled for tide gifts (0041); a section there could not carry a
"moon calendar 2027" title or heading, and would put the answer under a
sales page. The site's pattern for a year-and-calendar search is its own
page with a footer link (`tide-calendars/`, 0037; `tide-gifts/`, 0041).
So `moon-calendar/`, from `moon.py`, `copy/moon_page.json` and
`templates/moon.html.jinja`. The address has no year, as `king-tides/` and
`tide-calendars/` do not: the year is `moon.YEAR` (2027), and a new year
is an edit to it and the copy, never the clock (0006).

**What it shows.** Title "Moon calendar 2027: full moon dates and phases |
Tide Hours" (59 characters); heading "Moon calendar 2027: full moons, moon
phases and eclipses"; a description that answers first ("2027 full moon
dates by name, Wolf Moon (January 22) to Cold Moon (December 13), with
every moon phase and the five eclipses, in US time zones.", 143). Then three
tables: the 12 full moons by their traditional names with their dates
and notes (the closest full moon of the year, January 22, "often called a
supermoon"; the three penumbral eclipses of the moon); every new moon,
first quarter, full moon and last quarter by month; and the five eclipses.
Every date is Eastern Time's, and a cell names any of the other five US
zones (Central, Mountain, Pacific, Alaska, Hawaii) whose date differs
("August 17 (August 16 in Alaska and Hawaii)"). A short method section
says how the dates are made and checked, and that the site is not a USNO or
NASA product.

**Dates, not times.** sky.py's phase instants are within 2 minutes of
USNO's (0019), and 24 of the 49 in 2027 round to a different minute than
USNO's, which the shop's moon products print. Every date agrees with USNO's
in all six zones. The page shows dates only, and sends a reader who wants a
time to the station page for that day, which names it.

**Names and the supermoon.** The names are the North American almanac
names in `copy/moon_page.json`, one a month. `moon.full_moons` stops the
build if a month in any of the six zones has a second full moon, or if the
full moon nearest the September equinox (computed) is not September's, so
that a year the names do not fit is edited, not mislabeled. The closest
full moon is computed (`moon.closest_full`): January 22, over 5,000 km
nearer than the next.

**Eclipses.** Not computed: they are NASA's (Fred Espenak's eclipse
tables, instants of greatest eclipse), as the shop's moon products mark
them (growth/moon-2027-events-2026-11-28/EVENTS.md). `moon.eclipse_problems`
checks the list against the site's own moon and the build fails on any
problem: each eclipse falls within an hour of a new moon (the sun) or a
full moon (the moon), close enough to a node of the moon's orbit for its
kind, the annular one with the moon's disk smaller than the sun's and the
total one larger, and no other full or new moon of 2027 is near enough to a
node to be one (0.05 degrees of slack for the shortened lunar series; July
18's penumbral eclipse is 0.012 degrees inside the limit and January 22's
full moon 0.065 outside it). The page says neither eclipse of the sun can
be seen from the lower 48 states, the listings' approved wording.

**Amended 2026-12-24:** that was slightly wrong, because a sliver of the
August 2 eclipse may show at sunrise in far eastern Maine. The page now says
"Neither eclipse of the sun can be seen from the lower 48 states, except for
a possible sliver of the August 2 one at sunrise in far eastern Maine.", the
wording the owner approved for the listings on 2026-12-22. It is true of 2027
only: the build stops for a year the eclipse list does not fit, and
`tests/test_moon.py` pins the paragraph together with the page's year.

**Checked.** `tests/test_moon.py`: all 49 phases of 2027 within 2 minutes of
USNO's (`tests/fixtures/usno-moon-phases-2027.json`, USNO's
`api/moon/phases/year?year=2027`, fetched by hand 2026-11-14, SHA-256
cd7746fc...c560), and every date USNO's in all six zones; the tables word for
word; the names rule on 2026 (two May full moons) and an October equinox;
six negative controls on the eclipse list. `scripts/check_site.py`
`check_moon` recomputes the page and fails the build if its title, heading,
lead or any table row differs, and the tests sabotage a built page 14 ways
and show it fails each one.

**The shop section.** Last on the page, under its own heading, "Moon posters
and calendars from Tide Hours", with "Tide Hours sells 2027 moon phase
posters and calendars, computed the same way, in its shop on Etsy." and two
labeled lists: "Printed on matte paper for each order and shipped unframed
to US addresses:" (the printed grid poster, 4623323737, and the printed
spiral, 4627403342) and "Digital files that you print:" (the six `moon`
entries). The lines are the moon entries of `copy/gifts.json` that show in
the build (`moon.is_moon_gift`: kind `moon`, and `printed` entries titled
"Moon Phase ..."), with the tide gifts page's titles and plain links (0041):
no slug, query string, price, image, claim or click event. `check_moon`
fails the build if the page links to Etsy anywhere else, to a listing the
build does not show, or twice, and `check_print_shop` leaves the page to it
while it links to Etsy, as it does the gifts page. With no moon gift showing
(the test builds, and from 2028), the section and every mention of Etsy
leave the page.

**The printed spiral joins the gift list.** The printed Moon Phase Spiral
2027 poster (4627403342, live since 2026-11-28, per the shop's
Dec 10 edit notes) is added as a `printed` entry, "Moon Phase
Calendar 2027 Poster: Spiral", `until` 2028-01-01 as the printed grid
poster. Its `about` is the first sentence of the listing's own description
as saved in the conversion inventory of 2026-11-29 (the live listing has
since gained a one-line summary above it). The tide gifts page lists it
after the grid poster. The digital spiral (4627216628) is not on the gift
list and is not added here.

**Links to it.** The footer of every English page, after "Tide gifts":
"Moon calendar 2027". `llms.txt` lists it (it names no shop). In the
sitemap and `lastmod.json`; the footer link changes every English page
once, so the first build with it dates every page and IndexNow announces
every page once (0011, 0028), as 0037's and 0041's footer links did.

**Structured data.** A `Dataset` for the year, named and described by the
heading and lead, `temporalCoverage` 2027-01-01/2027-12-31, `spatialCoverage`
the United States (a `Country`, added to the checked vocabulary). No
`Event`: 0034 rules it out, and nobody organizes a full moon.

**Privacy.** While the page links to Etsy, the privacy page names it among
the pages that do ("the tide gifts page, the moon calendar page, and the
station pages ..."). The terms page is unchanged.

**Reversible.** Yes: drop the page from `site.render`, the footer link and
the `llms.txt` line, `moon.py`, its copy, template, test and fixture,
`check_moon` and the privacy words; the spiral's gift entry can stay.

**For the app:** nothing changes.

## 0070: The moon wall calendar, a gardening moon calendar, four Sky Almanacs and eight Temperature Stripes prints on the tide gifts page (2026-11-29)

**Status: drafted for the owner's approval; not merged.**

**What changed on Etsy.** On the night of 2026-11-29 the shop listed a
printed 2027 moon wall calendar, 11 x 17, wire-bound, one edition per US
time zone (4628633328, Printful product 500772609); a printable Gardening by
the Moon 2027 calendar (4628649572); a Moon Sign Calendar 2027 (4628639759);
four printable Sky Almanac 2027 posters, one per US time zone (Eastern
4628622597, Central 4628623251, Mountain 4628623955, Pacific 4628624587);
and printable Temperature Stripes prints of eight towns (Ann Arbor
4628636714, Bozeman 4628629499, Champaign 4628638016, Cheyenne 4628639036,
Fort Collins 4628638470, Green Bay 4628627193, Knoxville 4628626047, Milton
4628635498). The almanac and stripes ids are the shop's own read-back
(growth/late-apply-2026-11-29/B-results.json); the wall calendar's is in its
Printful sync record; the gardening and moon sign ids were given by the
owner's session and are in no kit file, so they are checked live before
merge. Ithaca and Spokane stripes were built and held, and the Ramadan moon
calendar was not listed; none of the three is added. The listings were not
fetched for this change. A 24 x 36 size was also added to the printed
posters; the site names no poster size and no price, so nothing changes
for it.

**The wall calendar** is a `printed` entry, "Moon Phase Wall Calendar 2027:
US Time Zones" (a new title form beside the printed posters'), `until`
2028-01-01 as the dated posters. Its `about` is the first sentence of its
listing's description. Its title starts "Moon Phase ", so the moon calendar
page (0069) lists it among the printed moon products. The calendar is not a
poster and its listing does not say matte, so the gifts page's printed
sentence becomes "Posters and a wall calendar, printed for each order and
shipped to US addresses: the posters on matte paper and unframed, the
calendar wire-bound, with a hanging loop. Not digital downloads." and the
moon page's printed label "Printed for each order and shipped to US
addresses:". "wire-bound at the top" joins the claim-word exceptions
("top" is where it is bound).

**Gardening by the Moon** joins the `moon` kind as "2027 Moon Phase
Calendar: Gardening by the Moon", and so the moon page's digital list. Its
phases are the same USNO-checked phases. It marks the traditional
moon-gardening windows, not the eclipses, supermoon or full moon names, so
the moon section adds: "The gardening calendar marks the traditional
moon-gardening windows instead, as garden folklore."

**The Sky Almanacs** join the `sky` kind (night sky prints), with a second
title form, "2027 Sky Almanac: Eastern Time" (and Central, Mountain,
Pacific). Each is computed for one city in its zone (New York, Chicago,
Denver, Los Angeles), so the section's sentence becomes "The 2027 night sky
over one city, or, on a Sky Almanac, over one US time zone, computed for a
city in it." Each `about` is its listing's first sentence. They are not moon
products and are not on the moon calendar page.

**The Temperature Stripes prints** are a new no-town, no-year kind,
`stripes` ("Temperature Stripes Print: Town"), one of the land and data
prints of 0059: their section, "Temperature Stripes prints", sits after
the Ice Edge by Year print and before the typical year prints, and the
line under the second paragraph names it. The section's sentence says what
they show and no more, as 0059 asks ("no claim about climate"): "Art made
from NOAA weather station data. Each stripe is one year's average
temperature at one station, as NOAA's Global Summary of the Year gives it,
not adjusted for changes of site or instrument; a year with no average from
NOAA is left without color. They show the temperature of past years, not
the tide. Not a forecast. Not a NOAA product." Each `about` is the
listing's first sentence. The site already lists NOAA weather data art (the
typical year print, the snow prints), so these are comparable gifts.

**Left out: the Moon Sign Calendar.** It shows the moon's zodiac sign, from
its own longitude series, not the site's moon. The `moon` kind's title form
("Moon Phase Calendar: ...") would misname it, the moon section's sentence
does not describe it, and the moon calendar page's shop sentence says its
products are "computed the same way" as the page. Adding it would need its
own kind and wording, for the owner to decide.

**Tests.** `tests/test_gifts.py`: the committed list (98 entries), the
page word for word (the printed, sky and stripes sections, the families
line, the description, 40 + 8 + 98 listings and the shop), the 2028 build
(the stripes stay; the dated wall calendar leaves), and the land and data
prints' wording rule over the stripes copy. `tests/test_moon.py`: the moon
page's shop links.

**Reversible.** Yes: remove the 14 entries, the `stripes` kind and section,
the two title forms, the claim-word exception and the added words.

**For the app:** nothing changes.

## 0071: Seven printed Above and Below lake posters and the Ramadan 2027 moon calendar on the tide gifts page (2026-11-29)

**Status: drafted for the owner's approval; not merged.**

**What changed on Etsy.** Late on 2026-11-29, after 0070, the shop listed
seven printed Above and Below posters in the Lake Tahoe layout (4623316311,
0062), each printed for the order by its production partner and shipped to
US addresses: Crater Lake (4628635091), Crystal Lake, Benzie County
(4628655287), Glen Lake, Leelanau County (4628668596), Higgins Lake
(4628661618), Lake Huron (4628648155), Lake Michigan (4628651026) and Lake
Superior (4628654922). Each id and its Active state are in the shop's own
read-back (growth/lake-depth-series-2026-11-29/_listing-live/readback/), and
each description there matches the kit's. It also listed the printable
Ramadan 2027 Moon Calendar (4628666484), whose copy is
growth/moon-adjacent-2026-11-29/ramadan-moon-calendar/FIELDS.txt. Its id was
given by the owner's session and is in no kit file, so it is checked live
before merge. The listings were not fetched for this change.

**The lake posters** are `printed` entries with the Tahoe poster's title
form, "Above and Below Poster: Lake", listed before it in order by place
(Crater Lake to Lake Superior, then Lake Tahoe). Each `about` is the first
sentence of the listing's second paragraph, word for word ("Crater Lake,
Oregon, drawn as 80 stacked profiles of the land and the lake floor: the
lake's shape above and below its surface, line by line."). The listing's
first paragraph is what arrives and how it ships, which the section's own
sentence already says. The section's sentence, title form and claim-word
exceptions are unchanged, and no size, price or exaggeration is named. They
are not moon products and are not on the moon calendar page; the digital
Crater Lake Above and Below print (4618908156) stays where it is.

**The Ramadan calendar** joins the `moon` kind as "2027 Moon Phase
Calendar: Ramadan", after the gardening calendar, and so the moon calendar
page's list of digital files (0069). It fits where the Moon Sign Calendar
did not (0070): it draws the moon each day from January 31 to March 13,
2027, with the four phases, from the same USNO-checked phases as the other
moon calendars, so the title form names it and the moon page's "computed
the same way" is true of it. Its Ramadan dates are not the site's: they are
the published Fiqh Council of North America and Umm al-Qura calendars',
which the calendar names, as the moon page's eclipses are NASA's. So the
moon section adds a sentence in the listing's own terms: "The Ramadan
calendar shows the moon for the weeks around Ramadan 1448, with the
calculated dates of two published calendars and room to write your own:
the start and end of Ramadan depend on the sighting of the new crescent
moon where you live, or on the authority you follow." No page names a
Ramadan date. It has no `until`: it is a 2027 calendar and leaves with the
year, as the others do, so the sentence and the line leave together.

**Tests.** `tests/test_gifts.py`: the committed list (106 entries), the
printed section word for word with the seven new lines, the Ramadan line
and sentence, 40 + 8 + 106 listings and the shop, and the 2028 build (the
seven lake posters stay; the Ramadan calendar leaves). `tests/test_moon.py`:
the moon page's shop links.

**Reversible.** Yes: remove the eight entries and the moon sentence.

**For the app:** nothing changes.

## 0072: Moon calendar page words that match the searches, and a link to the station pages (2026-11-30)

**Status: drafted for the owner's approval; not merged.**

**Why.** The searches that reach the moon products are "moon calendar
2027", "moon phase calendar 2027", "lunar calendar 2027", "full moon
calendar 2027", "full moon names 2027" and "moon calendar 2027 pacific
time" (0069). The page answered them, but its title and headings did not
say "names", and "Pacific" appeared only in a table note and the method
section. A search for "moon phase calendar 2027 pacific time" is led by
Griffith Observatory's Pacific Time table and USNO's phases, both with
times.

**What changed.** Only words, one link and the tests that pin them:

- Title "Moon calendar 2027: full moon names and phases | Tide Hours"
  (59 characters, under TITLE_MAX); heading "Moon calendar 2027: full moon
  names, moon phases and eclipses".
- Description "2027 full moon dates and names, Wolf Moon (January 22) to
  Cold Moon (December 13), every moon phase and the five eclipses, in
  Eastern to Pacific Time." (150, under DESCRIPTION_MAX). The page's
  Dataset JSON-LD takes the new heading as its name, as before.
- The line under the lead names the five other zones, Pacific among them,
  and says a date with no note is the same in all six.
- Section headings "Full moon names and dates in 2027" and "Moon phases in
  2027, month by month".
- The method section, which already sends a reader to a station page for
  the time of a phase, links to the home page's states list
  ("Find a station page by state").

**Not changed.** No times: the page shows dates only (0069), and a
Pacific Time table with times would repeat what each station page gives.
No new JSON-LD type, no `Event` or `FAQPage` (0034). The share image is
still the site's tide curve; a moon share image is a separate change. The
tide gifts page's moon section does not link to this page: every English
page links to it once, in the footer, and check_site holds that count.

**Reversible.** Yes: restore the copy and drop the link.

**For the app:** nothing changes.

## 0073: Station pages link to their towns' tide rings art prints (2026-12-03)

**Status: approved by the owner on 2026-12-03 ("add them"); the wording below is for her review before merge.**

**Why.** The ten printable 2027 tide rings art prints in the Tide Hours
shop on Etsy, listed on 2026-11-14 and on the tide gifts page since 0041,
get almost no views. A town's own tide page is the best-matched place on
this site to point to that town's print, as 0035 and 0037 do for the
calendars and posters. The listings were not fetched for this change.

**The list.** There is no new list. The prints are the `rings` entries of
`src/tidehours/copy/gifts.json`, each with its listing id, year, title
("2027 Tide Rings: Cape May"), station and the date it was marked live:
Bar Harbor (8413320), Monterey (9413450), San Francisco (9414290), Half
Moon Bay (9414131), Ogunquit (8419317), Cape May (8536110), Myrtle Beach
(8661070), Tybee Island (8670870), Newport, Oregon (9435380) and Long
Beach, Washington (9440581). `rings.py` reads them from that list, with
the checks `gifts.load` already makes, and they stay on the tide gifts
page. An entry with no `live` date stops the build, so a draft cannot be
linked.

**The sentence.** On that station's own page, right after the poster
sentence (0037), or the calendar sentence (0035) when the town has no
poster: "A printable 2027 tide rings art print for this station, the whole
tide year drawn as rings with one ring for each lunar month, is in the
Tide Hours shop on Etsy: 2027 Tide Rings: Cape May." with the title as the
link. The words are in `copy/rings_link.json`, the markup in
`templates/_rings.html.jinja`. The link is exactly
`https://www.etsy.com/listing/ID` with `rel="noopener"`, as in 0035 and
0037: no slug, no query string, no tracking parameter, no click event of
its own, no price, image or claim, and nothing in JSON-LD, the sitemap,
robots.txt, lastmod.json or llms.txt.

**When it shows.** Under a gift's rules (0041), read on the station's own
date as the calendar and poster links are: the entry is live, its year is
not over on the page's first day, its `until`, if any, has not come, and
the build has the station's page. So the ten links leave with the builds of
January 1, 2028, without anyone editing a file. Should a station ever have
two tide rings prints showing, its page links to the one of the earlier
year.

**Privacy page.** While a station page links to a tide rings print, the
privacy page's shop section names those pages: "the station pages of towns
with a printable calendar, poster or tide rings art print" as published
(with no calendar or poster, "a printable tide rings art print").
`gifts.shop_notice` composes it, and it is unchanged in a build with no
such link.

**Clicks.** With GA4 on, a station page that links to Etsy already carries
the one `shop_click` handler (0057), which sends `link_kind` "listing" and
never the address. A tide rings link is counted the way a poster link is;
nothing about the handler changes.

**Checks.** `scripts/check_site.py` works out the pages due the sentence
from the gift list and each page's own date (`rings_pages`) and holds it
to the poster sentence's rules (`_check_rings`): exactly one on each due
page and none elsewhere, one link with exactly the listing's address and
`rel="noopener"`, no click event, between the tide tables and the closing
notes, after any booklet, calendar or poster sentence, and, new here, the
sentence word for word. The privacy page must say what `shop_notice` says
for the build.

**Tests.** `tests/test_station_rings.py`: the ten committed prints, read
from the gift list; a draft refused; an empty list leaves no trace; one
print adds one plain link to its page and the tide gifts page and nothing
else but the footer, privacy, terms, sitemap, llms.txt and fingerprints;
the order after a calendar and poster; Cape May and Bar Harbor as
published; the year boundary on the station's own date; the privacy
words when only station pages link to one; and negative
controls, each asserting its sabotage changed the build, for every
check_site rule above. `tests/test_gifts.py`: the published privacy
sentence.

**Reversible.** Yes: drop the station template's include, or set an
entry's `until`.

**For the app:** nothing changes.

## 0074: The framed moon spiral poster, the spiral canvas, blanket and puzzle on the tide gifts page and the moon calendar page (2026-12-04)

**Status: asked for by the owner on 2026-12-04 ("Link new items on Tide Hours"); the wording below is for her review before merge.**

**What changed on Etsy.** On 2026-12-04 the shop listed the 2027 moon
phase spiral framed, in a black wood frame, 11x14 to 24x36 inches, one
edition per US time zone (Eastern, Central, Mountain, Pacific): Etsy
4632353130, Printful product 503594468. The same day it listed the spiral
as a stretched canvas, 16x20 to 24x36 inches, the same four zones: Etsy
4632373313, Printful product 503605147. Later that day it listed the
spiral as a throw blanket, 50x60 or 60x80 inches (4632379653, Printful
503608959), and as a jigsaw puzzle, 252 or 520 pieces (4632382751,
Printful 503608958), each in the same four zones. All four ids and
"live" dates are the owner's to-do record of 2026-12-04. The listings
were not fetched for this change; each `about` was read from the shop's
own editor read-back saved at go-live.

**The entries** are four `printed` entries, `until` 2028-01-01 as the
other dated printed posters: "Moon Phase Calendar 2027 Framed Poster:
Spiral", "Moon Phase Calendar 2027 Canvas: Spiral", "Moon Phase Calendar
2027 Blanket: Spiral" and "Moon Phase Calendar 2027 Puzzle: Spiral". The
`printed` title form "Moon Phase Calendar 2027 Poster" now also takes
"Framed Poster", "Canvas", "Blanket" and "Puzzle" in place of "Poster";
nothing else about the kind changes. Each `about` is the first sentence of its listing's description
that says what it shows, as for the unframed spiral (0068): for the
framed poster, the description's second sentence, since its first gives
sizes and shipping; for the canvas, blanket and puzzle, the same, since
their first says what arrives. All four titles start "Moon Phase ", so the moon calendar page
(0069) lists them among its printed moon products, after the unframed
spiral and before the wall calendar, in list order.

**The section sentence.** The printed section said "the posters on
matte paper and unframed", which a framed poster would make untrue, and
named no canvas, blanket or puzzle. It becomes "Posters, a canvas, a
throw blanket, a jigsaw puzzle and a wall calendar, printed for each order and shipped to US addresses: the posters on matte paper,
unframed except the framed poster, which comes in a black wood frame; the
canvas stretched over wood; the calendar wire-bound, with a hanging loop.
Not digital downloads." The heading stays "Printed posters", as it did
for the wall calendar (0070); renaming it is the owner's call. The moon
page's label, "Printed for each order and shipped to US addresses:",
already fits all four.

**Links.** As every gift line: exactly
`https://www.etsy.com/listing/ID` with `rel="noopener"`, no slug, query
string, price, image or claim, and nothing in JSON-LD, the sitemap,
robots.txt, lastmod.json or llms.txt.

**Tests.** `tests/test_gifts.py`: the committed list (110 entries, 17
printed), the printed section word for word, the dated printed posters
that leave on 2028-01-01, and the page's 40 + 8 + 110 listings and the
shop. The check that no page names the paused tide blanket patterns
(0041) refused the word "blanket" anywhere on the page; it now refuses
"tide blanket" and "blanket pattern", with the paused listing ids and
the pattern sections still refused as before, since the throw blanket is
a printed product, not a pattern. `tests/test_moon.py`: the moon page's
shop links.

**Reversible.** Yes: remove the four entries, the four title forms and
the changed sentence, or set an entry's `until`.

**For the app:** nothing changes.

## 0065: One line to the print shop on the home page (owner asked to prepare it, 2026-11-24; WORDING AWAITING HER APPROVAL)

(0061 to 0064 are reserved for other branches.)

**Why.** The home page had no link to anything for sale in its body, only the footer's links to the
calendars and gifts pages. From Oct 27 to Nov 23 it was the landing page of 52 GA4 sessions, 8 of them
engaged (bot filter on), second after the king-tide page. On 2026-11-24 the owner asked for a link to
the Etsy shop on the home page, if the freeze allows.

**The line.** With the print shop on (0029), under the find box and above the list of states: "Tide
prints drawn from the same predictions as this site are in the Tide Hours shop on Etsy.", with "Tide
Hours shop on Etsy" as the link, to the shop's own address, `rel="noopener"`, no query string. No
price, image, date, sale or urgency word, so nothing in it goes out of date. The new words are the
sentence's first part (`copy/print_shop.json`, `homeBefore`); the link text is the one the other shop
links already carry.

**Privacy.** The shop section now starts "The home, About and king tides pages", in each of its three
forms (`copy/print_shop.json`, `copy/printables.json`, `gifts.shop_notice`). Nothing else in it changes.
The terms page is unchanged.

**Count.** The page now links to Etsy, so it carries the `shop_click` handler (0057), `link_kind`
`shop`. Its address is `/`.

**Amends** 0029, which put the link on About and the English king-tide page only. Station, state and
region pages still have none.

**The freeze.** Nothing was to change tidehours.com before 2026-12-16 (0051), the home and privacy pages
included. No exception was given, so this ships on or after Dec 16.

**Checked.** `check_site.check_print_shop` holds the home page to exactly one shop link, as the others.
`tests/test_print_shop.py` holds the line word for word and its place, with a negative control.

**Reversible.** Yes: drop the template's paragraph, the copy key, `HOME_PAGE` and the privacy words.


## 0075: The tide calendars page names each state's printed tide table on Amazon (owner asked to prepare it, 2026-12-08; WORDING AWAITING HER APPROVAL)

The owner asked on 2026-12-08 for links from tidehours.com to the Tide
Hours books ("tidehours.com to your books: the calendar page has 48 Etsy
links and no book links; one link sentence per state"). Search Console's
28 days to Nov 27: `tide-calendars/` had 8 clicks on 106 impressions, the
site's best click rate, from searches that ask for the product by name
("2027 tide tables", "tide book 2027"). The page offered printables on
Etsy only. Read: `growth/sales-agents-2026-12-08/site-funnel/FUNNEL.md`.

**An exception to 0030.** 0030 put a book link only on the page of a
station the book covers, and not on state, region, home or king-tide
pages. This adds one more place, `tide-calendars/`, and nothing else. The
king-tide pages are not changed.

**The list.** `src/tidehours/copy/state_books.json` maps a state code to
one book: its ASIN, year and title, checked as 0030 checks the station
list (`booklets.load_states`), with two more refusals: a code that is not
a state of the catalog, and an ASIN that the station list gives another
year or title. One book per state, the regional hardcover: California,
Northern California Coast (B0HSKQZKBP); Washington and Oregon,
Washington and Oregon Coast (B0HRTYK4FR); Maine, Maine Coast
(B0HRP6Z64Q); Massachusetts (B0HRTG9CCK); Georgia and Florida, Georgia
and Florida Atlantic Coast (B0HSKSRJFT); New Jersey, Delaware and
Maryland (B0HT7QZKP9). Every ASIN is a live book recorded in the owner's
to-do list. The Southern California and Carolinas hardcovers are not
listed: they had no ASIN recorded on 2026-12-08. A town's own booklet
stays on its station page only. The title pattern now allows a comma, for
"2027 Tide Tables: New Jersey, Delaware and Maryland" (the same change as
the branch that adds the newer books to station pages).

**Where and what.** In each state's section of `tide-calendars/`, after
that state's list of towns: "A printed 2027 tide table for this coast is
sold on Amazon as 2027 Tide Tables: Maine Coast." with the title as the
link. The frame is 0030's sentence with "this coast" for "this station"
(`stateBefore` in `copy/booklet_link.json`). The link is exactly
`https://www.amazon.com/dp/ASIN?tag=tidehours-20`, `rel="sponsored nofollow
noopener"` (0076; first drafted with no tag and `rel="noopener"`), no other
query parameter, no price, no claim, no image and no click event, with
Amazon's disclosure once, after the page's second paragraph and before the
first state section, while any state shows a book: the GA4
shop_click listener (0057) counts only links to www.etsy.com, so a click on
a book link is not counted. Counting it would need a new privacy sentence
from the owner. A listed state with no section on the page shows nothing.
Not in the page's title, description or JSON-LD, the sitemap, robots.txt
or llms.txt.

**When it leaves.** A book shows while the build's date (UTC) is in its
year or earlier, so a 2027 book leaves with the build of January 1, 2028.

**Privacy and terms.** While the page shows a book, the privacy page's
book section reads "Some station pages, and the tide calendars and posters
page, link to printed tide tables that Tide Hours publishes and sells on
Amazon. They are affiliate links: if you buy something after following
one, this site earns a commission, and it costs you nothing extra. As an
Amazon Associate I earn from qualifying purchases. A link takes you to
Amazon, where Amazon's own privacy notice applies." (0076) under the heading "Book links": the shape of the tide
gifts page's sentence (0041) with this page's name, and, like the page
sentence, awaiting the owner's approval. Without a book on the page, every
earlier wording is unchanged. The terms page already names
Amazon while station pages link to a book.

**Checked.** `check_site.py` works out from the build which sections are
due a sentence (`state_book_sections`), checks each one word for word with
its one link, address, rel and place after the list, fails a sentence on
any other page, in a section due none or outside a section, and then takes
them out before 0016's and 0030's Amazon rules run on the rest of the
page. `tests/test_calendar_books.py`: the committed list; the built
sentences; a bad list refused; the year's end; the privacy wording; and a
negative control for each check_site rule, each asserting the sabotage
changed the build.

**Freeze.** Not to ship before 2026-12-16 (the freeze in 0051). The held
Dec 18 branch also edits this page; whichever merges second resolves.

**Measured next.** Nothing on the site can count these clicks (above). KDP
sales by title, before and after, is the only read, and it cannot tell
site visitors from Amazon search.

**Reversible.** Yes: empty `state_books.json` (`{"books": {}}`) and the
next build has no sentence and the privacy wording of before. To remove
the code, drop `load_states`, `state_block`, the template lines, the copy
keys and the check.

**For the app:** nothing changes.

## 0076: Tide Hours' own book links carry the Associates tag tidehours-20 (owner, 2026-12-09)

**Reverses** 0030's untagged link, and the same rule for the books on the tide gifts page (0041). On
2026-12-09 the owner decided that every Amazon link to a Tide Hours book carries the Amazon Associates
tracking ID `tidehours-20`, which she created on 2026-11-05 with tidehours.com in the account's website
list.

**The link.** Exactly `https://www.amazon.com/dp/ASIN?tag=tidehours-20`: the book's own page and the
tag, nothing else (`booklets.book_url`). `rel="sponsored nofollow noopener"`, as 0016's links. Still no
click event, no price, no claim and no image. The tag is a constant in `booklets.py`
(`ASSOCIATE_TAG`), committed like the ASINs, so changing it is a reviewed change. It does not follow the
affiliate switch (0016): book links are tagged whether `AMAZON_ASSOCIATE_TAG` is set or not, and 0016's
king-tide searches stay off until that variable is set.

**Where it applies.** Every Amazon link the site builds is a book link through `book_url`: each station
page's book sentences (0030) and the book entries of the tide gifts page (0041; none is listed today).
The tide calendars page's state books (0075) take the same address and rel from `Booklet.url` and
`booklets.REL`, with Amazon's disclosure once on that page, before the first state section, and the
privacy words for that page (`privacyPages`) saying affiliate links in the same way.

**Disclosure.** Amazon's sentence, byte for byte as 0016's, "As an Amazon Associate I earn from
qualifying purchases.": on a station page, once, in its own paragraph right after the last book
sentence; on the tide gifts page, after the book section's sentence, before the links. The privacy
page's book section says the links are affiliate links and carries the same sentence, and its first
paragraph says "no display ads" while a book link shows, as 0016's does while its links are on.

**New words, for the owner's approval before the pull request opens.** The privacy page's book section
had said the links are plain, not affiliate links, and that this site sends nothing to Amazon, which
would no longer be true. Its three forms (`copy/booklet_link.json` `privacy`, `copy/gifts_page.json`
`privacyBooks` and `privacyBooksAndBooklets`) now say "It is an affiliate link: if you buy something
after following it, this site earns a commission, and it costs you nothing extra. As an Amazon Associate
I earn from qualifying purchases." (or the plural), in place of that sentence, reusing 0016's approved
words. The rest of each form is unchanged.

**Checked.** `check_site._check_booklet` holds each station page's link to its book's tagged address and
the new rel, and Amazon's disclosure to exactly once, word for word, right after the last book sentence;
a disclosure on a page with no book fails. `check_gifts` holds a book's link on the gifts page to the
new rel. The other Amazon rules (0016) are unchanged.

**Reversible.** Yes: `book_url` back to the bare address, `REL` back to `noopener`, drop the disclosure
paragraph, the gifts sentence's suffix and the privacy words.

**For the app:** nothing changes. Amazon links stay on the website only.

## 0077: Station pages and the tide calendars page link to the made-to-order tide calendar (2026-12-16)

**Status: prepared at the owner's request on 2026-12-16 ("Prepare the link", then "Add it there too"
for the tide calendars page). She approved the two sentences and the privacy words below on 2026-12-16
("Approve all").**

**Why.** The shop sells printable calendars for 40 towns, and a station page links to its own town's
calendar (0035). The other station pages link to no calendar, though the shop has one listing that is
made for any U.S. coast town a buyer names (Etsy listing 4620608762, live at the time of writing, with
up to 20 of the buyer's own dates marked). Nothing on this site links to it. A station's own page is
the best-matched place to say that a calendar can be made for that station. Each click is counted, so
the link also feeds the 2026-11-18 rule for revisiting a checkout on this site (100 clicks to Etsy a
month, two months running). The listing was not fetched for this change.

**The file.** `src/tidehours/copy/custom_calendar.json` holds the listing id, the calendar's year, the
link text and the two halves of each of the two sentences. `custom.py` refuses anything else: an address in place
of an id, a title other than "Custom Tide Calendar" and the year, a price, a link or a claim word in
the sentence. An empty listing id turns the link off, and the build is then byte for byte what it was.

**The sentence.** "A printable 2027 tide calendar can be made to order for this station, with up to 20
of your own dates marked on it, in the Tide Hours shop on Etsy: Custom Tide Calendar 2027." with the
title as the link. The link is exactly `https://www.etsy.com/listing/4620608762` with `rel="noopener"`,
as in 0035: no slug, no query string, no tracking parameter, no click event of its own, no price, image
or claim, and nothing in JSON-LD, the sitemap, robots.txt or llms.txt. The markup is
`templates/_custom_calendar.html.jinja`.

**Where it shows.** On the page of a station with harmonic constants of its own and no town calendar
showing, in the place the town calendar's sentence takes: after any booklet sentence, before any
poster or tide rings sentence. That is 1,193 of the 3,256 station pages today. A subordinate station's
page does not carry it: its tides are estimated from another station's, and the made-to-order
calendar's check against NOAA is made station by station at order time. Hull, the one subordinate
station with a town calendar, keeps that calendar's sentence. The sentence leaves a page when the
calendar's year is over on the station's own date, so it is gone with the builds of January 1, 2028
unless the file is given the next year's listing.

**The tide calendars page.** In the 30 days to 2026-12-15, 10 of the site's 15 clicks to Etsy came
from the tide calendars page and none from a station page, and station pages had 74 sessions. So the
page that lists the town calendars (0037) carries a sentence of its own, right after its two opening
paragraphs: "For a town that is not listed here, a printable 2027 tide calendar can be made to order,
with up to 20 of your own dates marked on it: Custom Tide Calendar 2027." with the same plain link. It
shows while any station page of the build carries the station sentence, and `check_printables` holds
it to exactly one, word for word, in that place (`_check_page_custom`).

**Open for the owner.** Along the Gulf of Mexico the tide turns slowly, and the order tool's
one-minute rule against NOAA refused two Galveston stations in the 2026-12-01 trial. The sentence
shows on Gulf stations too, as the listing itself says any U.S. coast town; an order the tool refuses
would have to be declined or made under a wider rule. Leaving the Gulf states out is a one-line change
if she prefers it.

**Privacy page.** With this link on, far more station pages link to Etsy than the towns with a product
of their own, so the shop section's list of pages ends "and many station pages" in place of "the
station pages of towns with a printable calendar, poster or tide rings art print". As published it
would read: "The home, About and king tides pages, the tide calendars and posters page, the tide gifts
page, the moon calendar page, and many station pages, link to the Tide Hours shop on Etsy. This site
sends nothing to Etsy. The link takes you to Etsy, where Etsy's own privacy policy applies."
`gifts.shop_notice` composes it; with the link off the words are as before.

**Clicks.** With GA4 on, a page that links to Etsy already carries the one `shop_click` handler
(0057), which sends `link_kind` "listing" and never the address. Nothing about the handler changes;
it now sits on these station pages too, and on no page without an Etsy link.

**Checks.** `scripts/check_site.py` works out the pages due the sentence from the catalog, the calendar
list and each page's own date (`custom_pages`) and holds it to the town calendar sentence's rules
(`_check_custom`): exactly one on each due page and none elsewhere, one link with exactly the listing's
address and `rel="noopener"`, no click event, the sentence word for word, between the tide tables and
the closing notes, after any booklet sentence and before any poster or tide rings sentence, and never
beside a town calendar's sentence. `tests/test_station_custom_calendar.py` proves each rule can fail.
The other tests build with the link off (`tests/conftest.py`), as they do for the gift list.

**Reversible.** Yes: set `"listing": ""` in `copy/custom_calendar.json`.

**For the app:** nothing changes. Shop links stay on the website only.

## 0081: King-tide calendar feeds (owner, 2026-12-16)

**Status: the owner approved the words on 2026-12-16 ("Approve as recommended"): one `webcal` link in each
sentence, the state feeds kept, Maine and Massachusetts stations in their state feeds only, 30-minute
events, no new privacy words and no counting. `publish.yml` passes `--king-feeds` to the build and to
`check_site.py`, so the feeds are on for the published site; a build without the flag is still the site
without them.**

**What.** With `tidehours --king-feeds`, the build writes static `.ics` files a visitor subscribes to
(`kingfeeds.py`): one per station on the king-tide page (`king-tides/stations/ID.ics`, an event for each
day of each of the station's runs in the twelve-month window, at that day's highest predicted tide), and
one per state calendar (`king-tides/STATE.ics`, an event for each run that state's page lists, at the
run's highest tide). The English king-tide page gains one sentence with one link under each station, and
each state calendar one sentence with one link under its "When are the king tides" box. Nothing is
computed that the pages do not already show: the feeds are the runs `kingtides.py` ranks.

**Off by default.** `Config.king_feeds` is False, and a build without the flag has no feed file and no
sentence, byte for byte (`tests/test_king_feeds.py` holds that, and a build of this branch without the
flag was compared with a build of `main`). `publish.yml` passes the flag to both the build and
`check_site.py`.

**How an event is written.**
- `DTSTART` is the high tide's instant in UTC, so there is no VTIMEZONE to get wrong and every app
  places it right; the title and description give the time on the station's own clock with its
  abbreviation ("5:57 AM PST"), because a subscriber elsewhere sees the instant in their own zone.
- The instant is the engine's own event, found over the season's window (`kingfeeds.instants`), never a
  wall time converted back: the 1 AM hour repeats each November, and a high tide falls in it at some
  stations (Cape Cod Canal, 2026-11-01, in the tests). The window must be the season's: the engine
  refines events from a grid that starts where the window does, and a one-day window put one high a
  tenth of a second later, across a minute (Alameda, 2026-12-23).
- UID `king-tide-STATION-YYYYMMDD@tidehours.com` (a state feed's: `king-tide-run-…`), from the station
  and the local date, so a feed fetched again or subscribed to twice never duplicates. The domain in it
  must never change once a feed is live.
- `DTSTAMP` is the day the harmonic constants were retrieved, so a rebuild is byte-identical and the
  feeds are not re-uploaded daily.
- Thirty minutes long (`EVENT_MINUTES`): a high tide is an instant, and apps draw a zero-length event
  inconsistently. `TRANSP:TRANSPARENT`, so it never marks anyone busy.
- Every event says prediction, not an observation, not a flood forecast, not for navigation, not a NOAA
  product, and links to the station's page. Calendar names hold nothing that needs escaping, because
  parsers differ on whether they unescape `NAME` and `X-WR-CALNAME`.

**The link** is the feed's `webcal://` address, which Apple Calendar and Outlook open as a subscription.
Google Calendar does not; the state sentence says to paste the address under "From URL". No click event.

**Not built.** No feed for the Maine and Massachusetts stations one by one (they have no section on the
king-tide page to carry a sentence; their state feeds exist). No Spanish events, so no sentence on the
Spanish page. No feed of ordinary daily tides: the week and beyond stay in the app.

**Checked.** `kingfeeds_check.problems`, called by `check_site.py`: with the switch off, no `.ics` file
and no feed sentence or `webcal:` link anywhere; with it on, every feed reads as RFC 5545 with a reader
that shares no code with the writer, its events are exactly the days or runs recomputed, each `DTSTART`
read from UTC into the station's zone is the day and minute computed, each title has that day's zone
abbreviation and the page's height, each description has the notices and the station link, a state feed
matches its page's rows, the bytes are the build's, and each page that names a feed has its sentence
once with one link. `tests/test_king_feeds.py` parses every feed with the `icalendar` library (a dev
dependency), checks both sides of each daylight-saving change and the repeated hour, and has a negative
control for each rule, each asserting the sabotage changed the build.

**Reversible.** Yes: do not pass the flag. To remove the code, drop `kingfeeds.py`, `kingfeeds_check.py`,
`copy/king_feeds.json`, the two template blocks, the `Config` field and the two flags.

**For the app:** nothing changes. The app keeps the seven-day table, favorites and widgets.

## 0079: Flood levels on station pages, and the one observation on the site: the live gauge reading (owner, 2026-12-16; flood levels on, the live reading off)

**Status: on 2026-12-16 the owner approved the flood levels words ("Approve flood levels"), with the National
Weather Service's levels where they exist and NOAA's at the other 16 stations, heights compared as printed,
and advisories as a link only. `publish.yml` passes `--flood` to the build and to `check_site.py`. The live
gauge reading (`--live-water`) stays off: its words and the Content-Security-Policy change are not approved.**

On 2026-12-16 the owner asked for a local draft of "live water and flooding" on station pages, in three
parts: flood thresholds, observed against predicted water level, and National Weather Service coastal
flood advisories (scope only). Both switches default to off, and with them off the
build is byte for byte the build before this change (measured on the full site, 3,760 pages,
`--now 2026-11-01T11:20:00Z`, `diff -r`).

**Source and terms.** NOAA CO-OPS's Metadata API lists its active water-level stations with their flood
levels (`mdapi/prod/webapi/stations.json?type=waterlevels&expand=floodlevels`): `nws_minor`,
`nws_moderate` and `nws_major`, the National Weather Service's levels for the gauge, and `nos_minor`,
`nos_moderate` and `nos_major`, NOAA's own high tide flooding levels, which it derives from the
station's tide range. They are feet on the station datum, so each station's MLLW on that datum comes
from `stations/{id}/datums.json` (same tidal epoch, 1983-2001, as `datums.json`). U.S. Government work
in the public domain; NOAA asks for attribution, which every page gives, and that its information not
be "modified in content and then presented as official government material"
(https://tidesandcurrents.noaa.gov/disclaimers.html). `api.tidesandcurrents.noaa.gov` serves no
robots.txt (HTTP 403, measured 2026-12-16).

**Coverage, measured 2026-12-16.** Of the site's 3,256 stations (1,232 harmonic, 2,024 subordinate),
236 harmonic stations are in NOAA's list, so have a gauge that reports. 186 of those have a minor flood
level: 170 from the National Weather Service (143 with all three levels, 11 minor and moderate, 15
minor only, 1 minor and major) and 132 from NOAA (all three), 116 with both. No subordinate station has
either. `data/flood.json` holds the 236, by `scripts/refresh_flood.py` (187 requests), hashed in
docs/DATA.md.

**Part 1, flood levels (`--flood`, `Config.flood`).** A station with a minor level gets one section,
after its two days and before Nearby (`flood.py`, `_flood.html.jinja`, words in `copy/flood.json`):

- One set of levels, in feet above MLLW: the National Weather Service's when it has a minor level,
  because its watches and advisories are issued against them, and NOAA's otherwise (16 stations), with
  a sentence saying NOAA works those out from the tide range. The two sets are never mixed on a page.
- Which of the page's predicted high tides reach a level, or that none does and which is highest. A
  page with no high tide in its two days says so and names no height.
- Heights are compared as the page prints them, at a tenth of a foot (`flood.tenth`). San Francisco's
  minor level is 7.04 ft and prints as 7.0 ft; a predicted high of 6.96 ft prints as 7.0 ft in the
  table and so counts as reaching it. The other choice, comparing the unrounded numbers, would have the
  sentence say a tide the table shows at 7.0 ft does not reach a level shown at 7.0 ft. The section's
  last line says how heights are compared.
- That it is not a flood forecast, what moves real water, that flood watches, warnings and advisories
  come from the National Weather Service, with a link to its forecast for the station's coordinates
  (`forecast.weather.gov/MapClick.php?lat=..&lon=..`), and a link to NOAA's observed water levels for
  the station. The word "official" stays out of the copy, as `check_hygiene` requires.

For the build of 2026-12-23, 17 of the 186 pages have a predicted high at or above their minor level
(San Francisco on December 23 and 24); on 2026-11-01, none.

**Part 2, the water now (`--live-water`, `Config.live_water`; needs `--flood`).** Every page has said
its numbers are predictions, not observations. This is the first observation, and the exception is
kept this narrow:

- The build never writes one. On the page of a station in `data/flood.json`, `_live.html.jinja` puts a
  hidden section with an empty paragraph after the lead, and `_live_script.html.jinja` asks NOAA's Data
  API from the reader's browser: `datagetter?date=latest&product=water_level` and the same for
  `product=predictions`, datum MLLW, `application=tidehours.com` as NOAA asks callers to identify
  themselves. It shows the reading, its time on the station's clock, NOAA's own prediction for the same
  minute and the difference, and says when the reading is at or above a flood level and when NOAA has
  not yet checked it (`q` other than `v`).
- No answer, an answer that is not a number, a reading over 30 minutes old or after the reader's
  clock: the section stays hidden. An absent reading is never shown as a value.
- The comparison is NOAA's prediction against NOAA's observation, both fetched; the script never
  computes a tide and never touches the build's numbers.
- The section says the reading is an observation the browser asked NOAA for, that every other number
  on the page is a prediction, and where flood watches, warnings and advisories come from. The page's
  closing "They are predictions, not observed water levels" stays, and is now checked.
- The privacy page gains a section saying the browser asks NOAA and that NOAA sees the reader's IP
  address and the station. The request is sent without credentials and with no referrer.

Checked before building: NOAA's Data API answers a browser on another origin
(`access-control-allow-origin: *`, measured); it publishes no fixed rate limit, says it throttles heavy
use by a single customer, and each reader's two requests come from the reader's own address; it marks
real-time data preliminary. Measured in a browser from a local build on 2026-12-16 (Charleston: observed
2.4 ft, predicted 2.7 ft). **Not yet possible on the live site:** tidehours.com's Content-Security-Policy
(a CloudFront response headers policy, not in this repository) has `connect-src 'self'` plus Google's
hosts, so the browser would refuse the request and the section would stay hidden. Turning this on is
three owner steps in order: approve the words, add `https://api.tidesandcurrents.noaa.gov` to
`connect-src`, then add `--flood --live-water` to the build and to `check_site` in `publish.yml`.

A more frequent build was the alternative and is not a fit: gauges report every 6 minutes, the site
builds once a day, and the build must not depend on NOAA being up.

**Checked (`floodcheck.py`, called by `scripts/check_site.py --flood --live-water`).** Every station
page says its numbers are predictions, not observed water levels. Each flood levels section is rebuilt
from the page's own tide tables and compared word for word, with its stamp, links and place. The live
section must be hidden, empty and free of digits, on exactly the gauge pages, with its source sentence,
one script and one mention of NOAA's service; the privacy section is there exactly while the switch is
on. With a switch off, any trace of its feature anywhere in the build fails. `tests/test_flood.py` has a
negative control for each rule and runs the page's script in Node against faked NOAA answers.

**Part 3, National Weather Service coastal flood advisories: scoped, not built.** The source would be
`api.weather.gov/alerts/active` (public domain). Three ways on a static site:

1. From the reader's browser, as part 2: no hosting cost, about a day of work, one more `connect-src`
   host and privacy sentence. Its risk is the reverse of part 2's: when the request fails the page shows
   nothing, and nothing reads as "no advisory". An advisory's text is long, and a gauge on a pier can
   sit just outside the land zone an advisory names, so it needs a station-to-zone file, which was not
   measured because `api.weather.gov/robots.txt` disallows everything to automated clients (measured
   2026-12-16) and the portfolio's agents respect robots.txt.
2. At build time: an advisory lasts hours, so the build would have to run every 15 to 30 minutes, about
   2,900 builds a month in place of 30: past the private repository's Actions minutes, roughly $9 a
   month of CloudFront invalidations beyond the free 1,000, and a stale warning whenever a build fails.
3. A scheduled job that writes one small file the pages read: new AWS pieces, the same robots question,
   and a file that can go stale unseen.

Part 1's link to the National Weather Service forecast for the station's coordinates already leads to
any advisory in force, costs nothing and cannot go stale. The recommendation is to stop there.

**Reversible.** Yes: both are switches. Removing the feature is `flood.py`, `floodcheck.py`, the three
partials, `copy/flood.json`, `data/flood.json` with its DATA.md line, `scripts/refresh_flood.py`, the
includes in the station and privacy templates and the flags.

**For the app:** nothing changes. The app shows predictions only.

## 0082: A tide clock page, and each station's answer, measured; on in the publish workflow (owner, 2026-12-17)

**Status: on. On 2026-12-17 the owner said to start, and the same day approved the wording, so
`publish.yml` passes `--tide-clock` to the build and to `check_site.py`. The build's own default stays off.**

**Why.** Google's Keyword Planner puts "tide clock" at 1K to 10K US searches a month (read 2026-12-17,
for December 2025 to November 2026). The questions Google suggests with it are ones this site's engine
can answer for each station: "do tide clocks work on the west coast", "do tide clocks work in the gulf
of mexico", "are tide clocks accurate", "how to set a tide clock", "tide clock online". Nothing on the
site answered them.

**What a tide clock is.** A clock with one hand that goes around once every 12 hours 25 minutes 14
seconds, half a mean lunar day (44,714 seconds), and points to "high tide" once a turn. It assumes high
tides that far apart, every time.

**The measurement (`src/tidehours/tideclock.py`).** For each of the 1,232 harmonic stations, the
engine's own predicted highs for 2027 (the UTC year, plus a day each side). For each UTC month the
clock is set to the setting that fits that month's predicted highs best: their circular mean on the
clock's cycle. Then each of the clock's high-tide moments in the month is compared with the nearest
predicted high, and counted when it is within 30 minutes and when it is within 60. That is 704 to 707
clock highs a station, 705 at most of them. No station had a month without a predicted high.

This is the best case for the clock. A real one is set once, at one high tide, so a real one does no
better than this.

**The verdict** is from the percent of clock highs within an hour of a predicted high, as a whole
percent, the number the page shows, so the number and the label never disagree (as 0014):

- 90 and up: "keeps close".
- 70 to 89: "rough guide".
- 50 to 69: "often more than an hour off".
- under 50: "does not follow the tide".

These cut-offs are the site's own, not NOAA's. For scale: a clock pointing at random would be within an
hour of one of two daily highs about 16% of the time (4 hours of each 24 hours 50 minutes). The lowest
stations measure 14%.

**Results, computed 2026-12-17 from the committed `stations.json`.** Of the 1,232 stations: 470 keep
close, 302 rough guide, 149 often more than an hour off, 311 do not follow the tide. By the home
page's groups of states (0040), the percent within an hour at the lowest station, the middle station
(the median) and the highest:

| Group | Stations | Lowest | Middle | Highest | Close | Rough | Often off | Does not follow |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Atlantic coast, ME to FL | 592 | 14 | 96 | 100 | 429 | 48 | 43 | 72 |
| Gulf Coast, FL to TX | 364 | 14 | 40 | 100 | 74 | 26 | 40 | 224 |
| Pacific coast, WA, OR, CA | 149 | 25 | 66 | 100 | 10 | 49 | 68 | 22 |
| Alaska | 260 | 16 | 77 | 100 | 29 | 175 | 26 | 30 |
| Hawaii and the Pacific islands | 18 | 34 | 68.5 | 97 | 1 | 7 | 7 | 3 |
| Caribbean (PR, VI) | 59 | 17 | 47 | 89 | 0 | 23 | 5 | 31 |

Florida's 211 stations are in both the Atlantic and the Gulf group, as on the home page, so the groups
add up to more than 1,232. One station has no state and is in no group. No station in Alabama (19
stations, highest 43), Mississippi (15, highest 45), Louisiana (50, highest 46) or Texas (69, highest
40) reaches 50.

Named stations, percent within an hour: Boston 99, Newport, RI 100, New York (The Battery) 94,
Charleston (Customhouse Wharf), SC 94, Wilmington, NC 90, Key West 76, Honolulu 76, San Diego
(Broadway) 66, San Francisco (Golden Gate) 63, Monterey 59, Seattle 56, Pensacola 43, Galveston
(Galveston Channel) 32.

By type of tide (0014), lowest, middle and highest: semidiurnal 69, 98, 100; mixed, mainly semidiurnal
32, 78, 100; mixed, mainly diurnal 16, 30, 88; diurnal 14, 32, 49. So the type of tide does not settle
it by itself: a mixed, mainly semidiurnal station can be at 32 or at 100. That is why each station is
measured.

**Data.** The counts are committed in `src/tidehours/data/tideclock.json` (schema 1): the year, the
cycle in seconds, the date computed, the SHA-256 of the `stations.json` it came from, and for each
station three numbers: clock highs, within 30 minutes, within 60. `scripts/refresh_tide_clock.py`
writes it with no network, in about 35 seconds (measured), and docs/DATA.md records its hash. It is not
computed in the daily build: that would add about 35 seconds to a build of about 9. A test recomputes
a sample of stations from the raw constants and fails if the file was computed from another
`stations.json`.

The 2,024 subordinate stations have no constants of their own. Their highs are the reference station's
moved by a fixed number of minutes, so a subordinate page shows its reference station's measurement
and says so.

**On the site, with `--tide-clock`** (`Config.tide_clock`, off by default; `--tide-clock-data` names
another file, for tests):

- `/tide-clock/`: the answer by coast first, then a table of every state with a measured station
  (stations measured, the middle station's percent, the lowest and the highest, the verdict), what a
  tide clock is, how to set one, and how it was measured. In a state's row the middle of an even
  number of stations is the lower of the two, so the row's percent is always one station's. English
  pages get a footer link, "Do tide clocks work here?".
- Each station page: a section "Does a tide clock work at {place}?" with the verdict sentence and both
  percents, and a clock face.
- The clock face is a dial whose hand the page's script places between the last and the next
  predicted high or low already on the page. The build adds one more time in `data-before`, the last
  high or low before the page's first day (looked for in the 36 hours before it), so the hand has
  somewhere to be before the day's first tide. The script never computes a tide (as 0038) and fetches
  nothing. The face is hidden in the HTML and shown only when the reader's clock is between a high
  and a low that are on the page: absence never renders as a value.
- The face differs from a real tide clock on purpose. It follows the predictions, not a fixed 12 hour
  25 minute cycle, and the page says so.

The measurement is of predictions against a fixed cycle. It says nothing about observed water, and
the pages keep saying what every page says: predictions, not observations, not for navigation, not a
NOAA product.

**Relation to earlier decisions.** 0002 (build time, not the browser) is unchanged in substance: like
0038, the script only reads the times the build wrote. 0016 left a tide clock out of the Amazon links
because the king-tide stations are mixed tides and the page could not stand behind the claim. This
entry measures exactly that. It adds no Amazon link. Whether the hub links to clocks, only for coasts
where they keep close, is a separate owner decision and is not taken here.

**Checked.** `scripts/check_site.py` (`src/tidehours/tideclockcheck.py`) checks that every station
page shows exactly its measured verdict and percents, or none; the hub's rows; the footer link; and
that nothing of the feature appears with the switch off. The tests include negative controls, and the
clock face is tested by running the shipped script under Node.

**Stop rules** (the owner's plan, `growth/tide-clock-plan-2026-12-17.md` in the portfolio's
`_agent-tools`). Read Search Console 8 weeks after the pages are indexed. No more page types if the
tide clock pages together have under 500 impressions in 28 days or none ranks better than position
30.

**Reversible.** Yes: take `--tide-clock` out of both commands in `publish.yml`.

**For the app:** nothing changes. The app does not show a tide clock or this measurement.

## 0083: Three drawings on the About page, computed (owner, 2026-12-17)

The About page explained the method in words only. The owner asked for
graphics on it on 2026-12-17.

**What.** Three drawings, each the engine's own numbers for a fixed day
(San Francisco, 2026-11-10 and 11), so the page is the same from build to
build and its sitemap lastmod does not move:

- **A tide as a sum of waves**, in The method: San Francisco's four
  largest constituents by the year's amplitude (M2, K1, O1, S2), each drawn
  alone, and the sum of all 33, over two days. `aboutfigs.contributions`
  gives each constituent's part; a test holds their sum plus the mean level
  to `HarmonicPredictor.heights` within 1e-9 ft, and fails without the
  largest one.
- **A subordinate station**, after it: San Francisco's highs and lows for
  one day and the same ones at Napa (station 9415623) after NOAA's
  corrections, 2 h 5 min and 2 h 37 min later, highs times 1.22 and lows
  times 0.9. A test holds the moved points to `SubordinatePredictor`'s own.
- **A station page's chart with a key**, in How to read a tide page: the
  chart `station_day` draws for that day, unchanged, and a key for the
  dots, the datum line and the shading.

**How.** `src/tidehours/aboutfigs.py`, inline SVG with the chart classes
and color tokens already in `style.css`; no image file, no script, nothing
fetched. No drawing has text in it, as on the station charts (axe cannot
measure text over a drawing): the words are an HTML key and a caption, the
caption says what the drawing shows with its numbers, and the SVG is
hidden from assistive technology. `Catalog.constituent_names` is new, for
the names in the predictor's order.

**For the app:** none; display only, the method is unchanged.

**Reversible.** Yes: remove the three figures from `about.html.jinja`.

## 0087: A year page for each station with a 2027 book or calendar; on in the publish workflow (owner, 2026-12-19)

**Status: on. On 2026-12-19 the owner approved the wording as built and confirmed that two tides a
month fits the rule that the 7-day table stays in the app, so `publish.yml` passes `--year-pages` to
the build and to `check_site.py`. The build's own default stays off.**

**Why.** The page that converts best is `/tide-calendars/` (8 clicks in 106 impressions in the 28 days
to 2026-11-29), and its queries are "2027 tide chart", "2027 tide tables" and "tide 2027". Station pages
answer "tides today" and sit at positions 17 to 60, behind NOAA and the big tide sites. A page per town
for the coming year meets the "<town> tide chart 2027" and "<town> tides 2027" searches, and is the
page from which a printed table or calendar for that town is the natural next step.

**What it shows.** For each month of 2027: the highest high tide and the lowest low tide, with the
date, the minute and the height, and the dates of the month's full and new moons in the station's own
time zone. Above the table, the year's highest and lowest. Below it, a short paragraph on spring and
neap tides, then the station page's own book sentences, Amazon's disclosure and calendar sentence,
word for word (0030, 0035, 0076), and the closing notes every page carries. It never shows a day's or a
week's table: every day of the year is what the book and the calendar are for, and the 7-day table is
the app's (0001). Twenty-four tides a year do not replace either.

**Which stations.** An indexable station whose page links to a book or a calendar for 2027: 61 in a
full build. A twin's page is noindex (0033), so it gets none. Posters, tide rings and the made-to-order
calendar do not make a year page; a year page carries no sentence for them.

**How the months are found.** One call to the station's predictor over the station's local year,
stands removed as on every page (0004), each event filed under its local date's month. A month with no
high or no low says so in words. `yearcheck.py` (run by `check_site.py --year-pages`) finds each month
again with its own predictor call per local month, so a month boundary handled differently would show;
`tests/test_year_pages.py` finds three months again from the same days a station page computes. With
the switch off, `check_site.py` fails a build that has a year page or a link to one.

**The year** is fixed (`yearpage.YEAR`, 2027), as the moon page's and the tide clock's are (0069,
0082): a new year is an edit to the constant, never the clock. The books and calendars leave the
station pages on January 1, 2028 (0030, 0035), and the year pages with them. Before then, the 2028
products and a change of the constant should land together.

**Wording.** Everything on the page that is not a book or calendar sentence is new; the owner
approved it as built on 2026-12-19: the title ("<place> tides 2027: highest and lowest each month", shorter forms when
it does not fit in 60 characters), the description, the heading, the lead, the year's sentence, the
spring tides paragraph and the station page's link ("<place> tides in 2027: the highest and lowest
tide of each month").

**For the app:** none; display only, the method is unchanged.

**Reversible.** Yes: leave the flag off, or remove it from `publish.yml`.

## 0088: Titles and descriptions that carry the searched words, and a link to Lake Notice on the 21 stations that share a water with it (owner, 2026-12-19)

**Why.** Search Console, United States, 2026-11-21 to 12-18: 71 clicks from
8,947 impressions at average position 27.6. The rows that name a page and a
query (3,960 impressions; Google withholds the rest) show the words the
station, state and region pages are found for:

| Page group | Pages with impressions | Impressions | Clicks | Position | "tides" | "tide chart" | "high tide" | "tide schedule" | "tide times" |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Station pages | 308 | 1,350 | 1 | 61.9 | 390 | 363 | 200 | 85 | 12 |
| State pages | 19 | 1,297 | 2 | 56.3 | 351 | 280 | 248 | 173 | 24 |
| Region pages | 51 | 541 | 0 | 52.1 | 147 | 127 | 88 | 70 | 11 |

"Tide chart" is searched most after "tides", and "tide schedule" far more
than "tide times", the words the state and region titles used. On 2026-12-19
the owner chose to rewrite titles and descriptions for the pages with the
most impressions and fewest clicks, and to link her sites to each other
where the place matches.

**What changed.**

- **Station titles** (1,475 of 3,256 pages). A name too long for "NAME
  tides today: high and low tide chart" now takes "NAME tides today: tide
  chart" (names of 24 to 36 characters) where it took "NAME tides today:
  high and low" or "NAME tides today". The page has the chart. The first
  tier, the two shortest and every description are as they were (0020,
  0032).
- **State titles** (29 pages). "STATE tides today: tide charts for N
  stations", was "tide times at N stations". The page lists every station
  and each links to its chart; the description (0066) is unchanged.
- **Region titles** (319 of 370 pages). "PLACE tides today: tide schedule",
  was "tide times": a region page lists every station's highs and lows for
  the day (0039). A page with no day lists names only (`hub_day`), so it
  keeps "tide times", as does a name too long for "tide schedule".
- **Region descriptions** (350 of 370 pages). "PLACE tide schedule for Dec 19: high
  and low tide times at N NOAA stations. Each place links to its tide chart
  and the next day's tides.", then without "and the next day's tides", then
  the first sentence alone, the longest that fits in 155 characters. Dated,
  like the station and state descriptions, so it is true whenever it is
  read. A region with one station, or with no day, keeps the wording of
  2026-11-15.
- **Lake Notice links** (21 station pages). lakenotice.com has a page for
  each water in California's toxic-algae records and New York's bloom
  history. `copy/sister_links.json` lists the tide stations on twelve of
  those waters, by hand: Monterey Bay, Mission Bay, Carquinez Strait, Napa
  River, Sonoma Creek, False River, Three Mile Slough, Old River, Middle
  River, Grant Line Canal, Eel River and the Lower Hudson River. An entry
  counts only while the station's display name is the one it is pinned to
  and the water's name is in the station's name or its NOAA region
  (`sister.for_station`), so Sausalito does not link to Richardson Bay, nor
  an Oakland station to "San Francisco Bay (Alameda County)". The page
  carries one sentence, "Also from the maker of Tide Hours: WATER toxic
  algae advisories on Lake Notice." (New York: "algae bloom history"), with
  one plain link, after every book, calendar and print sentence and every
  other section, before "What these numbers are". All twelve pages answered
  200 on 2026-12-19. `sister.problems`, run by `check_site`, fails the build
  if a listed page lacks its sentence, the sentence differs, or any other
  page links to lakenotice.com.

**Not changed, and why.** The king-tide pages: 351 of their 457 impressions
are in the top ten and their titles were set on 2026-11-29 and 12-17 (0045,
0067); they give the dates, which answers "when is the next king tide" on
the results page. The home page, the tide gifts page and the tide calendars
page: pull requests 84 and 86 hold their titles. The moon calendar page
(position 69) and the tide clock page (another branch holds 0085). No link
to trouttruck.com: its waters are stocked lakes, ponds and streams, and the
Great Lakes, where NOAA predicts no tides, so no tide station shares a
place with one.

**What a title cannot do.** 82 percent of the station pages' impressions
and 77 percent of the state pages' are at position 51 or lower, where no
title is read. These words are for ranking as much as for clicks; the year
pages (0087) and links from other sites are what move position.

**For the app:** none.

**Reversible.** Yes: remove the second entry of `TITLE_TIERS`, restore the
two `*_TITLE_TIERS` lines and the region template's description, and empty
`links` in `copy/sister_links.json`.

## 0089: State pages link the places people search for on them (owner, 2026-12-19)

**Status: the owner approved the list and its wording on 2026-12-19.**

**Why.** In Search Console's US rows for the 90 days 2026-09-20 to 2026-12-18, state pages are
shown for town searches they rank poorly for, at positions of about 55 to 80: "tide schedule
newburyport ma" (25 impressions on `/states/ma/`), "high tide portsmouth nh today", "clinton ct tide
schedule", "low tide gulf shores alabama", "tides at woodland beach delaware". The town's own
station page is the better answer. On 2026-12-19 the owner decided that state pages should link
those towns' station pages more prominently. Every station is already linked in the region lists
lower on the page; a state with dozens of stations buries the one a searcher wants.

**What it shows.** Under the lead and the day's highs and lows, before the region jump list, a short
list headed "Often-searched places": one link per place, A to Z, to that station's page. The list
comes from `copy/state_towns.json`: 48 places in 14 states. A place is listed only when the station's
own NOAA name carries it (the link text is a part of the display name, such as "Clinton Harbor" for
Clinton Harbor, CT, or "Nut Island, Quincy Bay" for a Quincy search), the searches for it on the
state page add up to at least 3 impressions, and one station clearly carries the name. Searches for
towns no station is named for (Frisco, Avon, Kure Beach and Buxton in North Carolina; Ogunquit in
Maine; Orange Beach in Alabama) get no link: the site does not decide which station stands for a
town its name does not carry. Places with two or more stations of that name and no clear first
(Beaufort, NC; Richmond, VA; Long Branch and Dividing Creek, NJ) are left out too.

**When an entry stops applying.** Each entry is pinned to the station's display name. If that
changes, or the station leaves the state, the entry is dropped and `tests/test_state_towns.py`
fails; a state with no entry that applies shows no list and no heading. `check_site.py`
(`check_state_towns`) holds the built pages to the file. Typing in the find box hides the list,
as it hides the region jump list.

**For the app:** none; display only.

**Reversible.** Yes: remove an entry, or the file's states.

## 0090: A 2027 page per state for its year pages; built behind a switch, off (2026-12-19)

**Status: off. Built with `--state-year-pages` (which needs `--year-pages`); the build's default and
`publish.yml` leave it off. The wording is new and awaits the owner's approval before the switch goes
into `publish.yml`.**

**Why.** `/tide-calendars/` converts best, from searches like "2027 tide tables" and "2027 tide chart"
(0087). The year pages (0087) answer "<town> tides 2027". Nothing answers "<state> tides 2027" or
"<state> tide chart 2027", and the year pages have no page that lists them: each is linked only from its
own station page. A page per state gathers them, so a person who searches the state lands one click from
the town's year page, where the book and calendar sentences are.

**What it shows.** At `/states/<code>/2027/`: a table with a row per town of the state that has a year
page, in the state page's coast order. Each row gives the town (linked to its year page), its region,
the year's highest high and lowest low with date, minute and height (the numbers the year page states
as the year's), and what the year page links to: "Book", "2 books", "Calendar", "Book and calendar" or
"2 books and a calendar". A town with no high or no low says so in words. Heights are MLLW at each
town's own station, and the lead says so; the page does not rank towns against each other, because
each height is measured from a different datum. Then the closing notes every page carries.

**No product link of its own.** The page carries no Amazon or Etsy link: the year page carries the
station page's sentences word for word (0030, 0035, 0076), and two copies of every sentence would need
the disclosure rules worked out again for a page that lists many books. `check_site`'s Amazon and Etsy
rules already fail a page that is due none and has one; `tests/test_state_year_pages.py` sabotages it.

**Which states.** A state with at least two indexable stations that have a year page
(`stateyear.MIN_TOWNS`). In a full build on 2026-12-19: Alaska, California, Delaware, Florida, Georgia,
Maine, Massachusetts, New Jersey, North Carolina, Oregon, South Carolina and Washington (12). New
Hampshire and Maryland have one each, which is that town's year page already.

**Links.** Each year page of such a state gains one line after its book and calendar sentences:
"<State> tides in 2027: the highest and lowest tide at each town with a printed tide table or
calendar." The state page, the home page and the menus do not link to it (state.html.jinja is in an
open pull request); it is in the sitemap.

**Checked.** `stateyearcheck.py` (run by `check_site.py --state-year-pages`) works out the due states
again from the stations due a 2027 book or calendar, and holds each page's rows to exactly those
stations, each row's high and low to its year page's stated highest and lowest, each year page's one
link, and no noindex with its own canonical. With the switch off, it fails a build that has a state
year page or a link to one. A full build with both switches: 3,833 pages, 0 problems.

**Wording (DRAFT, awaiting approval):** the title ("<State> tides 2027: highest and lowest by town",
shorter forms past 60 characters), the description ("<State> tides in 2027: the highest and lowest
predicted tide at N towns, from <first> to <last>."), the heading, the lead, the table caption, the
paragraph under the table, and the year page's line.

**The year** follows `yearpage.YEAR`, and the pages leave with the year pages.

**For the app:** none; display only.

**Reversible.** Yes: leave the switch off.

## 0091: State and region pages name the coast books of the stations they list, behind --hub-books (owner, 2026-12-19; on in publish.yml)

**Why.** State and region pages are the site's "<state> tides" and "<region> tide chart" pages,
and they had no link to anything to buy: no book, no calendar. A reader who lands on
`/states/ca/` or `/states/me/casco-bay/` and wants the whole year has nowhere to go but back to
search. The books are the products that cover a coast rather than a town, so the state and
region pages are where they fit.

**What they show.** Below the page's list of stations, one sentence per coast book, then Amazon's
disclosure once, right after the last one. A coast book is one `copy/booklets.json` lists under two
or more stations (`booklets.coast_asins`): today the nine regional hardcovers and paperbacks. A page
names each coast book that one of the stations it lists shows on its own page in this build, once,
in the order the page lists the stations, so California names Northern California before Southern
California and a book leaves a page the day it leaves its stations' pages (its year over, 0030). A
town's own booklet stays on that town's station page. In a full build: 12 state pages and 40 region
pages.

**Wording.** No new sentence: the tide calendars page's (0075), "A printed 2027 tide table for this
coast is sold on Amazon as <title>.", with the book's own page and Tide Hours' Associates tag and
nothing else (0076), rel="sponsored nofollow noopener", no click event, no price and no claim. The
privacy page's book sentence adds "some state and region pages" to the pages it names, in the same
frame (`privacyPages`). The owner approved the placement and the privacy words on 2026-12-19.

**Checks.** `check_site.py --hub-books` finds the due books of each state and region page again from
the station ids in its lists of stations and each station page's own book sentences, and fails a
missing, extra or reordered sentence, other words, another address or rel, a click event, a sentence
above the list, or a disclosure that is not once, right after the last sentence. Without the switch
it fails any such sentence. `tests/test_hub_books.py` holds negative controls for each rule.

**For the app:** none; display only.

**Reversible.** Yes: the switch is off by default; take `--hub-books` out of the two commands in
`publish.yml` to turn it off.

## 0092: Nineteen stations' time zones corrected to the law's zone lines (agent, 2026-12-20)

**What was wrong.** A station's zone comes from NOAA's offset (`timezonecorr`) in the app's bundle.
For 19 stations that offset puts the station on the wrong side of a zone line, so every time on the
page (tides, sun, moon, the next-tide script) was an hour off for the place, under the wrong zone's
name. Okaloosa Island, for example, showed Eastern time; Fort Walton Beach keeps Central time.

**The fix.** `catalog.TZ_CORRECTIONS` gives each of them the zone 49 CFR Part 71 sets:

- Eastern, east of Florida's line (71.5(f): the Apalachicola River, the Jackson River, the
  Intracoastal Waterway and the west line of Gulf County): Indian Rocks Beach (Coastal) 8726601,
  Dog Island 8728408, St. George Island Northeast End 8728486 and Sikes Cut 8728669, White Beach
  8728694.
- Central, west of it: Deer Point Lake 8729082, Sulphur Point 8729142, Okaloosa Island 8729547,
  Navarre 8729717; and Sabine Pass, Texas, 8770570 (NOAA's own record says CST with a -5 offset).
- Alaska time (71.11), east of 169 degrees 30 minutes west: Blue Fiord 9454818, Chowiet Island
  9458519, Nikolski 9462450, Rootok Island 9462723.
- Hawaii-Aleutian time (71.12), Aleutian Islands west of that line: Yunaska Island 9462144 and
  9462161, Chuginadak Island 9462239, Herbert Island TWC2223, Amukta Island TWC2229.

The Pribilofs, St. Matthew and St. Lawrence Island lie west of the line but are not Aleutian
Islands, so they keep Alaska time, as the catalog already had them. Five Florida stations on the
line itself (Huckleberry Landing, Lake Wimico, White City ICWW, Overstreet, the Apalachicola River
railroad bridge) are left as NOAA has them. `tests/test_station_zones.py` checks the 19 and the
rules by coordinates for the Gulf states, Florida away from the line, and Alaska.

Pensacola Bay's hub page was the tests' example of a region in two zones only because Navarre
was wrongly Eastern; it is now all Central, so `test_hubs.py` and `test_today.py` use NOAA's
"Gulf Coast-cont." (Okaloosa Island, Central, to Cedar Key, Eastern) instead.

**NOAA's checks did not catch it.** NOAA's predictions in local time use the same offset, so a
comparison in local time agrees with the wrong zone. The golden tests compare in GMT.

**For the app:** the same corrections belong in `pipeline/states.py` `TZ_CORRECTIONS`; until then
the app's bundle carries the same wrong zones for these 19 stations.

**Reversible.** Yes: remove the entries.

## 0093: The tide clock page links to Amazon searches for tide clocks; on in the publish workflow (owner, 2026-12-30)

**Why.** 0082 left this open: "Whether the hub links to clocks, only for coasts where they keep
close, is a separate owner decision and is not taken here." 0016 had left a tide clock out of the
king-tide links because that page could not stand behind the claim. The tide clock page now measures
it, station by station, so a reader can check their own station before buying. A public keyword
tool puts "tide clock" at about 9,900 searches a month, 18,100 in December (RankHero, read
2026-12-22; an estimate on Google's volume buckets), and the Keyword Planner read in 0082 agrees
on the size.

**What.** With `--tide-clock-links` (which needs `--tide-clock`), `/tide-clock/` ends with one more
section, after "How this was measured", so the page's answer, its table and its method come first
(as 0016 did on the king-tide page). `src/tidehours/copy/tide_clock_links.json` holds every word:

- Label: "Affiliate links". Heading: "Shopping for a tide clock".
- "Before you buy, look up your station. The table above and each station page say how closely a
  tide clock follows the tide there. Where it keeps close, these Amazon searches show what is sold."
- "These are affiliate links. If you buy something after following one, this site earns a
  commission, and it costs you nothing extra. As an Amazon Associate I earn from qualifying
  purchases. The links are Tide Hours', not NOAA's, and NOAA does not endorse them or Amazon. This
  site has not tested any clock. How these links work." (the last four words link to the privacy
  page's new paragraph)
- Three links: "Tide clocks" (a search for "tide clock"), "Brass tide clocks" ("brass tide clock"),
  "Clocks that show the time and the tide" ("time and tide clock").

The privacy page gains a "Tide clock links" paragraph (`#tide-clock-links`), and says "no display
ads" and names Amazon on the terms page, as it already does while a book link shows.

**Searches, not products.** As 0016: no brand, price, rating or image, and no named clock. The site
has tested none, and says so. Each link is `https://www.amazon.com/s?k=...&tag=tidehours-20` with
rel="sponsored nofollow noopener" and nothing else.

**The tag** is the committed `tidehours-20` the book links carry (0076), not the
`AMAZON_ASSOCIATE_TAG` variable: that variable is the king-tide switch (0016), which stays as it is,
off. Turning this on does not turn that on.

**No link on station pages.** Only the hub. A station page keeps its measured answer and its clock
face and sells nothing.

**Analytics.** A click is counted as `gear_click` with placement `tide_clock`, as the king-tide
links are, without the link's address. The privacy paragraph says so.

**Checked.** `scripts/check_site.py --tide-clock-links` (`_check_clock_links`): the section is on
the tide clock page once and nowhere else; one to three links, each a plain Amazon search with
exactly the `k` and `tag` parameters, the committed tag and the required rel; Amazon's disclosure
once, word for word, before the first link with no heading between; the section after the end of
the method section; Amazon not in the page's JSON-LD; the privacy paragraph present exactly when
the switch is on. With the switch off the section is a problem wherever it appears.
`tests/test_tide_clock_links.py` builds with the switch off (no trace) and on, and its negative
controls change the tag, the address, the rel, the disclosure, the place and the number of links,
and remove the section; each edit is asserted to apply, and each makes the check object.

**Stop rule (from the 2026-12-17 plan).** Remove the links if they show no click 12 weeks after
they go live.

**Reversible.** Yes: take `--tide-clock-links` out of the two commands in `publish.yml`.
