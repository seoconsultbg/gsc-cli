---
name: gsc-audit
description: Indexing audit for a Google Search Console property via the gsc CLI — inspect top pages for index/coverage issues and check sitemap health. Use when the user asks why pages are not indexed or wants a technical/indexing health check.
allowed-tools: Bash(gsc *)
---

# gsc-audit

Audit indexing health: inspect the most important pages and review sitemaps. See
`gsc-core` for verdict/coverage meanings and benchmarks.

## Setup

Window for finding top pages: `END = today − 3`, `START = today − 31`.

## Workflow

1. Find the top pages by clicks/impressions:

   ```bash
   gsc --format json query "<SITE_URL>" --start-date <START> --end-date <END> \
       --dimensions page --row-limit 25
   ```

2. Inspect each top page (the URL Inspection API is rate-limited — keep the set
   small, ~10–20):

   ```bash
   gsc --format json inspect "<SITE_URL>" "<PAGE_URL>"
   ```

   Quota, checked on Google's usage-limits page (added 2026-11-10, Manuel Madeddu, BrightonSEO 10.2026): 2,000 inspections per day and 600 per minute per property. For more than a handful of URLs put them in a file and run `gsc --format json inspect "<SITE_URL>" --urls-file urls.txt` (throttled, one row per URL, summary on stderr). On larger audits spend the quota where it changes a decision: URLs a source-vs-rendered crawl flagged, money pages, and one or two URLs per template instead of all of them. Inspection shows the last crawled version, not the live page - check `last_crawl_time` before judging a fix shipped after it.

3. Check sitemap health:

   ```bash
   gsc --format json sitemaps list "<SITE_URL>"
   ```

## Analysis

- **Per page:** `verdict`, `coverage_state`, `robots_txt_state`, `page_fetch_state`,
  and whether `google_canonical` ≠ `user_canonical`. A page is indexed only when
  `verdict == "PASS"`; review every non-PASS page by its `coverage_state`. Do not match the
  substring "not indexed": on our saved inspect JSON (04.11.2026) it caught 16 of 262
  non-PASS rows and missed "URL is unknown to Google" (157), noindex (54), alternate (24),
  redirect (8) and duplicate (3) (added 192, SEO Myaso CC 4.6). Also flag a fetch/robots
  problem or a `last_crawl_time` older than ~30 days (stale).
- **Sitemaps:** read `submitted`, `errors`, `warnings`, `is_pending` and `last_downloaded`.
  Do not compute indexed/submitted from the API: `contents[].indexed` is marked
  "Deprecated; do not use" by Google and was 0 in 23 of our 25 content rows while the pages
  were indexed. Coverage per sitemap comes from the UI (Page indexing filtered by sitemap)
  or from URL Inspection on a sample of the sitemap's URLs.
  `errors = 0` does not mean the listed URLs are clean - see `gsc-sitemaps` step 5.
