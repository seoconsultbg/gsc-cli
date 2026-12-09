---
name: gsc-compare
description: Compare two time periods of Google Search Console data via the gsc CLI — gainers and losers, plus new and lost queries and pages. Use when the user asks what changed, period-over-period, or whether a change helped.
allowed-tools: Bash(gsc *)
---

# gsc-compare

Compare two equal-length windows and surface what moved. See `gsc-core` for the date
convention and benchmarks.

## Setup

Default to two adjacent 28-day windows ending at `today − 3`:

- **Current:** `CUR_END = today − 3`, `CUR_START = today − 31`.
- **Previous:** `PREV_END = today − 32`, `PREV_START = today − 60`.

Honour any explicit dates the user gives; keep both windows the same length.

**When a confirmed Google update falls inside the last 60 days, do not use the adjacent
default** (DrMax, SEO Monstr 2027 §1.3.3, consistent with Google's advice to wait a full
week after a core update completes; check the live doc). Take T_start and T_end from
status.search.google.com. Exclude the rollout itself from both windows. First read: the
7 full days that begin 7 days after T_end against the 7 full days just before T_start,
both Monday-Sunday (or otherwise weekday-aligned). Second read about a month later: 28
clean days after stabilisation against the 28 days before T_start. On low-volume BG
properties the 7-day read is too noisy: go straight to 28 vs 28. Then run the
08-diagnostics before / during / after levels with the 3-day sensitivity for the step
itself.

**Check both windows against every other rollout** (added 2026-11-29, NaZakhid 28
conference, Dmytro Bondar: updates now come roughly monthly; checked on the dashboard
29.11.2026). Before trusting either window, list every Ranking incident on
status.search.google.com for the span: core, spam, Discover and any other named update.
The history page shows the start date and the duration, not the end date: end = start +
duration. Neither window may touch another rollout. From January to November 2026 there
were 8 of them, so a collision is the normal case: the 28 days before the March 2026 core
update (start 27.03) contain the March 2026 spam update (24-25.03), and the February 2026
Discover update ran until about 26.02. This applies to the default adjacent windows too:
if any rollout falls inside them, say so next to the result. When a window collides:

- Shorten both windows to the clean span, equal length and weekday-aligned.
- If the clean span is under 7 full days, do not attribute: report the windows as mixed
  and name the updates inside them.
- An update announced in advance but not started yet (the December 2026 core update was
  announced on 24.11.2026 without a date): recheck the dashboard on the day you run the
  comparison; the after window ends the day before it starts.
  The same announcement names personalized results for users who have personalization
  turned on (added 2026-11-29). GSC counts the impressions those users saw; a logged-out
  rank tracker (DataForSEO, Trackian) never sees them, so a wider gap between the GSC
  position and the tracker position after the rollout is expected, not a tracking fault.
  Compare each source with itself across the two windows, never one with the other.

Write the exact windows and the excluded updates in the report.

## Workflow

Run each query for both windows (current and previous).

1. Queries, current and previous. Pull the **full** row set of each window: page with
   `--row-limit 25000 --start-row 0`, then `--start-row 25000, 50000, ...` until a page
   comes back shorter than the limit.

   ```bash
   gsc --format json query "<SITE_URL>" --start-date <CUR_START> --end-date <CUR_END> \
       --dimensions query --row-limit 25000 --start-row 0
   gsc --format json query "<SITE_URL>" --start-date <PREV_START> --end-date <PREV_END> \
       --dimensions query --row-limit 25000 --start-row 0
   ```

2. Pages, current and previous (same pattern with `--dimensions page`).

**New / Lost need the full set on both sides.** With a capped pull, a query at row 1001
last period and row 950 now shows up as "New" although nothing changed in search: the
bucket reports where the cutoff fell. If you cap anyway (a quick look), rename the
buckets to "entered / left the top N" and state N, and report `rows_returned` per window
next to the limit. A window whose `rows_returned` equals the limit is truncated.

## Analysis

Join current vs. previous on the dimension key:

- **Gainers / losers:** largest absolute and percent change in clicks (and
  impressions). Note position deltas (negative = improved).
- **New:** keys present now, absent before. For pages, drop ghost page rows first (see
  `gsc-core`, graft 2026-11-10): in a window that includes September 2026, dozens of
  model-written URL variants with 0 clicks, 1-2 impressions and position 1.0 show up as new
  pages. Say how many were dropped.
