---
name: gsc-opportunities
description: Find SEO quick wins in Google Search Console via the gsc CLI — striking-distance queries (position 11-20), low-CTR page-1 queries, and high-impression/low-click terms. Use when the user wants the highest-leverage opportunities to improve traffic.
allowed-tools: Bash(gsc *)
---

# gsc-opportunities

Surface high-leverage quick wins. See `gsc-core` for the date convention, position
bands, and the expected-CTR-by-position table.

## Setup

Window: `END = today − 3`, `START = today − 31` (28 days, or as specified).

## Workflow

1. Queries with metrics:

   ```bash
   gsc --format json query "<SITE_URL>" --start-date <START> --end-date <END> \
       --dimensions query --row-limit 25000
   ```

2. (Optional) query + page pairs to attach the ranking page to each opportunity:

   ```bash
   gsc --format json query "<SITE_URL>" --start-date <START> --end-date <END> \
       --dimensions query,page --row-limit 25000
   ```

## Analysis

Rank opportunities by **potential clicks**, not by impressions alone: impressions x
(expected CTR for the position - actual CTR), using the comparison-group CTR below.
Weight business-critical URLs up (pricing, contact, quote, booking, service pages and
their local-language equivalents) so a smaller gap on a money page can outrank a large
one on a blog post.

Classify each query (`position` is a float; use `ctr_value`, the numeric fraction, not the `"x.xx%"` string):

- **Striking distance:** `position` 11–20 with high impressions — small ranking gains
  push to page 1. Highest priority. Within this bucket, rank a query that ALREADY
  earns clicks above a pure high-impression/zero-click one: a query Google has
  historically sent clicks for reconverts to page 1 faster and more reliably than
  one it has only ever shown. Split the striking-distance table into "has clicks
  (fast win)" first, then "impressions only" - and note which is which.
  AI-citation upside of the same move (Floyi Topical Authority Report 2026, 42
  topical maps, 535k top-20 positions, 355k AI citations): a page ranking 11-20
  for a query is cited in that query's AI Overview 12.9% of the time, 4-10 ->
  38.6%, 1-3 -> 60.7% (AI Mode 12.6 / 23.2 / 44.7%). Page 2 to top 10 roughly
  triples the citation odds, and breadth of coverage elsewhere on the site adds
  nothing on a query the page already ranks for - position does the work. Use it
  as the one-line justification when the client asks why striking distance beats
  "more content"; one vendor correlation study, so quote the order of magnitude,
  not the decimals. Ongoing AI-citation measurement stays with
  `ai-visibility-tracking`.
  Counterweight before promising AI upside for a specific page: Floyi measures
  citation RATE per query; page-level GSC data shows where AI impressions actually
  land, and there position explains little (iamveru.com, one travel site, 891 URLs:
  0.35% of AI impressions at avg pos 1-3, 69% at 4-10; a top-20 AI page averaged
  pos 35+). Top-3 pages often rank on brand/navigational queries that trigger no AI
  block. Run `gsc genai <SITE> --compare --start-date D --end-date D` (from the API since
  2026-12-09, no export needed; see `gsc-core`) and check the page's `ai_lift` and intent first: pos 6 -> 2 is a
  click lever, not a proven AI-visibility lever.
- **Low CTR on page 1:** `position` 4–10 but `ctr` well below the expected band for
  its position (`gsc-core` table) — a title/meta rewrite opportunity. **Floor this
  bucket by sample first:** a low CTR on a handful of impressions is small-sample
  noise, not a title problem — one impression and no click reads as 0% CTR but means
  nothing. Require a minimum impression count (≈50 over a 28-day window as a rule of
  thumb; scale up for shorter windows) before a query earns a rewrite recommendation.
  Below the floor, low exposure ≠ weak title — set it aside rather than acting on it.
  Only low CTR that clears the floor AND the live-page check (below) is a real
  opportunity.
  Ground the diagnosis in the live SERP as well as in our page: pull the current
  top-10 snippets for the query (`dataforseo-research serp`) and note what the
  competing snippets carry - ratings, FAQ/sitelinks,
  year, price - and whether an AI Overview sits above the results. A CTR gap at a
  good position against rich competitor snippets or under an AIO is a
  format/feature gap (`seo-schema`, `ai-visibility-tracking` Step 6), not a
  wording gap, and no title variant closes it. Reddit or forum threads and Google's own
  result blocks above the page act the same way: there a more compelling title can even
  lose to the original (Sterling Sky, 15.11.2026, one test, see Variant B below), so the
  rewrite is a test and the old title goes back if it did better. (After M. Diggity's click-gap
  agent, 2026-09: GSC positions 3-20 with 500+ impressions/month, alarm floors
  CTR <3% at 3-5, <2% at 6-10, <1.5% at 11-20, then a top-10 snippet scrape ->
  meta rewrites. Use his floors only as an automation trigger on large
  properties; for judgment keep the expected-CTR band in `gsc-core`.)