- **Filter the pages that are meant to stay out of the index before reporting.** Keep a
  per-site list of URL patterns that are not indexed on purpose: cart, checkout, account,
  login, internal search, thank-you pages, filtered or tag archives, pagination where it is
  noindexed. Drop matches from the problem list and report them as one line ("N expected
  exclusions"). Without this filter the report is mostly noise. In one documented case
  (Habr 1090116, 2026), 11 indexing problems on 197 HTML pages came down to 1 real issue,
  because the other 10 were normal service pages. A page from that list that does get
  impressions is itself a finding: it is indexed when it should not be.

## "Crawled - currently not indexed" is unreliable — verify before reporting

Never report a growing "Crawled - currently not indexed" count as deindexation on
its face. A significant share of URLs in that bucket are actually INDEXED and
receiving impressions (AJ Kohn, tracked 2x/month across all 1000 examples; holds
even on <100-page sites, where 10-15 are typically live). Glenn Gabe attributes
much of it on large sites to reporting lag on URLs that still rank in the top ~1000.

- **Verify a sample, don't trust the label.** Take URLs from the bucket and run
  `gsc inspect` on each; `verdict: PASS` / coverage "Submitted and indexed" - or the
  URL showing impressions in a `query --dimensions page` pull - means it is actually
  indexed despite the bucket. Compute **% actually indexed** of the sample.
- **The real signal is the TREND of that %, not the raw count.** Record
  `% actually indexed` on a schedule (~2x/month). A FALLING % (e.g. 97% -> 70%) is
  the alarm - that is when pages genuinely start dropping out; a rising raw count
  with a stable high % is mostly reporting noise. Without the periodic check you
  miss the moment real deindexation begins.
- **Same staleness hits `google_canonical` mismatches and 404s,** especially
  rarely-crawled pages - verify those with `gsc inspect` too before acting, and
  confirm freshness via `last_crawl_time`.
- **Sampling caveat.** GSC caps the report at 1000 examples, exposes no direct API
  to it, and keeps only ~3 months of history - so persist results yourself and treat
  the 1000 as a sample whose representativeness is unproven on very large buckets.
  gsc-cli makes the loop cheap: pull candidate URLs -> `gsc inspect` each -> store
  `verdict` + date -> chart the % over time (beats a manual ~7-min/1000 pass or a
  browser extension).

## Status decoder (Page indexing, UI)

Alarm levels per DrMax, SEO Monstr 2027 §2.3.3, corrected and extended with the five statuses the
author skips (the levels are a working heuristic; the status meanings and the Removals window
are Google Help):

- **High**: Crawled, currently not indexed (verify per the section above before acting);
  Discovered, currently not indexed (crawl demand, traps, TTFB); Soft 404; Duplicate, Google
  chose different canonical than user; Blocked due to access forbidden (403: usually a WAF
  hitting real Googlebot, allowlist the verified ranges, never a hand list); Server error
  (5xx); Redirect error.
- **Medium**: Duplicate without user-selected canonical; Duplicate, submitted URL not selected
  as canonical (the sitemap generator exports raw URLs, not the canonical field).
- **Control** (expected if intentional): Excluded by noindex; Blocked by robots.txt; Indexed
  though blocked by robots.txt; Blocked due to unauthorized request (401); Blocked due to
  other 4xx.
- **Normal**: Alternate page with proper canonical; Page with redirect (keep both out of the
  sitemap and the navigation).

Two traps: a Crawled-not-indexed or indexed-count jump of about 10x within days is a hack or
spam-injection signature until proven otherwise (check `site:` with spam terms and Security
issues); the Removals tool hides a URL for about six months and does not remove it from the
index, so pair it with `noindex` or 410. Request indexing on an unchanged page that was already
crawled and rejected returns the same verdict.

## Validate fix and the report filter (UI only)

Graft 2026-11-06, checked against Google's Page indexing report help (answer 7440203); prompted
by a shared agent runbook for one GSC console. There is no API for fix validation: the Search
Console API has no validation method, and URL Inspection returns the indexed version, not a
live test.

- **The filter above the report** switches between All known pages, All submitted pages,
  Unsubmitted pages only and a single sitemap. Read the issue in the context you mean to fix;
  a count under one filter is not the count under another.
- **Validation under a sitemap filter covers only the URLs in that sitemap at the moment of the
  request.** Google's own tip: put only the important affected URLs in a separate sitemap,
  submit it, filter the report by it and validate there; a subset finishes faster than the
  whole group. The sitemap holds only canonical URLs that return 200 (clean it before
  submitting, see `gsc-sitemaps`).
- **Validate only when the fix is live everywhere in that scope.** Validation stops at the
  first remaining instance it finds; check a few of the affected URLs live before clicking.
- **One click per cycle.** Do not click Validate fix again until the cycle has passed or
  failed. States: Started -> Looking good -> Passed or Failed; usually up to about two weeks,
  sometimes longer. Start new validation after a failure rechecks the Failed URLs and new
  instances found since; Passed URLs are not rechecked.
- **Passed is not indexed.** It means the issue is gone from those URLs; indexing is a
  separate state, checked with `gsc inspect`. Fixing without validating also works: counts
  update whenever Google recrawls an affected page.
- **Do not validate expected exclusions** (intentional robots.txt blocks, intentional
  noindex, Alternate page with proper canonical, Page with redirect).
- **One issue seen under two filters** (all known pages and a sitemap) gets one validation,
  not two.
- **The example list is capped at 1,000 URLs** and is not guaranteed to list every affected
  URL even below that number; never present it as the full population.
- An issue drops out of the table 90 days after its last instance is gone; a recurrence
  within that window reopens it with the original first-detected date.

## Presentation

Open with a count of top pages indexed vs not. Table of problem pages with their
coverage state and the likely cause. Then a sitemap-health table. End with a
prioritized fix list (indexing blockers first). State the window and ~3-day lag, and
note URL Inspection rate limits.
