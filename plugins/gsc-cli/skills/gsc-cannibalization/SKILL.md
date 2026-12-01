---
name: gsc-cannibalization
description: Detect keyword cannibalization in Google Search Console via the gsc CLI — queries where multiple pages from the same site compete for the same term. Use when rankings are unstable or the user suspects pages are competing.
allowed-tools: Bash(gsc *)
---

# gsc-cannibalization

Find queries served by two or more URLs, where pages split authority, impressions,
and CTR. See `gsc-core` for the date convention and benchmarks.

## Setup

Window: `END = today − 3`, `START = today − 31` (28 days, or as the user specifies).

## Workflow

1. Pull query + page pairs:

   ```bash
   gsc --format json query "<SITE_URL>" --start-date <START> --end-date <END> \
       --dimensions query,page --row-limit 25000
   ```

2. (Optional, to narrow) re-run with `--filter 'query contains <term>'` for a
   specific keyword the user named.

## Analysis

Group the rows by `query` and collect the pages under each:

- A query is **cannibalized** when ≥2 pages each hold **≥ 5% of the query's impressions
  AND ≥ 10 impressions** in the window. Both conditions, fixed values, computed in a
  script over the saved JSON (see `gsc-core`, compute in code). Worked example: a query
  with 1,000 impressions split 850 / 90 / 60 is cannibalized (all three pass both);
  a query with 80 impressions split 70 / 6 / 4 is not (page 2 passes 5% but not 10
  impressions). State the thresholds in the report; if the user asks for a looser or
  stricter cut, change the numbers there, not the logic. (Added 2026-09-26: the earlier
  "≥ ~5% or a small floor" definition was an OR with no floor value, so two runs could
  classify the same query differently - Gadeev, ch.12.)
- For each cannibalized query, rank its competing pages by clicks/impressions and
  identify the likely "primary" (best position + most clicks).
- Estimate severity by total impressions at stake and how close the competing pages'
  positions are (closer = worse split). Put numbers on "close" (added 204, 2026-11-04,
  SEO Myaso CC 4.3 `mapping-and-cannibalization.md`; the author's thresholds, one demo site
  with 31 conflicts): (a) the second URL holds >= 15% of the query's impressions; (b) the
  average positions differ by < 3, counted only when the second URL has >= 5% of
  impressions, so one or two stray impressions cannot turn a low conflict into a sharp one.
  Both = high, one = medium, none = low.
