---
name: gsc-core
description: Always-on reference for the gsc CLI — every command and flag, how to read the JSON output, the date convention, and SEO benchmarks used by all the gsc analysis skills.
user-invocable: false
metadata:
  version: "1.0.16"
---

# gsc-core

Shared reference for every `gsc-*` skill. The `gsc` binary is the only way these
skills reach Google Search Console — always call it with `--format json` and parse
the result. `--format` is **global** and comes *before* the subcommand.

## If `gsc` is not found

Inside the gsc-cli project itself, call it as `uv run gsc ...`. Anywhere else, ask
the user to install it (`uv tool install gsc-cli` or `pipx install gsc-cli`) and run
`gsc auth login --client-secrets "${user_config.client_secrets}"` once (the plugin
setting points to their OAuth `client_secrets.json`; outside the plugin, pass that
path directly; the CLI talks only to Google). Without a local shell (claude.ai chat)
these skills cannot run: say so and point the user to Claude Code instead of estimating numbers.

**Auth failure a week after a working setup = the OAuth app is still in "Testing".** An
OAuth client whose consent screen is External with publishing status "Testing" gets
refresh tokens that expire after 7 days; every later call fails with `invalid_grant`
("Error refreshing OAuth token"). Fix: Google Cloud Console > OAuth consent screen >
Publish app, then run `gsc auth login` again (the old token keeps the 7-day rule). Also:
Google keeps at most 100 refresh tokens per account per client and silently revokes the
oldest; a service account authenticates fine but `gsc sites list` stays empty until its
`client_email` is added as a user on the GSC property.

## Date convention

GSC data lags ~2–3 days, so treat **end date = today − 3 days**. A "last 28 days"
window is `start = today − 31`, `end = today − 3` (both `YYYY-MM-DD`). Compute dates
from the current date before calling the CLI.