- **High impressions / low clicks:** lots of impressions but very few clicks
  (combines deep position and/or weak CTR) — content or intent gap. The impression
  volume is the sufficiency floor here; the trap is the opposite one — treating
  machine-issued zero-click queries as a CTR failure (next section).

Rank within each bucket by impressions (opportunity size), EXCEPT striking distance,
where existing clicks outrank impressions (see above - historically-ranked queries
reconvert with less effort). Attach the ranking page from step 2 where useful.

## Low-CTR comparison group (DrMax GSC Page Action Planner v1.3.2, 2026-10-12)

The "expected band" above is a heuristic. When a low-CTR call will drive a title
change, build the comparison the planner's way (verbatim skill in
`seo-pipeline/references/gsc-page-action-planner-v1.3.2.md`, M3): aggregate
each query over the period first (sum clicks and impressions, position weighted
by impressions - never judge a single daily row); comparison group = UNIQUE
query aggregates with >= 30 impressions from the SAME position zone (<= 3 /
3-10 / 10-20 / 20-50 / > 50) and the SAME brand class (brand vs non-brand) on
the same page, the tested query excluded; benchmark = unweighted median CTR of
that group; signal = the query's CTR strictly below the median; group smaller
than 5 queries = COMPARISON UNAVAILABLE, which is never reported as "CTR is
fine". Report per query (signal / no signal / unavailable) and per page the
share of impressions each outcome covers - do not extend the available part's
verdict to the whole set. A title or description change stays a hypothesis
until measured (`signalforge`): the live snippet is unknown without a SERP
capture. Navigational-brand queries never enter the non-brand group.

## Machine-generated queries (filter before treating zero-click as a gap)

The "high impressions / low clicks" bucket is contaminated. LLMs and AI agents fan a
user's question out into many synthetic sub-queries and fire them at search; those
register as impressions with **zero clicks**, because no human ever saw the SERP.
The visible symptom is a widening gap between impressions and clicks - impressions
climbing, clicks flat - with CTR collapsing while real traffic is unchanged.

Do not report that as a CTR problem, and do not send a title rewrite after it. A
title rewrite cannot win a click from a query no human issued.

**Separate them:** in the zero/near-zero-click set, flag queries that look
machine-issued - unusually long and fully-formed natural-language questions,
stilted phrasing, near-duplicate variants of one another (often the same question
in two languages), and a sudden en-masse appearance rather than a gradual ramp.
Judge the pattern, not any single query; a long question query with clicks is a
normal question query, so run this filter only on the zero-click set.

**Then use them instead of discarding them.** This set is a free readout of what AI
systems want to know about the niche, and it is not available anywhere else:

1. Group by meaning (never optimise per synthetic query - there are hundreds).
2. Each group that the site does not answer well is a content-plan entry.
3. Route the recommendation to coverage and extractable chunks, not to titles/meta.

State the split in the report - "X of the Y zero-click queries look machine-issued;
treated as content-demand signal, not as CTR loss" - so the client does not read a
falling CTR line as a failure. When AI-surface visibility is the actual engagement,
hand off to `ai-visibility-tracking`; that skill owns the ongoing measurement.

This section is about agentic fan-out (synthetic, zero-click). The mirror case -
the conversational RESIDUE of human AI Mode sessions leaking in as ordinary rows
(pasted prompts, "yes go on", follow-ups), often WITH clicks, plus the anonymized
undercount - is owned by `gsc-ai-mode-detect`. Attribute a query to fan-out first
where the two overlap, so the same rows are not counted in both.

## Business-relevance filter (before ranking opportunities on a large pool)