- **Lost:** keys present before, absent now (or dropped to ~0 clicks).
  For lost *pages* that had real traffic before (~10+ clicks in the earlier
  window, ~0 now), run `gsc inspect` on the top five and read the cause from the
  coverage state: not indexed / excluded -> indexing problem (`gsc-audit`);
  "submitted and indexed" but no clicks -> the traffic moved (another URL took the
  queries, a redirect, or cannibalization - check `gsc-cannibalization`). Before
  calling a page dead, rule out the URL-encoding mismatch (percent-encoded vs
  decoded Cyrillic URLs report as two pages) and a stale coverage bucket.
  **That coverage state is today's state, not the cause** (added 194, SEO Myaso CC 4.7):
  "not indexed now" or "redirects now" explains the earlier drop only if a witness from
  before the drop shows the same thing - a `seo-drift` baseline, the last Wayback snapshot
  of the same URL spelling before the start (no older than 30 days), or a line in the
  change register. Without a witness, write "current state, cause not established". See
  `recover-content` Layer 1b.

Do this for both queries and pages.

**Split a change into its drivers before naming a cause** (added 2026-11-10, Arpan Bumb /
Wise, MeasureFest 10.2026; formula checked in his public sheet: 73 = 60 traffic + 10
conversion + 3 interaction):

- Δclicks = ΔImpr x CTR_prev + Impr_prev x ΔCTR + ΔImpr x ΔCTR; the same for leads with
  sessions and CVR from GA4 on the same segment. Show the interaction row; do not fold it
  into either factor.
- Segments (device, country, page type, brand / non-brand): contribution = segment Δ /
  total Δ. Rank by contribution, never by percent: -1% on a big segment can outweigh -50%
  on a small one. Dig only into segments carrying about 10% or more of the change.
  For brand / non-brand use Google's `brandedClassification` (`gsc-core`) when both periods
  start on or after 2026-02-21 (added 2026-11-17). Before reading the brand delta as demand,
  list the top queries of each class in both periods: a query can move between classes
  (`forthing` on a car-dealer site, 23.10.2026), and that move is not a change in demand.
- Query length, when Google says an update targets longer queries (added 2026-11-29; the
  December 2026 core update announcement names "longer and more complex questions";
  prompted by an Olivier de Segonzac post whose Google code names have no public source).
  Split by word count (on spaces) into 1-2 / 3-5 / 6+ and rank the groups by contribution
  like any other segment. Two checks first: (1) strip AI Mode conversation residue
  (`gsc-ai-mode-detect`) before bucketing, because it lands almost entirely in 6+ and
  inflates it; (2) GSC hides rare queries and long queries are the rarest, so 6+ is
  undercounted: read its share of the visible rows, and write the hidden share (property
  total minus the sum of query rows, as in `gsc-ai-mode-detect`) for each window next to
  it. A rise in the hidden share can look like a loss in 6+.
  Google's own figures (added 2026-12-09; Liz Reid, Google blog 09.12.2026, read the same
  day): across all of Search, queries with more than 15 words have tripled (no period
  given), AI Mode queries are on average three times longer than classic ones, follow-ups
  per initial AI Mode query more than doubled since January, and in the last quarter
  queries grew at their fastest year-on-year rate in five years. All global, with no base
  and no market split. So split 6+ into 6-15 and 16+ to set the property's long tail next
  to Google's figure, and route a year-on-year rise in 6+ at a stable position to demand
  (next bullet), not to our work, unless a dated change on the site explains the step.
  Never quote Google's "tripled" as the client's number; measure it on the property.
- Then route by driver: impressions at a stable position = demand (check YoY, outside our
  control); position = ranking; CTR at a stable position = SERP layout (shape table
  below); CVR = traffic mix first (`seo-google` ga4-config-sanity 9a), then the site.