- Two false conflicts to take out before ranking them: (1) **every** URL with >= 5% of the
  impressions sits in the top 3 - usually sitelinks or a double listing (GSC reports
  sitelinks as separate pages at the main result's position); name the query, check it by
  eye, do not plan a merge. (2) A URL outside the current inventory (GSC pages from the last
  14 days ∪ sitemap ∪ crawl, compared by host + path, case- and percent-encoding-insensitive):
  an old address Google still remembers after a move, a deleted page, or a live page the
  inventory missed. Mark it "open before merging"; after a URL move such phantom pairs fade
  on their own over ~90 days (the demo: 80 of 333 conflicts were old /blog/ vs new
  /articles/ copies of the same posts).

Ignore queries where one page clearly dominates (others are negligible).

### Classify each hit before recommending anything

Type (severity is not one bucket):

| Type | Definition | Weight |
|---|---|---|
| Diffuse | 4+ pages share the query - heavy signal fragmentation | Most critical |
| Direct | 2-3 pages compete, none dominating | The working queue |
| Nominal | one page takes >90% of clicks | Minor; usually no action |

Stability (run the same pull for a longer window, e.g. 14d vs 90d):

- **Chronic** - present in both windows. These do not resolve themselves and
  are the real backlog.
- **New** - only in the short window; may be temporary reshuffling. Recheck
  before acting.
- **Fading** - only in the long window; likely already resolved. Verify and
  drop.

Prioritise with a simple composite score - severity type + stability +
impressions at stake + query frequency + number of competing pages - rather
than by impressions alone: a chronic diffuse query with modest impressions
beats a new nominal one with many. (Structure borrowed from a field
implementation, GOAUDIT 02.2026; weights there: severity 40-100, stability
0-30, impressions 0-30, frequency 0-20, page count 0-15.)

The most common root pattern on content+commerce sites: **articles competing
with category/service pages for commercial queries** - the fix is intent
differentiation plus internal links from the article to the money page, not
deletion.

### Onset cause: directive drift, not just content overlap

(added 2026-09-14, after Search Engine Journal "Ask an SEO: how do I identify
cannibalization problems, consolidate without loss of visibility", 09.2026)

The content-overlap pattern above assumes two pages genuinely about the same
thing. A second, easily-missed cause creates cannibalization on pages that
already existed and ranked fine for months, with no new content published: a
**change to crawl or index directives**. A plugin update or template deploy that
opens tags, internal search-result pages, category/facet pages, or
parameter/variant URLs in robots.txt or via `meta robots`; a canonical config
that stops declaring the official version (product variants each self-canonical,
or cross-canonicals dropped); a bulk `meta robots` flip - any of these lets
previously-suppressed duplicates re-enter the index and split the query with the
original.

**Diagnostic tell:** the onset lines up with a deploy / plugin update / config
change, NOT with a publish date - and the competing URLs are variant / tag /
search / facet / parameter URLs rather than distinct editorial pages. When you
see that, the fix is to **restore the directive** (re-close the page-type in
robots or noindex it, repair the canonicals so each variant points at the
official URL) - it is not a consolidate-vs-differentiate content decision.
Cross-check `recover-content` Level 0 Layer 3 ("position fell right after a CMS
edit" / "deindexed = robots/canonical/noindex") when the same change also
dropped the original's traffic.

**False positive - complementary pages are not cannibalization.** Two URLs can
legitimately take one keyword at different funnel stages (an informational guide
and a commercial/conversion page), and Google can serve whichever matches the
searcher's stage - so an even click split alone does not prove a problem. Use the
`latent-intent` Сценарий Е overlap test (below) to separate them: distinct
hidden-intent shares = keep both and differentiate; near-total overlap = genuine
duplication.
Judge the **whole query pool, not one query** (Artur Ferreira, LinkedIn, 2026-10): if each URL owns its own set of queries and they meet on one or two, merging kills reach; it is a problem only when both keep colliding across the queries they exist for and the priority URL never settles. URL rotation on a single query is a signal to look, not proof - positions move for many reasons. Measure first, merge second.

**Intended URL per query (added 2026-11-28).** For the money queries keep a short map query ->
intended URL. Flag a query when the top page in GSC (page dimension, not a tracker's position)
differs from the intended URL for two weeks or more, then read it with the whole-pool rule above.

**Why this skill is GSC-native.** Detecting the same split from a rank tracker
(count how many of a site's URLs surface in the top 100 for a query) got more
expensive and less complete after Google removed the `&num=100` SERP parameter
(~Sept 2025): tools can no longer pull the top 100 in one request. GSC's
query+page report has no such ceiling and reports every URL that earned
impressions, so prefer it as the primary detector; reserve a rank tracker for
confirming the live SERP position of the URLs GSC already flagged.

## Content-level check: pages that do not share queries yet

(added 2026-11-19; method from Addonist's free Content Cannibalization Tool, an open-source
Streamlit app on OpenAI embeddings, read on its own page. Its companion Google Sheets text
extractor is not needed here.) The query+page pull only sees pages that already earn
impressions on the same query. Two near-identical pages can stay apart in GSC: one is new or
not indexed, Google folded one into the other as a duplicate, or they split the topic across
different wordings so no single query shows both. Check content, not queries, before a launch,
after a migration or content import, and on template-heavy sites (locations, programmes,
events, products).

1. **Text.** Get each page's main text with
   `python "$HOME/.claude/skills/seo/scripts/render_page.py" <url> --mode auto --json`
   (`extracted_text`; it renders JavaScript and records the redirect chain). Compare final
   URLs only, and drop pages whose text is very short or unrelated to the page: a 200 can be a
   bot challenge.
2. **Strip what most pages share.** Split each text into lines and remove the lines that
   appear on most pages (our default: more than half), such as menus, footers, cookie banners
   and CTA blocks that survive extraction. Compare what is left; otherwise every page looks
   similar to every other.
3. **Two scores per pair.** Meaning: cosine similarity of embeddings of the remaining text
   (any general-purpose model, one model per run, as in
   `seo-cluster/references/vector-preclustering.md`; long pages get trimmed to the model's
   input limit, so list them). Wording: word overlap (Jaccard) on the full text. High on both
   means the same content (duplicate or near-duplicate); high meaning with low overlap means
   the same topic written twice in different words. No cut-off is validated: report the pair
   counts at several levels (the tool shows 80, 85, 88, 90, 95 and 98%) and read the closest
   pairs first.
4. **Template pages apart.** Pages that match mainly through a shared template, with little
   text of their own (a city or a date swapped in), go to their own group. That is a thin
   template problem, not a merge decision between two articles.
5. **The score does not pick the keeper.** For each group, pull each page's clicks and queries
   from GSC and the links pointing at it, then use the resolutions in this skill (consolidate +
   301, differentiate, noindex,follow), with `latent-intent` Сценарий Е for a close pair.

## The reverse case: one URL, several intents (split candidates)

(added 2026-10-14, Jan-Willem Bobbink cases via a RU retelling: an e-commerce site that cut
each category page to one intent, +23% clicks year on year across category pages; a SaaS site
that split solution pages into audience pages and use-case pages, +73%. Two sites, vendor-side
reporting.) Cannibalization is many URLs on one query; the opposite problem is one URL
collecting impressions for several unrelated query clusters (category + top brand +
cheapest option + buying guide on one page). Consolidation advice assumes one intent; it
does not apply here, and passage ranking only finds the answer inside a mixed page, it
does not make that page the best result.

1. From the same `query,page` pull, group each page's queries by meaning. A page with two
   or more clusters that each carry real impressions is a candidate.
2. Check the live SERP for each cluster. Different result types or different competitors
   mean Google treats them as different intents; follow that.
3. Split only when the new page can stand alone: its own title, its own content, a place in
   the navigation. A thin spin-off is worse than the combined page.
4. Keep the original URL for its main intent and link from it to the new pages; no 301.
   Budget the template and internal-link work with the developer before agreeing the split.
5. Re-run this check after a split: the new pages should take their cluster, not compete
   with the parent (that would turn the fix into ordinary cannibalization).

## Presentation

A table per cannibalized query: the query, each competing page, and its
clicks/impressions/CTR/position. Sort by impressions at stake (highest first). For
the top offenders, recommend a fix: consolidate/redirect, differentiate intent, or
add internal links to the primary page. State the window and ~3-day lag.

To decide consolidate vs differentiate for a competing pair, use the
`latent-intent` skill (Сценарий Е): run both pages' main queries, compare the
hidden_intents sets - overlap above ~70-80% means true duplication
(consolidate + 301); distinct hidden-intent shares mean differentiate each
page under its own hypotheses instead of merging.

### Fourth resolution and the 60-day verification

(added 2026-08-23, after rampstackco/claude-skills, MIT; numbers are the author's heuristics, unverified)

- Beyond consolidate / differentiate / redirect, a fourth option: **noindex,follow + self-canonical** on the secondary page when it must exist for UX or business reasons (product variant, utility page) but should not rank. Keep its canonical pointing at itself - canonical and noindex do different jobs, and cross-canonical plus noindex sends mixed signals. Confirm in GSC after about a week that the noindex took; keep the page fully functional for users.
- **Cross-template canonical is a gamble, not a fix** (added 2026-10-22, Matthew Mellinger via an EN retelling; two cases where a service page was canonicalised to the homepage and the homepage won the query). `rel="canonical"` is a hint meant for duplicate or near-duplicate pages; between different templates Google often ignores it. When Google does honour it, the losing page leaves the index with **all** of its queries, not only the contested one. Before using it, pull every query the losing page earns in GSC (`gsc query ... --dimensions query --filter 'page equals <url>'`): if it carries meaningful clicks on other queries, differentiate it or move that content instead. Check in URL Inspection after 2-4 weeks which URL Google chose as canonical.
- After any resolution, monitor 60 days: canonical URL rank on the query (should stabilize and improve), merged/redirected URLs dropping out (expected), cluster impressions + clicks rising, zero internal links left to deprecated URLs.
- If the canonical has not improved by day 60, recheck in order: do the redirects fire (test 5 random old URLs); is another page on the site still competing for the query; is the canonical strong enough on its own against the top results.

### When the homepage, a category and a subcategory all have to stay

(added 2026-11-30, from a Sape blog case, 30.11.2026, Roman Mikhalchuk: a boat-motor shop,
130 commercial queries, Yandex first; vendor content, positions from a rank tracker only,
no traffic or sales)

301, canonical and noindex do not apply when the URLs swapping for one cluster are the
homepage, the category and a subcategory the shop needs. In the case the relevant URL
changed between rank checks (homepage 49 queries, subcategory 38, category 9). Rewriting
the category, weakening the homepage text and moving the category text onto the homepage
did nothing. Returning the cluster to the URL that had ranked for it before took the
homepage out of the cluster within about 10 days; the category and the subcategory kept
swapping. Order for us:

1. Find the URL that held the cluster before, in GSC (16 months, `query` + `page` for the
   cluster's head terms), before rewriting anything. Ask the client only when GSC does not
   reach back far enough.
2. Take the head term off the pages that should not win: the homepage title, H1 and text,
   and the anchors of menu, breadcrumb and in-text links that send the head term to the
   subcategory. Internal anchors with the exact head term go to the target only.
3. Measure by the number of cluster queries landing on each URL per week
   (`--dimensions query,page,date`), not by average position, and check again in season:
   in the case the subcategory took 72 of the 130 queries back in summer.

The case then held the category with two waves of paid Sape articles, all with exact
commercial anchors, while behavioral-factor manipulation was also running; the second wave
went live the day the December 2025 core update started. That part is a link scheme under
Google's spam policies and is not part of the method here.