(added 2026-10-12, after S. Mohanadasan's free Keyword Relevance Filter.) A big query
export is topically related but not commercially related: for a keyword-clustering
tool, "keyword clustering tool" and "k means clustering python" share a topic and
only one is a buyer. Striking-distance and high-impression lists inherit that noise.

1. Write a short brief: what the business sells, who buys, where it operates, its
   brand names, and topics to exclude.
2. Label a sample of ~100 queries first and show it to the user. Fix the brief until
   the sample reads right, then run the whole set. The sample is where a wrong brief
   gets caught cheaply.
3. Label every query `relevant` / `outside scope` / `needs review`, with a one-line
   reason, and tag brand vs non-brand. Rank opportunities only on `relevant`
   non-brand rows; keep `needs review` for a human pass.

Do this in-session rather than in a third-party web tool when the export is client
data: those tools send query text to their classifier.

## Funnel bucketing: modifiers override topic (when clustering the query set)

When the deliverable is a clustered map of the query set (not just the four
opportunity buckets), classify intent BEFORE grouping by topic - the modifier
carries the intent even when the topic looks commercial:

| Modifier signals | Funnel stage |
|---|---|
| how to, DIY, tutorial, ideas, examples (BG: как да, съвети, примери) | TOFU |
| what is, types of, X vs Y concepts (BG: какво е, видове) | TOFU |
| best, top, review, alternative to, reddit, forum (BG: най-добър, топ, ревю, алтернатива, мнения, отзиви, форум; SK: najlepší, recenzie, skúsenosti, názory; RO: cel mai bun, păreri, recenzii) | MOFU |
| pricing, buy, quote, custom, near me (BG: цена, купи, оферта, до мен) | BOFU |
| [brand] + product, free shipping, location modifiers | BOFU |
| [brand] + cancel, refund, return, complaint, contact, phone, login, not working, warranty, track order (BG: отказ, прекратяване, връщане, рекламация, оплакване, телефон, контакт, вход, не работи, гаранция, къде е поръчката) | Friction - not a funnel stage |

A friction modifier beats the `[brand] + product` row: "[brand] refund" is an
existing customer with a problem, not a buyer, and it never goes into the BOFU
cluster. Pull these rows out before grouping and handle them as described in
"Friction queries" below.

Tie-break with the "what would they click" test: if this searcher saw 10
results, which page type gets the click - a how-to (TOFU), a comparison (MOFU),
or a product/pricing page (BOFU)? Only after the stage is set, group by shared
topic/root term. Sorting the clusters BOFU-first turns the report into a
priority list by money, not by volume - and the BOFU/MOFU clusters are the
prompt-инвентар seeds for `ai-visibility-tracking`.

For a product category, add a second axis inside MOFU/BOFU: the buyer's doubt (size and
dimensions, compatibility, what is in the box, warranty and returns, comparison with a named
rival). Set the doubt clusters against add-to-cart rate per category: a large doubt cluster
with weak conversion names the data block the whole category template is missing (DrMax,
SEO Monstr 2027 §5.7.5). Spot-check 25-30 rows per cluster before acting on an LLM grouping.

## Intent, weighted by CTR (do this before writing any title)

CTR is not only a problem signal. Across the query set of ONE page it is also a
readout of which framing users respond to: of two queries at a similar position,
the higher-CTR one is the wording that earns the click.

So when inferring a page's dominant intent, feed the model `query,ctr` pairs
(pulled from the step 2 query+page data, filtered to that page) and weight by CTR,
not by impressions. Impressions say what Google shows the page for; CTR says which
of those framings the user actually wanted. State the resulting intent in one
sentence and carry it into the rewrite - a title that matches high-impression
wording but not high-CTR wording is a downgrade.

Exclude the machine-issued set (previous section) before weighting - synthetic
queries have near-zero CTR by construction and will drag the intent toward noise.

**Stray-term vacuum** (added 2026-09-30, T. Kubaitis, SEO Fight Club). When a page
that is well tuned for its target barely shows for it, list its queries: if most
impressions sit on one off-topic term, a single incidental mention (a brand name in
a table cell, a tool name, a side product) may have pulled the page into a query with
demand but thin content. His page on "top SEO factors" got only "SEMrush" queries from
one data-source mention; removing that mention moved it up for the target. Fix: move
the stray term to a page that deserves it, then recheck in 2-4 weeks. Rare, but cheap
to check - one query export per page.