**The exact last complete day** (added 195, 2026-11-04, SEO Myaso CC 4.5/4.6/4.8; field
documented in Google's searchanalytics.query reference). With `--data-state all -d date`, the
API returns `metadata.firstIncompleteDate`, and `gsc query` prints it on stderr as
`firstIncompleteDate: YYYY-MM-DD` (stdout stays the JSON rows). The last complete day is the
day before it; use that as the end date when it is later than today - 3 (live check
04.11.2026 on seoconsult: first incomplete 2026-11-03, so the last complete day was
today - 2). Without the field, keep today - 3.

**GSC days are Pacific Time** (added 2026-11-09; Search Analytics API reference: start and
end dates are "in PT time (UTC - 7:00/8:00)", checked 09.11.2026; the Search Console help
says the same for the reports). A GSC day therefore runs 10:00 to 10:00 the next day in
Bulgaria and 09:00 to 09:00 in Slovakia, while GA4 counts midnight to midnight in the
property's time zone and server logs use the server's clock. For one to three weeks around
the clock changes (the US moves on the second Sunday of March and the first Sunday of
November, the EU on the last Sundays of March and October) the gap is one hour shorter.
Consequences:
- A day-by-day join of GSC with GA4 or with access logs does not line up: about 40% of each
  GSC day lands in the next local day. Compare weekly or longer windows, or shift one side,
  and say which.
- A change made before 10:00 Bulgarian time (09:00 Slovak) falls into the PREVIOUS GSC
  day. Convert the deploy or incident time to PT before marking it on a GSC chart.
- A one-day spike or drop that GA4 shows on the next day is usually the shift, not a
  tracking fault.

**Day-row hygiene before any average or median:**
- A day row with `impressions: 0` carries `position: 0` (8 of 10 such rows in a saved
  seoconsult-it-com series). Drop it before averaging position; a 0 is not "position 0".
- Days with no data are usually omitted by the API (Google: "any days without data are
  omitted"), so both shapes occur. Fill missing days as zero for clicks and impressions,
  with no position and no CTR (0 of 0 is not 0%; plot it as a gap), before a weekly sum or a
  day count.
- A series whose last row ends more than 5 days before the last complete day is a broken
  export or a dead property, not a traffic fall: say so instead of comparing it.

## Command reference

### Global options (before the subcommand)
- `--profile, -p NAME` — auth profile (default `$GSC_PROFILE`, else auto-detect by
  site URL, else `default`).
- `--format, -f {table|json|csv}` — always use `json` from skills.
- `--verbose, -v` — verbose errors.

### `gsc sites`
- `gsc --format json sites list` → `[{site_url, permission_level, platform, handle}, ...]`
- `gsc --format json sites get <SITE_URL>` → `{site_url, permission_level, platform, handle}`
- **Platform properties** (added 2026-12-09; Search Central blog 09.12.2026, checked live on our
  YouTube and X profiles): verified Instagram, TikTok, X and YouTube profiles come back as
  `sc-creator-profile:...` with `platform` and `handle` (both empty for websites). Pass that
  string as SITE_URL to `gsc query` like any property: Search, Discover, News and
  `--scope generativeAi` work, with data from the day the profile was verified. The API cannot
  add or delete them.

### `gsc query <SITE_URL>`
Search Analytics. Options:
- `--start-date YYYY-MM-DD` (required), `--end-date YYYY-MM-DD` (required)
- `--dimensions, -d` - comma list: `query,page,country,device,date,hour,searchAppearance,brandedClassification`
- `--search-type` - `web|image|video|news|discover|googleNews|webMultimodal`
- `--scope overall|generativeAi` (added 2026-12-09) - `generativeAi` = AI Overviews and AI Mode
  (or Discover AI) only; see "AI features in the API" under `gsc genai`.
- `--filter 'DIM OP EXPR'` — repeatable, AND-combined (e.g. `'query contains shoes'`,
  `'page equals https://x/p'`). Operators: `equals`, `notEquals`, `contains`,
  `notContains`, `includingRegex`, `excludingRegex`.
- `--aggregation auto|byPage|byProperty`
- `--row-limit N` (default 1000, max 25000), `--start-row N` (pagination)
- `--data-state all|final` — `all` includes fresh (incomplete) data.

Each row: `{<dimensions...>, clicks, impressions, ctr, position}`. `ctr` is a string
like `"3.45%"`; `position` is a float rounded to 1 decimal (lower = better), left out when the API sends none
(Discover, Google News, `--scope generativeAi`; before 2026-12-09 the CLI printed 0.0 there). JSON output
(since 2026-11-26) also carries `ctr_value`, the API's own fraction (`0.0345`), and, with
`-d page`, `page_decoded`, the page URL without percent-encoding. Use those instead of
parsing the string or decoding by hand.

**`--search-type` defaults to `web`, which excludes Discover.** Discover is a
separate surface with its own totals, so a site that gets meaningful Discover
traffic has a chunk of its performance invisible in every default query. Before
concluding anything about a period-over-period change on a content or news-ish
site, run the same window with `--search-type discover` and see whether the
movement is there instead. Two things make it easy to misread:

- **Discover has no queries.** It is not query-triggered, so `-d query` returns
  nothing useful; use `-d page` and `-d date`.
- **Discover traffic is spiky by nature.** Individual articles get picked up,
  spike for a few days and stop. A drop after a spike is the normal shape, not a
  regression - which means a "traffic collapse" that is entirely a Discover spike
  ending needs a different answer than a Search decline.

Same applies to `news`/`googleNews` on publisher properties.

**Reading a Discover series** (added 2026-10-19, from MOAB's google-discover-audit v2.5,
kept locally; their conventions, not Google rules
unless marked):
- **Never cut spikes.** A few days can carry half the period, and that is the surface, not an
  anomaly. Report the period total next to the median day, the top-10 days with their share,
  and fixed day buckets (0 / 1-99 / 100-999 / 1,000-9,999 / 10,000+). No "typical day without
  peaks" metric. Exclude a date only for a GSC reporting anomaly, and show both versions.
- **Compare the same calendar months** (summer vs summer), total and median side by side; a
  period in which the site was not yet in the feed stays out of the comparison.
- **No report is not zero.** Google shows the Discover report only above a minimum impression
  threshold, and single rows can be hidden too, so page rows do not sum to the property total;
  take shares from a `-d date` totals query.
- **Zero-fill before analysing.** The API omits days with no impressions; treat a missing date
  as zero only for Discover and say so, or a full outage reads as "no data".
- **Off-feed episode** (MOAB default): 7+ consecutive days below 10% of the median of the 28
  days before the start (baseline fixed at the start, ignored if it is under 20 clicks a day);
  the return is the first of 3 days in a row at 50% of baseline or more. Run the same rule on
  the web series: an episode on both surfaces at once and one on Discover alone are different
  findings.
- **Reading the two surfaces** (added 2026-12-08). Sources: Google's Discover page (updated
  01.12.2026, checked 08.12.2026) says Discover uses "many of the same signals and systems used
  by Search to determine what is helpful, people-first content", that Search updates can move
  Discover traffic, and that Discover traffic can change for reasons "unrelated to the quality
  or publishing frequency" of the content; Search Central Live Zurich slides via Search Engine
  Roundtable: "Minimal alignment to Search ranking" (09.12.2025, SER 40575) and "Discover
  aligned to Search signals that precisely target AI slop" (04.12.2026, SER 42689). So rankings
  are separate, quality and slop signals are shared. After the technical gate (indexing,
  robots, canonical): an episode on both surfaces at once - check the shared causes first:
  Manual actions, scaled or AI-generated content, and the official windows of core and spam
  updates (for example the December 2026 spam update, from 08.12.2026). An episode on Discover
  alone - check Discover's own causes first: interest drift, content-type changes, images and
  clickbait, freshness; do not read it as a quality verdict. This orders the hypotheses; the
  cause still needs the level method in `seo-pipeline` (`references/08-diagnostics.md`).
- **Feb 2026 Discover core update** (5-27.02.2026; locally relevant sites, less clickbait,
  topic-level expertise) was released for English-language users in the US only. As of
  19.10.2026 (rechecked 08.12.2026) the Search status history shows no expansion, so do not cite it for BG/SK sites
  without a newer announcement (developers.google.com/search/blog/2026/02/discover-core-update).

**Impressions logging error, 13.05.2025-27.04.2026** (verified 19.10.2026 on Google's "Data
anomalies in Search Console" page): clicks were not affected, but impressions, CTR and
average position were logged wrongly for the whole window, and the fix shows as a drop in
impressions. Any comparison whose two periods straddle that window (YoY,
pre/post core baselines, "impressions fell, CTR rose") compares broken numbers with clean ones:
compare clicks, and flag impressions/CTR/position as not comparable.

**Bot click spikes, 31.10-02.11.2026** (added 2026-11-07; Marie Haynes, Search Engine Journal
"November Click Spikes In Google Search Console Are Bot Traffic", read at source; Search Engine
Roundtable 42448; Google has not commented and a logging bug is not ruled out). Signature: clicks
jump 2-6.5x for one to three days while impressions and positions stay flat; almost all of it
on desktop with mobile flat; pages at positions 11-55 suddenly get 45-100% CTR; queries log 1
click / 1 impression, often as clusters of reworded variants of one question; sometimes the
whole jump comes from one country. Before any report or comparison that covers those days:
1. `-d date,device --data-state all`, compared with the same weekdays of the previous 2-3
   weeks (the wave started on a Monday, so a weekday effect looks like a spike against a week
   that includes a weekend): a desktop-only jump with flat mobile is the first sign.
2. `-d country`: a country with a sudden CTR far above the site's norm. Check its history
   first; a country that has always behaved that way is a separate question, not this wave.
3. `-d page`: pages with position > 10, clicks >= 3 and CTR >= 20%, against the same test on
   the week before. Use `ctr_value` from the JSON output (`ctr` is a text percentage).
4. GA4 organic landing-page sessions for the same pages and days: GSC clicks up with sessions
   flat means the clicks are not people. GSC days are Pacific Time, so compare the spike
   days together with the next local day (see Date convention).
If it fits: annotate the dates, exclude the affected page or country with a top-bar filter, or
show the mobile trend as the clean line; never report it as growth or use it as a baseline.

**Web: multimodal - in the API since 16.11.2026** (added 2026-09-24, corrected 2026-11-17;
Google Search Central blog "web-multimodal-in-sc" 24.09.2026 and "New filtering and reporting
capabilities in the Search Analytics API" 16.11.2026). Search type -> Web splits into
**Text-based** and **Multimodal** (the query is an image: Lens, Circle to Search, image upload,
Chrome "Search this image"). Also shown in the Generative AI features report.
**API `web` = UI "Web (text)" and EXCLUDES multimodal** (verified on a Bulgarian e-commerce property,
2026-06-22..09-21: API 14,108 clicks / 468,429 impr = UI Web (text) to the unit; UI
Web (multimodal) = 60 / 1,219 on top). Consequences:
- **Get it with `--search-type webMultimodal`.** Verified 17.11.2026 on a car-dealer site:
  01.10-14.11 = 142 clicks / 2,716 impr, position 1.8; history goes back to at least
  2026-06-22 (earlier dates return 0). Total Web visibility = `web` + `webMultimodal`, two
  calls; every analysis that reads only `web` still misses camera traffic.
- **No queries and no brand split.** `webMultimodal` grouped by `query` or by
  `brandedClassification` returns HTTP 400 ("Request for WEB_MULTIMODAL cannot be grouped
  by query"). Use `page`, `country`, `device`, `date`. It does not touch the
  query-anonymization gap (that gap is computed inside text-based `web`).
- **UI export path:** `gsc multimodal` (below) stays for exports already on disk; new
  reports use the API.
- **Google's "one in five" is not a site share** (added 2026-12-09; Liz Reid, Google blog
  "How search habits changed on Google in 2026", 09.12.2026, read the same day). Google says
  one in five queries worldwide were voice, image or document searches, queries combining
  modalities nearly tripled in 2026, and Lens passed 50 billion queries a month. That is a
  share of Google's queries, global, with no base and no market split, not a share of a
  site's impressions: on our 17 properties (UI export, 2026-06-22..09-21) Web multimodal was
  at most 0.4% of impressions. GSC has no type or filter for voice or document searches, so
  those parts cannot be measured per site. Never put the figure into a report or an offer as
  the client's potential; quote the property's own `webMultimodal` share for the same window.

**Brand / non-brand split: `brandedClassification`** (added 2026-11-17; Google Search Central
blog 20.11.2025 "Introducing the branded queries filter" and 16.11.2026 API update; API
reference last updated 2026-11-16; checked live 17.11.2026). Google's own AI classification:
the brand name in all languages, typos, and queries for a unique product or service of the site
without the brand name. Values `BRANDED` / `NON_BRANDED`; group with `-d brandedClassification`
or filter with `--filter 'brandedClassification equals BRANDED'` (only `equals` works). Grouping
by `query` together with that filter works and lists the queries in one class.
- **Prefer it to a regex where it exists:** the two classes sum to the property total to the
  unit (a car-dealer site, 01.10-14.11: 9,931 + 33,762 = 43,693 clicks), so it covers anonymized
  queries, which no `query includingRegex` filter can see.
- **Data starts 2026-02-21.** Earlier dates return no rows, so a year-over-year brand split
  is possible only from 02.2027.
- **Eligibility:** top-level properties only (a Domain property or a URL-prefix property at the
  root: two of our root URL-prefix properties return data), not path or
  subdomain properties, and only with enough query volume. A property that is not eligible
  gets empty rows, not an error; `gsc query` then prints a note on stderr. Fall back to the
  regex method (`gsc-analyze`).
- **Never with a `query` filter.** Google returns HTTP 400 ("Branded classification cannot
  be combined with a query filter"); `gsc query` stops before the call. For one term, group
  by `query` under the class filter and pick the rows locally, or use the regex method.
- **Google's brand is not our word list.** For a dealer or importer Google counts the
  manufacturer as the site's brand (a car-dealer site: `dongfeng` 2,316 clicks BRANDED, while
  `dongfeng българия цени` and model names are NON_BRANDED). Numbers from Trackian brand
  lists or our regex are a different definition: name the definition next to each figure
  and never subtract one from the other (`gsc-compare`, "Same definition on both sides").
- **The class of a query can change.** On a car-dealer site `forthing` was only NON_BRANDED
  until 22.10.2026; from 23.10 it appears in both classes on the same dates (283 clicks
  BRANDED, 332 NON_BRANDED over 01.10-14.11). Google says some queries may be misidentified
  and offers no way to correct them. Before reading a period change as brand growth or a
  non-brand loss, list the top queries of each class for both periods and look for queries
  that moved between classes. The split has no effect on ranking (Google).

**Non-ASCII page URLs come back percent-encoded.** `-d page` returns Cyrillic (and
any non-ASCII) paths as `/%D0%B2%D1%81...`, while sitemaps, CMS exports and GSC UI
exports give the readable form. JSON rows carry `page_decoded` for the GSC side
(since 2026-11-26); the other list still needs `urllib.parse.unquote()`. Always unquote BOTH sides before
joining page rows with any other URL list - otherwise those pages silently join as
0 clicks/0 impressions and look dead (a real pruning error seen in 09.2026). The
reverse trap: do not `quote()` a key that is already encoded when fetching it live
(double encoding returns a false 404).

**Ghost page rows: model-written variants of real URLs** (added 2026-11-10, Honey, SEO Fight
Club "Honey Covered Ghost URLs", 20+ agency sites; checked the same day on 16 of our
properties). `-d page` can return URLs the site never had: a real slug with a letter dropped
or swapped, a word swapped or translated (Slovak "medzi" became "between" and "entre"), a
foreign-script letter inside a Cyrillic slug, a dropped hyphen, a trailing backtick, an
invented tag page. Fingerprint: 0 clicks, 1-2 impressions, position 1.0, no history before or
after. Live they return 404 or a CMS 301 to the real page; on a CMS that resolves pages by ID
(`~85` on one of our sites, `/news/.../350` on another) they return 200 with no canonical in the served
HTML (a GTM-injected one shows only after rendering, so check both). Where a
query is attached it is an ordinary short one ("injekcie na chudnutie", "does hyatt regency
have free breakfast"), so the likeliest source is a link written by an AI Overview; Google has
not confirmed it. On our properties there was a trickle of about one a day before, a burst from
01.09 to 23.09.2026 (site A up to 18 a day; first and second half of September: site A
90 and 72, site B 137 and 176, site C 17 and 39, site D 10 and 18, site E 7 and 9), and
the trickle again in October (7, 43, 2, 2 and 1 in 01-15.10). Rules:
- Before any list built from page rows (new pages, pages at position 1, "in GSC but not in the
  sitemap", the page count in a client report), drop rows with 0 clicks, 2 or fewer
  impressions and no match in the site's own URL list (sitemap or CMS export, unquoted, slash
  and host normalized), and report how many were dropped. A window that includes September
  2026 needs this most. `gsc-cannibalization` is safe: its 10-impression floor excludes them.
- Detection: a candidate with difflib similarity of 0.85 or more to a real URL is a ghost;
  open a sample live (404 or 301) before quoting a count.
- No 301 and no new page for a ghost by default. Act only when a variant gets clicks, more than
  a couple of impressions, or real visits in the logs (`ai-traffic-logs`, hallucinated_404).
  A 200 on any slug variant with no canonical is a site problem (canonical to the real slug),
  whatever produced the variant.

**An empty or zero result is a failed probe until proven otherwise** (added 2026-09-25,
Claude Code Club (2026, Duncan Rogoff); the checks are this stack's own quirks). The API
answers a wrong question with `[]` or zeros, not an error. Before reporting "no data",
"0 clicks" or "page not in GSC", rule out the probe and say which checks passed:
- **Property form.** `sc-domain:x.com` covers every host and protocol; a URL-prefix
  property sees only its exact protocol + host + path (trailing slash, http vs https,
  www vs apex). Match the string from `gsc sites list`, look for a wider property, and
  write `page` filter URLs in that property's form.
- **Date window.** An end date inside the ~3-day lag, or `--data-state final` on recent
  days, gives empty or partial rows (see Date convention).
- **Filter encoding and values.** GSC stores non-ASCII page URLs percent-encoded (see
  the non-ASCII rule); if a readable Cyrillic `page` filter returns nothing, retry it
  with the encoded form before calling the page dead. `country`
  takes ISO 3166-1 alpha-3 (`bgr`, not `BG`); `device` takes `DESKTOP|MOBILE|TABLET`;
  regex operators use RE2. A wrong value is not rejected, it just matches nothing.
  RE2 has no lookahead/lookbehind or backreferences, matches anywhere in the string
  unless anchored with `^...$`, and is case-sensitive unless prefixed with `(?i)`.
  For a visual builder of question/brand/length patterns, J.C. Chouinard's free
  generator (jcchouinard.com/tools/gsc-regex-generator.html) outputs RE2-safe strings.
- **Dimension and surface fit.** `-d query` on `discover` returns nothing useful; a rare
  query under `equals` can sit inside the anonymized share and never appear; `web`
  excludes multimodal (above).
- **Permission.** `permission_level: siteUnverifiedUser` sees no data; check it with
  `gsc sites get` or switch `--profile`.
- **Truncated rows on very large properties** (added 2026-12-01; Google's "Performance report
  (Search results): Dimensions and data groupings" help, read live 01.12.2026: Search Console
  "stores and shows only the most important data rows", and the most complete data is in the
  bulk export; the 2022 "deep dive" post says the row limits affect "a few very large
  websites"). A page that GA4 or the server logs show getting Google organic visits, and that
  URL Inspection shows indexed with its own canonical, can still read 0 in the UI and the API,
  even with `-d page` alone. That is a reporting gap, not an indexing problem: check the bulk
  export before saying the page has no impressions. Field case retold in 12.2026 from a private
  SEO Slack thread (unverifiable, as are the quoted Mueller advice and a vendor's "0.2% of
  clicks" estimate with no method): about 78k impressions and 1k clicks over 16 months that only
  the export showed, on a property with millions of clicks a day. On small BG/SK properties this
  is unlikely; there the cross-check is GA4 landing pages and the logs. If the export and the
  UI or API disagree, post example URLs with the export numbers in the Search Central help
  forum.

**Pull JSON, compute in code, then reason** (added 2026-09-26, Gadeev, "Промпт-инжиниринг
и работа с LLM", ch.12: a model reading a large table processes the visible part and
extrapolates silently). Every analysis skill follows this:
- Save the JSON and compute totals, impression-weighted position, group-bys, joins,
  deltas and counts with python or jq. Never do arithmetic over more than a handful of
  rows in the model's head.
- Report `rows_returned` for every pull next to its `--row-limit`. A pull whose row count
  equals the limit is truncated: paginate with `--start-row` or say the analysis covers
  only the top N rows.
- Any metric term with two reasonable readings (a "query" counted once or once per page,
  a "cannibalized" query by share OR by floor) gets one written definition before the
  numbers are computed; two runs that disagree point first to an ambiguous term.

### `gsc sitemaps <SITE_URL>`
- `list` → `[{path, last_submitted, last_downloaded, is_pending, is_sitemaps_index,
  type, warnings, errors, contents:[{type, submitted, indexed}]}, ...]`
- `get <FEEDPATH>` → one sitemap object
- `submit <FEEDPATH>` / `delete <FEEDPATH>` (need write access)

### `gsc inspect <SITE_URL> <INSPECTION_URL>` or `gsc inspect <SITE_URL> --urls-file FILE`
URL Inspection → `{inspection_result_link, verdict, coverage_state, robots_txt_state,
indexing_state, page_fetch_state, google_canonical, user_canonical, last_crawl_time,
crawled_as, sitemaps[], referring_urls[], rich_results_verdict,
rich_results:[{rich_result_type, name, issues:[{severity, message}]}]}`.
`crawled_as` is `MOBILE` / `DESKTOP`; `sitemaps` and `referring_urls` are what Google
knows, not an exhaustive list. Table and CSV join lists on one line.
- **Reading `referring_urls`** (added 2026-12-01; Google's URL Inspection help, read
  06.11.2026, and the API reference, read 10.11.2026). Google describes the referring page
  as a page it possibly used to discover the URL. It can be indirect, two or three levels
  above the page that actually links. An empty list does not mean there is none: the
  information may just not be available to the tool. Read the list as a sample of likely
  discovery pages, not as a backlink report. No cap is documented: a July 2026 pull on one
  of our own properties returned 5 URLs for one page, among them a sitemap XML and two
  random spam hosts, so a spam host in the list is normal and not a finding by itself.
  Practitioners (a Russian retelling in 12.2026 of a private SEO Slack thread, disputed in
  that same thread) say pages that point at the URL only with `rel="canonical"` or
  hreflang, and pages that carry it as plain text, show up there too; treat that as
  unconfirmed. Use the field when the question is where Google found a URL: an unknown
  variant, an indexed staging copy that canonicals to production, or a foreign
  Google-selected canonical.
- `--urls-file FILE` (one URL per line; blank lines and `#` comments ignored, duplicates
  dropped) → one row per URL: `url`, `status` (`ok` / `error` / `skipped`), the fields
  above, `error`; summary on stderr. One failing URL does not stop the batch.
- Quota (Google usage-limits page): 2,000 inspections per property per day across all
  runs and 600 per minute. The batch throttles to 600 a minute; `--max-urls N` (default
  and maximum 2,000) caps one run, and an HTTP 429 stops the run and marks the rest
  `skipped`, so rerun those the next day.
`verdict` is `PASS` / `NEUTRAL` / `FAIL`; `coverage_state` e.g. `"Submitted and
indexed"`, `"Crawled - currently not indexed"`, `"Discovered - currently not indexed"`.

### `gsc multimodal <SITE_URL> <EXPORT>`
Parses a Performance export filtered to Web -> Multimodal. `EXPORT` = the zip, its
extracted folder, or one CSV from it (use the CSV path for a localized export whose
file names differ). Columns are read by position, so BG/SK UI headers and decimal
commas work. Warns on stderr if Filters.csv does not show a multimodal search type.
- `--by page|country|device|date` (default `page`; there is no query table)
- `--compare --start-date D --end-date D` (page only) joins API `web` (= text-based)
  for the same window (URLs `unquote`d on both sides) and adds `text_clicks`,
  `text_impressions`, `text_ctr`, `mm_share_impressions` = mm / (text + mm).

Row: `{page|country|device|date, clicks, impressions, ctr, position, [compare fields]}`,
sorted by impressions (date keeps export order). Read `mm_share_impressions` as "how
much of this page's Web visibility is camera-driven"; a high share with `ctr` well
below `text_ctr` means the image wins the match but the page does not earn the click.

### `gsc genai <SITE_URL> [EXPORT]`
**AI Overviews + AI Mode** (Generative AI performance report, launched 2026-06-03):
impressions, plus clicks and CTR since 2026-12-01 (rules below); no position or queries.
**Without EXPORT it reads the API** (since 2026-12-09, `scope: generativeAi`, see "AI features
in the API" below): `--start-date` and `--end-date` required, `--search-type
web|webMultimodal|discover` (default `web`), no row cap. With EXPORT it parses a UI export as
before, which stops at 1,000 rows (stderr note when hit). Same `EXPORT` forms and `--by page|country|device|date` as `multimodal`. Zip
layout verified on a live property 2026-09-28: Pages / Countries / Devices / **Chart.csv**
(daily - not Dates.csv) / Filters.csv, each `key,Impressions` (with clicks, seen on our own property 2026-12-01:
`key,Clicks,Impressions,CTR`); the report's search-type
filter defaults to "Web (text)", so API `web` is the matching denominator. Page rows sum
ABOVE the property total (page-level counting), as in the Performance report.
- `--compare --start-date D --end-date D` (page only) joins the overall API numbers of the same
  search type by page (`web`; `webMultimodal` in API mode; Discover has no position and is
  refused) and adds
  `organic_clicks`, `organic_impressions`, `organic_position`, `band` (1-3 / 4-10 /
  11-20 / 21+), `ai_share`, `organic_share`, **`ai_lift`** = ai_share / organic_share,
  both computed inside the matched sample, and `qualified` (floors `--min-ai 100`,
  `--min-organic 1000`). AI pages with no organic web impressions are dropped (stderr).
- `--bands` (with `--compare`) outputs one row per position band: URL count, AI and
  organic impressions, their shares, band lift.

**AI features in the API** (added 2026-12-09; Search Central blog "Generative AI performance data
and platform properties in the Search Console API" and the searchanalytics.query reference, both
09.12.2026, read the same day; checked live on our own property). `gsc query --scope
generativeAi` returns clicks, impressions and CTR of AI features for `--search-type web`
(default), `webMultimodal` or `discover`; `overall`, Google's default, includes AI.
- Same numbers as the UI report: our property, 02.06-29.11.2026, API 282 clicks / 20,467
  impressions, equal to the export of 01.12.2026 to the unit (overall for the same days: 1,050 /
  152,827). An export is no longer needed; old exports stay readable.
- Allowed: `page`, `country`, `device`, `date`, and `hour` with `--data-state hourly_all`;
  `--data-state all` works for fresh days. Refused (HTTP 400; the CLI stops before the call):
  grouping by `query`, `searchAppearance` or `brandedClassification`, a brandedClassification
  filter, and types other than web, webMultimodal and discover. No `position` in the rows.
- History from 2026-05-18, two weeks before the report's launch; our property has rows from that
  day. No rows at all means no AI impressions in the window, not an error.
- Page rows sum above the property total (20,703 against 20,467 on the same window): take totals
  from `--aggregation byProperty`. AI Overviews and AI Mode are still not split, and the blog
  announces only platform properties, not AI data, for the BigQuery bulk export.

**Clicks since 2026-12-01** (added 2026-12-01, replaces the 2026-11-29 expectations; Google
Search Central blog "search-generative-ai-insights" and Search Console help 16984139 (Search)
and 16983858 (Discover), read 01.12.2026). Clicks and CTR now sit next to impressions in the
Search generative AI report and in the Discover generative AI report, for sites globally, not
only for the UK. `gsc genai` reads them: rows get `ai_clicks`, `ai_impressions` and `ai_ctr`
(computed from clicks and impressions, not taken from the export's CTR text); an older
impressions-only export still parses without the click fields. Rules:
- AI clicks are part of the Web clicks. Google's help says the report includes data from the
  Web search type of the Performance report, so never add AI clicks or impressions on top of
  Web totals. Web minus AI is an estimate of non-AI Web clicks, valid only at the property
  total and labelled as an estimate: page rows are counted differently. Checked on our own
  property (export of 01.12.2026, 30.05-29.11.2026): on none of the 184 days did AI clicks or
  impressions exceed API `web` for the same day.
- AI Overviews and AI Mode are not split. Search dimensions are Pages, Countries, Dates and
  Devices; Discover has Pages, Countries and Dates, where Pages is the canonical URL, not the
  landing page.
- History: the API reference (09.12.2026) gives 2026-05-18 as the first day of AI data; before
  that Google stated none, and on our own property the export of 01.12.2026 had
  clicks back to 2026-06-02, the first days of the report, so the clicks were filled in for the
  whole history. Check the first day with clicks (`--by date`) on each property before
  comparing periods, and compare only from that day.
- Rollout and data volume may differ by property: a property without the column is not broken,
  and two sites are not compared until both have it.
- `googsrc=ai-uk` (Search Engine Roundtable 01.12.2026, quoting Google; not in Google's own
  posts): a URL parameter added when users in the UK click a link in AI Overviews, AI Mode or
  Discover AI. Only UK traffic carries it, so a BG or SK site sees it only from UK visitors.
  Group the parameter variants in GA4 landing pages and check them before building on it. The
  CMA Interpretative Notes (3 June 2026, read 30.11.2026) also asked for where in the AI answer
  the site is attributed; no such field was shown on 01.12.2026.
- Google's own figures (Google's The Keyword blog, "New Google Search updates for audience and AI
  insights", 01.12.2026,
  https://blog.google/products-and-platforms/products/search/discovery-updates-insights/, wording
  checked 02.12.2026; not in the Search Central post above; no method given): 50% of sites with
  daily impressions in Search AI features get a higher CTR from those features than from Search
  overall, and nearly a third of the clicks from AI features go to a site the user had not visited
  from Search in the past year. Quote them as Google's claims, never as a benchmark for a client.
- AI CTR and Web CTR have different denominators (added 2026-12-03). An AI impression is counted
  when the page is linked inside an AI answer; Web impressions also include deep positions on
  long-tail queries, which pull the Web average down. So "AI CTR is higher than Web CTR" alone
  says nothing about traffic won or lost. Report three numbers for the same days, at the property
  total: AI CTR, the AI share of Web clicks, and the CTR of Web minus AI (labelled an estimate).
  Our own property, export of 01.12.2026 against API `web`, 181 days 02.06-29.11.2026: AI 282
  clicks / 20 467 impressions = 1.38%, Web 1 050 / 152 827 = 0.69%, Web minus AI 0.58%
  (estimate); AI CTR higher in all 6 months; AI share of Web clicks 13% in June, 34% in November.
  One small property, not a benchmark.
  How to compare (added 2026-12-03; Search Engine Journal 599708, 02.12.2026, read at source): use
  the same dates and the same search type on both sides, Web (text) in the Generative AI report
  against `web` in the API (the AI report splits Web into text and multimodal); leave out
  9-11.11.2026, when a logging error lowered only AI impressions, so AI CTR on those days comes
  out too high (our 181-day window above contains them); when several sites are combined, weight
  by impressions. Google's 50% counts sites; Nati Elimelech weighted 10 sites in his Search
  Console by impressions (30 days to 28.11.2026) and got AI 2.7% against Web 7.1%, the highest AI
  CTR 3.3% against Web 0.8-25.7%, with the widest gap on sites with a high overall CTR; Kevin Indig
  saw 2.1% on one site over three months. Both can hold. A property with a low Web CTR, like ours,
  is where AI CTR comes out level or higher. Before reporting, also look for rank-tracker
  impressions (repeated queries with many impressions and no clicks) and use the branded-query
  filter as context, not as a matched comparison.
- **Read a page's AI CTR against its page type** (added 2026-12-03; Lily Ray, X 01.12.2026, read at
  source: the AI report across 30+ sites, early patterns without a method; reported by SER 02.12).
  Highest: pages that need an action on the site (giveaways and sweepstakes, often 13-21%; login,
  account and support; free tools, templates and downloads) and fresh celebrity or TV news,
  especially "where to buy" pieces (she guesses these show as Top Stories inside the AI Overview).
  Near 0%: quotes and captions, definitions and single-fact pages, specs and reference pages,
  best-of lists and comparisons, homepages. A RU repost cites a later LinkedIn version (13
  publisher sites, 3 months, pages with 100+ clicks) that adds schedules and product recalls; it
  was not read at source. Our own property, the same export (122 pages): definition pages 0 clicks
  on 134-367 AI impressions each, service pages 0.1-0.8%, the homepage 0.5%, a "when will Street
  View reach your street" page 5.6%; one guide (money from TikTok, 3.4%) does not fit the pattern.
  So a near-zero AI CTR on a definition, spec or best-of page is the norm, not a fault: compare a
  page with pages of its own type, do not promise AI clicks for those types, and check the page's
  click reason with `cvd` (step 8b) before rewriting it for AI.
- **Largest sample so far: Siege Media, 143 sites** (added 2026-12-07; "Google AI CTR Benchmarks
  [143-Site Study]", data pulled 01.12.2026, read at source 07.12.2026). Per-site medians,
  September to 29 November 2026: AI CTR 1.07% against 1.46% for Web minus AI (their non-AI CTR is
  Web minus AI, as above); median ratio 0.83x, AI ahead at 43% of sites; AI = 13.6% of Web clicks
  and 17.9% of impressions; against June-August, AI clicks +1% and Web clicks -14%, so most of the
  growth in AI share comes from Web shrinking. By industry (AI / non-AI CTR): e-commerce 1.89% /
  1.87%, real estate and travel 1.42% / 1.29%, health 1.05% / 2.61%, B2B SaaS 0.97% / 1.78%, home
  services 0.96% / 0.67%, education 0.95% / 1.54%, finance 0.93% / 0.49%. AI CTR sits near 1%
  almost everywhere; what moves the comparison is the ordinary CTR of the niche. Reading rule from
  the study: compare a page's AI CTR with the same page's non-AI CTR, and take the homepage out
  before any site-wide comparison. Brand searches give homepages a 4.18% ordinary CTR while they
  hold 10% of AI impressions, so the site-wide ratio comes out low (B2B SaaS homepages 0.06x).
  Page by page, AI was ahead on 9 of 10 page types (blog posts and guides 1.4x), even though blog
  and comparison pages have the lowest absolute AI CTR (0.86% and 0.54%) and hold 61% of AI
  impressions. Limits: clients and partners of an agency that sells GEO; only sites with 20,000+
  AI impressions since 2026-05-18 (49 of 143 are B2B SaaS), so most BG and SK properties are
  outside the sample; summer against autumn with no year-ago AI baseline (Web clicks -28% year
  over year, August-November); Siege says the report was backfilled to 2026-05-18, while our
  property had clicks from 2026-06-02 (check per property, as above). Use the medians as an
  orientation range next to the client's own numbers, never as a target. The study's 1.96x
  conversion rate is GA4 sessions from chatgpt.com, perplexity.ai and similar, not from AI
  Overviews or AI Mode, which GA4 counts as google / organic.
- **Query groups and AI impression share** (Search Console Insights, card "Generative AI
  features", Beta, rolling out over the coming weeks): groups of semantically similar queries
  for which the site appeared in AI features; individual queries are not shown. Impression share
  is the share of AI responses for a group that include at least one link to the property, shown
  only as a range (0-20% up to 80-100%) and only for groups with more than 100 impressions, so
  small BG/SK properties may show few groups or none. It is not in the export `gsc genai` reads:
  read it in the UI and record it by hand.

Row: `{page|country|device|date, [ai_clicks,] ai_impressions, [ai_ctr,] [compare
fields]}` (click fields only in exports with clicks), sorted by AI impressions. Read `ai_lift` only on `qualified: true` rows - small denominators give
absurd ratios. **Lift > 1** = the page takes more AI visibility than its organic weight:
study what it does (a directly liftable answer - how it works, limits, what next). **High
organic, lift near 0** is usually intent (navigational, brand, corporate pages where Google
shows no AI block), not a defect - do not "fix" it.
Not every corporate page is low (added 2026-11-18): in Lily Ray's case (X, 22.10.2026, one
enterprise site) the About page, a detailed company history written for people, was the
most-shown page in the Generative AI report, with 5x the homepage's AI impressions. Check a
strong About page before writing corporate pages off. The export has no queries, so it cannot
say whether a page wins on brand or on category questions. Proxy: the page's own web split,
`gsc query <SITE> -d page,brandedClassification` (or `--filter 'page equals <URL>'` with
`-d brandedClassification`), read next to its `ai_lift`. Both forms work (checked 18.11.2026
on a car-dealer site, 15.10-14.11: homepage 49,645 BRANDED vs 87,804 NON_BRANDED impressions).
This is the organic split, not the split of the AI impressions.
`organic_position` is a page average
over all its queries, so bands are coarse; there is no query-level link. AI Mode
impressions are ALSO counted inside the normal Web totals, so AI is not additive the way
multimodal is. **Crawl blocks hit AI far harder than organic:** on a Bulgarian automotive site with Googlebot
blocked 04.08-03.09.2026 - organic impressions/day -42%, AI impressions/day -93% (AI/organic
ratio 16.6% -> 2.0% -> 17.0% after the fix). Run `--by date` next to API `web` by date: a
collapsing AI/organic ratio is an early crawl-access alarm. Method: iamveru.com "Google AI visibility and organic ranking data" (one
travel site, Jun-Jul 2026, 891 URLs: AI impressions 0.35% at pos 1-3, 69.2% at 4-10,
23.5% at 11-20, 6.9% at 21+; every top-100 AI URL was in the organic top 1,000).

**AI Overview links share one position** (added 2026-11-06; Search Console Help "What are
impressions, position, and clicks?", stored 19.10.2026). An AI Overview occupies a single
position and every link in it gets that position, and a page's position for a query is its
topmost link. So a page cited in an AI Overview above its organic result reports the
overview's position for that query: average position can improve with no organic movement,
and "position up, clicks flat" may be an AI Overview citation, not a ranking gain. Check the
Generative AI report for the same page and dates before calling it a ranking change. The
impression counts when the overview loads with the link, scrolled into view or not; a link
that needs a click to show ("Show more") counts only after that click. AI Mode follows the
normal results-page position rules. The Generative AI report itself has no position, so
never quote "AI position" from it.

## History beyond 16 months: archive it yourself

(added 2026-10-01; Marco Giordano, "LLM & SEO Automation in 2026", Belgrade 09.2026.) Search
Console keeps 16 months and the API returns only that window, so year-over-year past 16 months
and any long trend is gone unless it was saved. For every retained client: either switch on the
GSC bulk export to BigQuery in the property settings (owner action, daily tables, query rows
still anonymised the same way) or run a monthly `gsc --format json query` dump per site
(`-d date,page,query`, paginated with `--row-limit 25000 --start-row`) into the client folder.
Start on day one of the contract - history cannot be backfilled later.

**Working with the export** (added 2026-11-10, Charles Meaden, MeasureFest 10.2026; mechanics and prices checked in Google's sample queries, the bulk-export help and BigQuery pricing). Position is zero-based: average = SUM(sum_position) / SUM(impressions) + 1 (`sum_top_position` in the site table); without the +1 every position reads one place too good. Anonymized queries stay in the table as a zero-length string (`query = ''`), so the anonymized share per URL or position band is one GROUP BY (his client: 83% at positions 6-10, one site, unverified). Tables are date-partitioned and billed by bytes scanned: always filter `data_date` and name only the columns you need. A typical BG/SK property costs nothing - 10 GiB storage and 1 TiB of queries a month are free (his 3-year, 617M-row dataset is 117 GB, about $2.32/month) - but a billing account is required. `ML.NGRAMS` over split queries surfaces modifier patterns in seconds.

**When the export adds rows, and what it never adds** (added 2026-11-14, Radina Ivanova / Hallam, BrightonSEO 10.2026, whose slide says the export leaves the long tail "fully exposed"; checked in Google's "A deep dive into Search Console performance data filtering and limits", 10.2022, and the bulk-export launch post, 02.2023). The API returns up to 50,000 rows per day per site per search type (25,000 per request, then `--start-row 25000`), and Google says small and medium sites already get all their data through the UI, Looker Studio or the API. On a property that never reaches 50,000 rows a day (check `rows_returned` on a one-day pull), the export adds an archive, not rows. Neither path shows anonymized queries: a query stays hidden until more than a few dozen users have searched it over two to three months. For early-demand work this matters twice: the newest long-tail queries are exactly the ones still under the threshold, and a query's first appearance can mean it crossed the threshold, not that demand started that month. Measure the property's anonymized share (`gsc-ai-mode-detect`) before calling a list of rising queries complete.

## SEO benchmarks (use consistently across skills)

- **Position bands:** 1–3 top; 4–10 first page; **11–20 striking distance** (the
  prime quick-win zone — small gains can push to page 1); 21+ deep.
- **Expected CTR by position (web):** #1 ≈ 28%, #2 ≈ 15%, #3 ≈ 11%, #4 ≈ 8%,
  #5 ≈ 6%, #6 ≈ 4.5%, #7 ≈ 3.5%, #8 ≈ 3%, #9 ≈ 2.5%, #10 ≈ 2%. CTR materially below
  the band for its position = title/meta opportunity.
  The band assumes a plain SERP. Re-base it by SERP layout before calling CTR low (DrMax,
  SEO Monstr 2027 §3.6.7; author's ranges for positions 1-3, unsourced, calibrate on own
  GSC data): brand or navigational 35-60%, plain informational or service 12-28%,
  commercial with Shopping + ads above 3-8%, under an expanded AI Overview 2-6%. Compare a
  page with same-type pages under the same features, and on large sites fix by template
  cluster (all categories, all cards), not URL by URL.
- **2026 medians for non-brand positions 1-3, by device** (added 2026-12-02; SE Ranking
  "Google Organic CTR Study 2026", 30.11.2026, read in full: Search Console data of 33,553
  sites in the US, France, Germany, Spain and the Netherlands, non-brand queries with at
  least 50 monthly impressions, median CTR per site x query x month x device, January-April
  2025 against May-August 2026, both outside the GSC logging error). Position 1 (average
  1.0-1.1): 15.9% -> 9.0%; position 2: 5.6% -> 4.0%; position 3: 4.6% -> 3.0%. Desktop:
  16.7% -> 2.1% at #1, 7.4% -> 2.4% at #2, 5.0% -> 1.8% at #3. Mobile: 15.6% -> 15.2%,
  5.2% -> 4.6%, 4.5% -> 3.6%. The 28% band above overstates a non-brand #1 several times
  over: for a non-brand forecast use the site's own recent CTR for similar queries by
  device, and without it start from 9% (about 15% mobile, about 2% desktop). Split CTR by
  device before diagnosing a drop: a desktop-only fall with clicks flat means the
  impressions changed (AI Overview citations reported at the overview's position, see "AI
  Overview links share one position", or non-human desktop impressions, a practitioner's
  hypothesis), not that traffic was lost. Limits: one vendor study, five Western markets, no
  BG or SK, and small rows (a typical #1 row had about 100 impressions a month).
- **Read CTR against the site's own history, not only the band** (added 2026-11-10, Tom Capper /
  Moz, MeasureFest 10.2026; STAT vendor data, SparkToro checked at source). In 2026 an AI
  Overview is the position-1 result on about 23% of tracked keywords (STAT: 6.9% in 01.2025,
  22.9% in 06.2026) and the first organic result sits about 700-1,000 px down, often below the
  first mobile screen; 68% of US Google searches end without a click (SparkToro, Jan-Apr 2026,
  browser panel). A page at position 1-3 with CTR well under the band is normal when the query
  shows an AI Overview: compare the same query and page month over month and the same months
  year over year before calling it a title or meta problem.
- **Quick wins:** striking-distance queries (pos 11–20) with high impressions; and
  page-1 queries (pos 4–10) with low CTR vs. the band.
- **Cannibalization:** one query served by ≥2 URLs each with meaningful impressions —
  they split authority and CTR.
- **Indexing health:** `coverage_state` containing "not indexed" on a top page is a
  priority issue. `last_crawl_time` older than ~30 days on an important page is stale.
  Caveat: the **"Crawled - currently not indexed"** bucket is frequently stale/wrong
  - a meaningful share of its URLs are actually indexed and drawing impressions. Do
  not read a rising count as deindexation; verify a sample via URL Inspection and
  track the *% actually indexed* trend (a falling % is the real alarm). The same
  staleness affects `google_canonical` mismatches and 404s on rarely-crawled pages.
  Method: `gsc-audit`.
- **Zero-click baseline (search-level, not per query)** (added 2026-09-24; iPullRank on Datos
  clickstream, 13.1 bn events, Oct 2024 - Dec 2025, read in full): **~47%** of Google searches
  end with no click, rising slowly (+2.6 pp in 15 months), and the loss comes out of **organic**
  clicks - paid share did not move. Only ~14-20% of clicks go to a site named in the query, so
  ~80%+ of clicks are discovery, i.e. winnable by ranking. Use the spread, never the average:
  countries 41% (Japan, Vietnam) to 54% (Philippines), US 49%; mobile runs 6-19 pp above desktop
  (US mobile 66%, UK 65%), the gap is widest in English-speaking markets and smallest in Asia;
  google.com zero-clicks more than the local ccTLD in the same country (new SERP features land
  on .com first). Reference-style queries lose most (Wikipedia ~31%, IMDb ~33% of would-be
  clicks absorbed) and destination-value sites least (Reddit ~14%, GitHub ~13%). Caveats before
  quoting it to a client: the panel is **94.5% desktop**, so headlines are desktop-weighted; it
  cannot attribute a lost click to AIO vs knowledge panel vs snippet; the demographic cut is one
  week and 72% male; Bulgaria and Slovakia are not in the country list. For a client, measure
  their own segment (GSC device + country split) instead of citing any national figure.

## Interpreting `position` (avoid these misreads)

- GSC position is a **search-log metric**: impression-weighted average across
  every query variant, device, location, and SERP feature where the site
  appeared. A rank-tracker number (DataForSEO live SERP, TopVisor, etc.) is a
  **synthetic probe**: one depersonalized SERP at one moment in one location.
  They routinely disagree (GSC 5 vs tracker 12) and both are correct - never
  present them as the same metric, and never "reconcile" them into one number.
- Weighted average hides bimodality: impressions at {1,1,1,7,7,7} average 4.0
  while the site never actually ranked 4. Before reporting "position ~4", check
  whether the daily/device breakdown is bimodal (feature slot vs organic slot,
  or two competing URLs).
- One bad reading is noise: a 5+ position drop in a single measurement is not a
  ranking change; treat it as real only after ~3 consecutive readings agree.
- Position without impressions is vanity: a query where a tracker shows top-10
  but GSC shows ≈0 impressions means nobody searches it that way (or the
  snippet never surfaces) - deprioritize before investing.
- Impressions without people (added 2026-11-28; Dmytro Sokhach, aicitationinsights.com
  "Poisoned SERPs: we tested 5 rank-tracking APIs", 28.11.2026, read at source; the author
  infers it from one site's 24-hour export and does not prove it). Every rank-tracker request
  is a real Google search that logs an impression for whatever ranks, and bots never click. On
  queries that SEO tools track (SEO, link building, tools and agencies) impressions can far
  exceed the human demand for the term, so CTR there measures machines. The same mechanism
  explains the impressions drop when Google removed `&num=100` in 09.2025 (`gsc-compare`).
  Before counting a low-CTR query as an opportunity, compare its impressions with its search
  volume for the same period: impressions well above the volume = tracker traffic, leave the
  query out. Per the author, trackers do not move the position of a single query, but they add
  impressions on deep long-tail queries and pull the impression-weighted site average down:
  read position per query, or filter to queries with clicks. Matters most for sites in the SEO
  niche.
- Position no longer implies clicks where AI Overviews show: zero-click rates
  are ~54-64% on AIO queries and #1 CTR is ~58% lower when an AIO shows (Ahrefs,
  04.02.2026, 300K keywords, Dec 2025 vs Dec 2023 GSC data, correlation; it was
  34.5% in the 04.2025 study; per-position drop ~-51% at #2 to ~-19% at #10), while being cited inside
  the AI answer recovers clicks. Flag AIO presence when CTR looks broken at a
  good position.

Always state the analysis window and that data is GSC-delayed (~3 days).