**Read the shape of a loser before naming the cause** (added 2026-09-11, after
M. Diggity's GSC decay agent; his two markers, extended):

| Shape | Read it as | Route |
|---|---|---|
| Clicks down 20%+ AND position worse | ranking loss | `recover-content` triage (Level 0 first when many pages move together) |
| Impressions flat or up, clicks down, position flat | a SERP feature / AI Overview absorbed the clicks, or a competitor won the snippet | live SERP check on the query (`dataforseo-research serp`); `ai-visibility-tracking` Step 6 - not a title rewrite |
| Impressions down, position flat | demand fell (check YoY / seasonality) or the query set narrowed | `recover-content` Level 0, Layers 1-2 |
| Impressions down sharply on page-1 queries, position flat, clicks flat or up and CTR up several times over, mostly in one device and one country | demand fell, or the lost showings were never people. A page-1 result counts as an impression whether or not it is scrolled into view (Search Console Help "What are impressions, position, and clicks?"), so a SERP layout change such as an AI Overview replacing People Also Ask does not remove it, and people at an unchanged position do not multiply CTR. One unverified case (added 2026-12-03; a thread in The SEO Community Slack of 05.11.2026, retold in a Russian Telegram post: one page lost 90% of its impressions, about 2 million in 28 days, on US desktop while positions held and clicks rose) blamed scrapers of short head queries that stopped being counted once Google's anti-scraping (poisoned SERPs, from 13.09.2026) hit them. Not proven: Google has never confirmed that bot loads count as impressions; data vendors re-request a poisoned SERP until it is clean, and one pull a day is 28 impressions in 28 days, so millions need a very large scraper population; SE Ranking found one-word queries never poisoned. Google's Data anomalies page lists no logging issue in the Search Performance report for September-October 2026 (read 2026-12-03) | split by device and country first; for the head queries compare Google Trends in that country and the same window a year earlier; check GA4 organic sessions on the landing page; run the same window on two or three other properties before calling it a pattern. If demand and sessions hold, report clicks and sessions and treat the lost impressions as a measurement change, not a loss |
| Impressions down sharply, clicks flat, average position and CTR improve | the lost impressions were deep ones (page 2+) that never produced clicks: a long tail that dropped out, or impressions that came from scrapers and rank trackers (the drop when Google removed `&num=100` in 09.2025 had exactly this shape). Average position improves mechanically, it is not a ranking gain | split queries by position bucket (1-10 / 11-20 / 21+) for both periods: if the loss sits in 21+ and page-1 clicks hold, report it as a measurement change, not a loss |
| Impressions up sharply, mostly on mobile, clicks flat, average position worse | deep impressions added by scrapers and rank trackers, not a ranking loss (added 2026-12-03: 365i saw it on 26.11.2026 across 20 sites, mobile only, top-10 impressions flat while positions 21-50 nearly doubled; Marie Haynes, SEJ, saw it from 28.11 and stronger on 29.11: mobile impressions at positions 25-50+ from about 40 countries such as Brazil, Argentina, Pakistan, Vietnam and India, with almost no clicks, gone when filtered to the US; Google has not explained it and no end date is known). The mirror of the `&num=100` row above: average position is weighted by impressions, so extra showings at position 40 pull it down while every page-1 result holds. November 2026 monthly reports and the default adjacent windows contain these days; the first read after the November 2026 core update (it starts 7 days after T_end, 24.11) does not | split by device, filter to the target country and split impressions by position bucket (1-10 / 11-20 / 21-50 / 51+) for both periods: if clicks hold, the target-country position holds, the 1-10 bucket holds and the growth sits in 21+ on mobile, report the target-country position and one line on the anomaly, not a loss |
| Clicks split between two URLs on one query | cannibalization | `gsc-cannibalization` |

For decay detection (as opposed to "what changed after X") compare two 90-day
windows instead of 28-day ones - weekly noise and single-feature flips wash out,
and the 15-25% decay thresholds in `recover-content` are defined on 90d.

**Same-domain pairs when the question is "what did this update reward"** (added
2026-09-22, after a published placebo-controlled update-analysis method,
Charles_SEO on X, Aug 2026 spam update - the method is borrowed, that study's
own factor findings are one dataset at C-class confidence and are NOT carried
over here):

When the user asks what an algorithm update rewarded or punished at page level,
do not read it off a site-wide aggregate and do not compare against competitors.
Pair two pages **on the same site** that serve an overlapping query cluster and
moved in opposite directions in the same window - one dropped, the other held or
gained. Every domain-level factor (authority, trust, backlink profile, brand,
hosting, technical stack, site-wide templates) is held constant by construction,
so whatever remains in the delta is page-level by definition. Build the pairs
from the `--dimensions query,page` pull, grouped by query.

Two limits, both mandatory to state when reporting from such a pair:

- **The design is blind to everything domain-level.** Domain factors are constant
  *by construction*, so this comparison can never say anything about authority,
  trust or site-wide signals. "Authority did not matter here" read out of a
  same-domain pair is an artifact of the pairing, not a finding - never report it
  as one.
- **It selects on the outcome.** You chose the pair *because* the pages moved, so
  the result describes what correlates with the move; it does not establish
  cause. For causal claims about an edit, route to `signalforge` (pre-registered
  measurement contract), not here.

Before attributing a same-domain pair to the update at all, rule out
`gsc-cannibalization`: two pages of one site splitting one query may simply be
competing with each other.

**From pairs to cohorts: winners vs losers inside one template** (DrMax §1.6.2; the
20/20 and 30% figures are the author's working sizes). When a template rather than a
page moved, take about 20 URLs of that template that held the top 3 and about 20 that
fell below position 20 in the same windows. Join per URL: GSC deltas, HTTP status, meta
robots / X-Robots-Tag, declared vs Google-selected canonical, click depth, inbound
internal links, title, H1, main-text length, template ID (Screaming Frog with the GSC
API connector). Ask the model for an observation map, not a diagnosis: shared traits of
the losers, 3-5 ranked hypotheses with example URLs, and the data still missing. Sort
findings into five buckets: technical bug, template defect, weak intent match, missing
trust signals, broken internal linking. Discard anything resting on one URL, and open
3-5 best and 3-5 worst pages in the browser and in URL Inspection before any ticket.
Same blind spot as pairs: domain-level factors are constant by construction.

**Turbulence window.** When the compared windows straddle a known site change
(relaunch, major content update, migration), flag deltas from the first ~2
weeks after the change as provisional: fresh and updated pages go through a
volatile test period (position rotation / explore-style click sampling), and
GSC average position over those days mixes rotating intraday states. Prefer
re-running the comparison with the turbulence window excluded or shifted
before declaring the change won or lost; add `--dimensions date` granularity
to see whether a delta is a trend or a few noisy days.

**Position is stochastic - compare medians, not points** (added 2026-09-22, from
the "SEO с AI-агентами" intensive, Alexey Chekushin, day 3: his corrections to an
LLM's own first-pass plan for this exact task):

- **Never compare position on date A against position on date B.** Positions rotate
  even with nothing changed. Take the **median over each window** (7-14 days is enough
  for the shock-detection mode below; keep 90d for decay).
- **Compute the deltas with a script, not in the model's head.** Arithmetic over
  hundreds of rows is where silent errors enter. Same rule as `gsc-core`: pull JSON,
  compute, then reason.
- **Two modes.** *Date known* - compare the windows either side of it. *Date unknown* -
  find the **shock day**: the day the core-wide median moved sharply. Then check what
  happened after: if it came back within the tuning days it was turbulence, not an
  update.
- **Classify per query with thresholds, not with ±1.** Buckets: grew / fell / stable /
  new (appeared in the top) / lost. The thresholds are **not symmetric across the
  range** - a 3 → 7 move matters more than 2 → 8 - and **low-frequency queries are
  noisier than high-frequency ones**, so a band that reads as movement on a head term
  is noise on a tail term. Aggregate to top-3 / top-10 / top-30 counts plus
  frequency-weighted visibility; do not report "N queries moved" without weighting.
- **Same definition on both sides** (added 2026-11-09; NewProLab "Realtime Analytics-1",
  lesson 8: a changed metric gets a new name and a parallel run). When a KPI's definition
  changes between the periods (a new brand filter or brand word list, a switch from a regex brand list to Google's `brandedClassification`, GA4 "ChatGPT sessions"
  moving from a sessionSource match to utm_source, a new channel grouping, an added property
  or a domain move), the delta mixes the change in the world with the change in the ruler.
  Do not swap the definition silently: give the new one its own name, compute both for at
  least one full period where the data allows, mark the switch date in the report, and
  compare only like with like. If old months cannot be rebuilt under the new definition,
  write "not comparable" or "no data" for them, never 0. Platform-side changes count too
  (the logging and methodology notes in `gsc-core`).

**What moves together: the pattern read** (same source; the corrections matter more
than the list, because a model asked to do this will produce the naive version):

| Pattern | The naive version an LLM will give you | What actually identifies it |
|---|---|---|
| Host-level | "many query types moved one way" | a **uniform** move across the whole host, with **no segment** carrying it. If one segment explains most of it, it is not host-level |
| Section-level | "one folder / one page template" | also, and often, **one word** in the query - the cut can be lexical rather than structural, so test segments by query token as well as by URL path |
| Cannibalization / URL swap | "pages swapped, so the site dropped" | a swap of which URL answers **need not lower positions at all**. Confirm the drop separately before attributing it (`gsc-cannibalization`) |
| Frequency band | "high-frequency loosened" | see the threshold rule above - tail volatility is the base rate, not a finding |
| Commercial vs informational | "detect commerciality from the words in the query" | word-spotting does not determine commerciality. Use a **stored, measured** commerciality score if you have one, and check whether the **SERP's own intent changed** (the result-type mix on that query) - the site may not have moved at all while the query did |

A model with no skill behind it produces junior-level work on this task
specifically - it reasons from publicly available patterns rather than from what
you have already observed on this site. Write the checklist it must walk (indexation,
links, competitors, intent shift, own edits) into the skill; do not expect it from
the weights.

## Brand PPC pause test (does paid brand search add clicks, or just buy organic ones?)

(added 2026-09-24. Method prompted by a practitioner claim - Ramon Eijkemans, a finance client, "99% of
brand traffic moved to organic" via geo-randomised pausing of brand ads; the case itself is not published,
treat the 99% as one anecdote. Context: iPullRank/Datos 2026 found brand clicks are ~1.3x more likely to be
paid than non-brand, i.e. defensive bidding is common and often unmeasured.)

Do not switch brand campaigns off nationally and compare months - seasonality and brand demand swamp the
signal. Run a geo holdout:
1. **Split regions, not time.** Assign matched regions (similar brand search volume) to test (brand ads
   paused) and control (ads on); randomise the assignment. Alternating on/off by region on a schedule works
   too, but balance it across weekdays or day-of-week effects masquerade as the result.
2. **Measure total brand clicks and conversions, paid + organic, per region.** GSC has no sub-country geo,
   so region-level organic comes from GA4 (landing sessions by region, organic channel, brand landing pages)
   and paid from Ads geo reports. Use GSC brand-query clicks by country only as a sanity check.
3. **Read incrementality:** (paid + organic in test) vs (paid + organic in control), normalised to the
   pre-test baseline of each region set. Recovery close to 100% = the brand ads were buying clicks you
   would get anyway.
4. **Check the SERP before deciding.** Auction Insights and a live SERP for brand terms in test regions:
   if competitors (or affiliates, resellers, aggregators) start bidding on the brand, the paid slot is
   defensive and pausing hands them the top of your own results. AI Overviews or a thin brand SERP also
   change the answer.
5. **Keep a floor.** Even at high recovery, many keep brand ads on for sitelink control, new offers and
   trademark monitoring; in regulated niches (finance) check brand compliance obligations first.
The claim that geo rotation "blinds competitors" is marketing, not measured - do not promise it.

**Unplanned version: paid search changed inside your before/after window** (added 2026-11-11, Anna
Crowe's pruning case, Search Engine Land 19.10.2026). On a brand-heavy site, switching paid search
off moves brand clicks to the organic listing and reads as SEO growth: organic sessions +55%
(+5,699) while paid search fell 11,863 -> 182 (-11,681), so total search sessions dropped 27%.
Before crediting any organic gain, pull GA4 paid search sessions (and the Ads brand campaign spend)
for both windows and report organic and paid search side by side and as a total; if paid moved,
the organic delta is not the SEO result.

## Presentation

For queries and for pages, show: top gainers, top losers, notable new, notable lost
(small tables with before → after clicks and position delta). Open with a one-line
net summary (total clicks Δ and direction). State both windows and the ~3-day lag.

A flat or near-zero total is not "nothing changed": opposite moves cancel out. Right
after the net line, split clicks by page group (informational/blog vs commercial:
service, category, product; derive the groups from URL paths with `--filter 'page
contains /blog/'` or a regex on the page rows) and give Δ per group. The common 2026
pattern is informational pages losing clicks to AI Overviews while commercial pages
grow, which a single total hides. Say so plainly when no group grew.