## Live-page grounding (MANDATORY before suggesting changes)

Before recommending any title/meta/heading change, WebFetch the affected pages
(top ~10-15 by opportunity) and extract the CURRENT title tag, meta description,
H1 and H2 list. Then:

- Never suggest adding something that is already there (keyword already in the H1,
  year already in the title, query already covered by an existing H2).
- If the current title is already strong, say so explicitly: "current title is
  effective, no change needed" — that is a valid and valuable finding.
- Title rewrites are shown side by side: current title -> suggested title, with a
  one-line reason (missing keyword / missing year / no hook / too long).
- "Too long" alone is not a reason (added 2026-09-29, after P. A. de Vera: a
  single-variable test on 900 pages with full-sentence, direct-response titles past
  60 characters - traffic +200%, 2,000 -> 9,000 visits, but real sales only +20%).
  Two rules follow: (1) front-load what qualifies the buyer (model, price, city,
  "buy"/"cost") so truncation cuts the hook, not the intent; (2) a hook title can
  pull readers who were never going to buy - judge a title change by leads /
  orders from GA4 or the CRM for those pages, not by clicks, and say so when you
  propose it.
- The tail past the visible part is a test, not a trick (added 2026-12-02; Google's title link docs, last updated 2025-12-10: no length limit on `<title>`, the title link is truncated to fit the device width;
  Gary Illyes said text past the displayed part has value, Search Central Live, via Search
  Engine Roundtable 24.02.2021). Tail candidates come from this page's own queries in step 2
  with impressions at position ~8-30 whose words the content already covers but the title
  lacks. Never repeat a word already in the title and never add a tail shared by every page
  of a template: Google's docs call out both. Change one thing at a time and measure
  position and impressions for those queries over 4 weeks; do not expect CTR to move,
  because the tail is cut off in the snippet. Practitioner claims of +15-30% long-tail
  traffic from such tails, and of a spam filter on titles over 150-200 characters, have no
  published source.

Suggestions not grounded in the fetched page state are guesses — do not present them.

**Snippet-to-first-screen contract** (DrMax, SEO Monstr 2027 §3.6.4; the 150-200 words are
his heuristic). Every number, artifact or format a proposed title or description promises
(14 models, a calculator, a template, October 2026 prices) must be visible above the fold or
start within the first ~150-200 words, or be one visible jump link away; otherwise the
rewrite buys clicks that bounce. When an AI Overview sits above the result, read it first: a
title promising a summary the AIO already gives will not win the click, so promise what the
AIO cannot reproduce (own measurements, a working calculator, a downloadable template,
current stock and prices), and only if the page has it.

### Two title variants, sourced from click-earning vocabulary

Do not invent title vocabulary. Give TWO variants per page and let the client pick:

- **Variant A - literal.** Built ONLY from words that appear in that page's query
  set, prioritising the words carried by its highest-CTR queries. Add nothing that
  is not in the list. This is the safe option: it is provably wording Google already
  matches the page to and users already click.
- **Variant B - free.** A hook-first title, max 60 characters, using the same
  vocabulary as raw material but not bound to it. Here a clickable phrasing beats
  cramming in more keywords - one strong keyword plus a hook outperforms three
  keywords and no reason to click.
  The one keyword is the phrase of the query that brings this page the most clicks
  (step 2 query+page data), and it stays at the start of the title. The current title
  is the control: if the variant loses on the same queries at a similar position, the
  old title goes back (`signalforge` runs the measurement). (Added 2026-12-08; Sterling
  Sky, Joy Hawkins, "Optimization of Title Tags for CTR", 15.11.2026, read in full:
  dropping the exact phrase that brought the most traffic cut clicks, and a later hook
  variant that kept it still lost to the original. Their winners, +65% and +400% clicks
  and +63% traffic, changed only the first segment of long multi-part titles; page
  counts, periods, the CTR threshold and a control group are not published, so these
  are directions, not expected gains.)

Present both against the current title, with the CTR-weighted intent sentence above
them so the choice is reasoned, not aesthetic.

**Guard: query words go into one phrase, never a tail of queries** (added 2026-10-19,
after a RU Telegram post attributed to Mike King: "append the top three GSC queries to
the end of the title past 60 characters for +10-20% CTR"; the original was not found
and the CTR figure is unverified). Variant A uses the query vocabulary, but as one
natural phrase in which each word appears once. Do not append two or three raw queries
after a separator ("... | buy X | X price | X Sofia"). Google's title link doc (checked
live 19.10.2026) sets no length limit, but says "Avoid keyword stuffing ... there's no
reason to have the same words or phrases appear multiple times", because it "can make
your results look spammy to Google and to users". The length rule above still holds: past 60
characters is fine when the extra words qualify the buyer, not when they repeat the
query. Never ship a different title to bots and users; that is cloaking (see
`seo-technical`, "Title or head swapped by user agent").

## Question queries (listen to where Google already places you)

From the step 1 data, extract queries matching a question-word regex (client-side,
case-insensitive; cover the property's languages):

- EN: `^(how|what|why|can|does|do|is|are|when|which|where|who|should)\b`
- BG: `^(как|какво|защо|колко|кога|къде|кой|коя|кои|може ли|струва ли|трябва ли)\b`

Sort by impressions. These are questions Google is ALREADY trying to rank the site
for — demand discovered, not guessed. For each top question (after the live-page
grounding fetch): if the ranking page covers the same intent but lacks the phrasing,
add it as an H2/FAQ item; if the intent differs from the ranking page, it is a new
article candidate — route it to Group B below. Check intent by looking at what
actually ranks for the question, not by assumption.

## Commercial-intent queries (the money bucket)

From the step 1 data, bucket queries containing commercial markers (client-side,
case-insensitive; cover the property's languages):

- EN: `cost|price|pricing|services?|compan(y|ies)|near me|hire|quote|estimate|best`
- BG: `цена|цени|колко струва|фирма|фирми|услуг|майстор|оферта|оглед|най-добр`

Sort by clicks, then impressions. These queries convert — protect and strengthen.
For each: check it lands on a DEDICATED service/pricing page, not a blog post or
the homepage (use the step 2 query+page pairs). Queries without a dedicated page
are service-page candidates — flag them explicitly as the highest-commercial-value
gaps in the report.

## Friction queries: demand the business created

(added 2026-10-18, after J. Alderson, "Sometimes search volume is a bug report",
17 Oct 2026.) Some search volume is not demand waiting to be captured. It is people
going to Google for something the company should already have told them: how to
cancel, a phone number that is hard to find, a refund or complaints process, a
login, whether the thing works with what they own. That volume measures a gap in
the site, the product or the process, and it is worth more as a finding than as
traffic.

Bucket brand queries carrying a friction modifier (client-side, case-insensitive;
cover the property's languages; match the brand names from the relevance brief):

- EN: `cancel|unsubscribe|refund|return|complain|contact|phone|number|login|log in|not working|broken|warranty|track|where is my`
- BG: `отказ|прекрат|връщане|рекламац|оплак|жалб|телефон|контакт|вход|не работи|гаранц|къде е поръчката|проследяване`

Handle the bucket on its own terms:

1. **Keep it out of the opportunity ranking.** These rows are not ranked by volume
   and do not get the striking-distance or low-CTR treatment by default. A brand
   query the site already wins at #1 with low CTR often means the answer is shown
   on the results page itself or on a third-party page, not that the title is weak.
2. **Check whether the site answers it** (live-page grounding below). If not, a
   clear page is still the right content fix: customers need the answer, and
   without it third-party sites, forums and AI answers fill the gap with whatever
   they have.
3. **Report it to the client as a separate "Friction" list**, one line per
   cluster, with the question that matters: what in the business makes people
   search for this? The fix often sits outside the website - support, pricing,
   the cancellation flow, delivery, the product - so name who would own it rather
   than promising that a page will solve it.
4. **Read the direction, not the size.** A rising friction cluster is an alarm:
   compare windows (`gsc-compare`) and ask what changed - a release, a price
   change, a new policy. A cluster that falls after the business fixes the cause
   is a success. Keep friction rows out of the traffic KPI and report the fall as
   "resolved", or the dashboard will score the fix as lost traffic.
5. **Doubling test** for borderline rows: would the client celebrate if this
   query doubled? A growing product category, yes. Twice as many people searching
   how to get out of the contract, no - that one is friction.

Edge case - `[brand] + price` stays in the commercial bucket above. It becomes a
friction signal only when brand-plus-price queries persist while a pricing page
already exists and ranks for them: then the page is there, but it does not answer
the question.

Small sites often have only a handful of branded friction rows, many of them below
GSC's anonymisation threshold. Report the count you actually see ("n = 4 queries,
38 impressions"), treat it as a signal, and do not draw a trend from it.

## Opinion-modifier queries (the local "+reddit")

(added 2026-11-14, prompted by Edward Sturm, "How to Rank for Reddit Keywords on Your Own
Website", podcast ep. 1223; his three-tier page method is rejected below, the GSC check is ours.)
People who want other buyers' experience add a modifier to the query: EN `reddit`, `forum`,
`reviews`; BG `мнения`, `отзиви`, `форум`, `бг мама`; SK `skúsenosti`, `recenzie`, `názory`,
`diskusia`, `modrykonik`; RO `păreri`, `recenzii`, `forum`. Pull them with one regex filter:

```bash
gsc --format json query <SITE_URL> --start-date <START> --end-date <END> -d query,page \
  --filter 'query includingRegex (?i)мнения|отзив|форум|bg-?mama|бг ?мама|skúsenost|skusenost|recenzi|názor|nazor|diskusi|modrykonik|păreri|pareri|forum|reviews?|reddit'
```

Do not add Cyrillic `редит` to the pattern: it sits inside `кредит` and pulls in every credit
query.

What our properties show (GSC 15.07.2025-11.11.2026, checked 2026-11-14):
- **The local modifiers are a large bucket.** site A 236 queries / 3 899 clicks / 34 234
  impressions, site B 461 / 2 739 / 80 093, site C 121 / 948 / 18 192, site D
  543 / 787 / 20 268, site E 100 / 761 / 9 097, site F 36 / 434 / 5 100. Many of the
  top rows sit at average position 4-8.
- **`+reddit` is almost absent outside English and earns nothing even there.** On an English-language site: 70
  queries / 792 impressions / 0 clicks; the BG, SK and RO properties about zero. Reddit itself
  takes those clicks. Rows that carry `-site:reddit.com` and long exclusion lists are
  machine-generated (see "Machine-generated queries"), not demand.

How to work the bucket:
1. **Group by entity, not by modifier.** Brand, model, product, destination or procedure:
   "dongfeng мнения", "донгфенг мнения" and "dongfeng отзиви" are one page.
2. **Check that the ranking page holds real opinions** (live-page grounding below): the
   client's own reviews with source and date, a summary of forum or Reddit threads with links
   to them, pros and cons, who it does not suit, the typical complaints and how the business
   handles them. A page that only repeats the modifier in the title, H1 or URL does not answer
   the query: fix the content, not the title.
3. **Opinions must be real and attributable.** Never invent reviews or turn paraphrased
   reviews into first-person quotes (`veriscan` detects exactly that). For medical and
   aesthetic clients, check the client's own rules on patient testimonials before quoting any.
4. **One page per entity, linked from the entity's main page.** Never a ladder of thin
   "intermediate" pages built to pass visitors or links on to a money page: Google's spam
   policies name that pattern as doorway abuse ("intermediate pages that aren't as useful as
   the final destination").
5. **Read the position with care.** Average position on these rows moves a lot; a few clicks
   at a low average position mean the page sometimes ranked high, not hidden demand. Set the
   priority with the striking-distance and low-CTR rules above.

## Long-tail routing (existing page vs new content)

From the step 1 data, extract queries with 5+ words. For each, match against the
site's pages (step 2 pairs; fallback: token overlap between query words and URL
slug words, ~30% threshold, mind hyphenated slugs and singular/plural variants).
Split into:

- **Group A - optimize existing page:** the query maps to a page. Check the page's
  fetched H2 structure — is the query already covered by a heading, or does it need
  a new H2/paragraph? Recommend the specific addition.
- **Group B - new content needed:** no page covers the topic. Deduplicate near-identical
  query variants into ONE brief ("what are the keys to X" == "what are the key to X"),
  then output an article brief only where impressions justify it. Route article
  briefs to seo-pipeline / question-gap conventions.

## Vocabulary the site does not use

(added 2026-10-18, same source as "Friction queries".) This is the mirror of the
stray-term vacuum: there, a word on the site pulls in the wrong queries; here, the
queries use a word the site never uses. When customers keep describing the service
in terms the site does not contain, the naming or the positioning speaks a
different language from the market.

1. Take the `relevant` non-brand queries (business-relevance filter) above the
   impression floor (~50 over 28 days).
2. Break them into content words and two-word phrases. Drop stop words, brand
   names and the location modifiers handled elsewhere.
3. Check each term against the site's own text: title, H1, H2 and body of the pages
   fetched for live-page grounding, plus the titles and H1s of the sitemap URLs.
   Compare lowercased stems, not exact strings - in inflected languages (BG, SK,
   RU) a term is missing only if no inflected form of it appears. Lowercase in
   code (Python `str.lower()`), because `grep -i` does not fold Cyrillic case.
4. Terms that carry real impressions and appear nowhere on the site go into a
   "Vocabulary gap" list: the term, the queries it comes from, their total
   impressions, and the site's own word for the same thing, if it has one.

What to do with the list is the client's decision, not an automatic edit. Adopt the
customers' word in headings and service names (often the right call), name both
("X, also called Y"), or conclude that the term means something the business does
not offer - then it goes into the relevance brief's exclusions. Never fix it by
sprinkling the term into body copy: either the site's naming changes or it does not.

## Navigational-brand guardrail + thin-pool (do not chase unwinnable impressions)

(added 2026-09-13, "Clipy method" / gsc-intent-match teardown. Anti-false-positive layer over the buckets above.)

- **Navigational-brand queries are NOT a fixable mismatch - exclude them from the plan.** When someone types a product/brand name (a brand the searcher wants to GO to), a page of yours ranking page-1 at ~0% CTR is the brand owning its own SERP, not a title problem. A brand-review query (e.g. "agilitywriter review") sitting at #2 with ~0% CTR is winning as much as it ever will - **never recommend a title rewrite to chase a brand or spelling variant that already ranks.** These belong in a "Leave (no touch)" line, reported as a count, never as a confident action. This is the single most common false positive in a low-CTR list: high-impression navigational queries masquerading as fixable low-CTR pages. Detect them by intent (bare product/brand name, navigational) + the page already targeting the query.
- **Vanity-impression traps.** Page-1, big impressions, ~0% CTR, navigational intent = stop counting these impressions as a win and stop expanding content that only attracts them. They inflate the "opportunity" number without a reachable click.
- **Entity-first match when deciding fold vs separate (sharpens Group A/B).** Token overlap misclassifies because Google strips the capitalisation that marks a proper noun - "Content at Scale" (a product) reads as the words "content" + "scale" on a review of a different tool. Before routing a query to fold (Group A) vs separate page (Group B), ask entity-first: name what is searched, then judge whether the ranking page is about THAT exact thing. Page is about the searched entity but lacks the phrasing -> fold (add H2/FAQ). Page is about a different entity / a catch-all index (/blog/, /category/) caught it -> separate page. A specific article is never a "catch-all"; only the bare index is. When available, an LLM read of query+page content makes this call precise; token overlap is the fallback.
- **Thin-pool caveat (say it out loud).** GSC only shows queries you ALREADY rank for. When click-earning (non-navigational) intent is a small share of total impressions (rule of thumb: under ~25%), the convertible demand visible here is small BECAUSE the site hasn't built the pages yet - not because the opportunity is small. In that case pair this audit with demand discovery the site isn't capturing (question-gap / data-gap / Reddit + SERP), rather than implying the ceiling is low.

## Presentation

Four sections — Striking distance, Low-CTR page-1 (current title vs variants A/B),
High-impression/low-click, Long-tail routing (Group A / Group B) — each a table of
query, page, impressions, clicks, CTR, position, sorted by impressions. In striking
distance, put the "has clicks (fast win)" rows first, then "impressions only".
**Group striking distance by page before recommending anything.** One URL at 11-20 for
a dozen related queries is one action, not twelve: show one row per page, led by its
strongest query (clicks first, then impressions), with the sibling queries listed
under it. Otherwise a single page fills the table and pushes every other page off it.
For the top items give a concrete action grounded in the fetched page state. State
the window and ~3-day lag.

When present, add two short lists after the four sections, kept apart from them
and never ranked by volume: **Friction** (cluster, queries, impressions, direction
vs the previous window, likely owner of the fix) and **Vocabulary gap** (term,
source queries, impressions, the site's current word).
