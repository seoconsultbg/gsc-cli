---
name: gsc-sitemaps
description: List, inspect, submit, and delete sitemaps for a Google Search Console property via the gsc CLI. Use when the user wants to check sitemap health or manage submitted sitemaps.
allowed-tools: Bash(gsc *)
---

# gsc-sitemaps

Manage and inspect sitemaps. See `gsc-core` for global flags. Submit/delete need a
profile with write access.

## Usage

List sitemaps:

```bash
gsc --format json sitemaps list "<SITE_URL>"
```

→ rows of `{ path, last_submitted, last_downloaded, is_pending, is_sitemaps_index,
type, warnings, errors, contents:[{type, submitted, indexed}] }`.

Get one:

```bash
gsc --format json sitemaps get "<SITE_URL>" "<FEEDPATH>"
```

Submit / delete (write access required):

```bash
gsc --format json sitemaps submit "<SITE_URL>" "https://www.example.com/sitemap.xml"
gsc --format json sitemaps delete "<SITE_URL>" "https://www.example.com/sitemap.xml"
```

## Workflow

1. `sitemaps list` for the property.
2. For health, read per-`contents` `submitted`, plus `warnings`, `errors`, `is_pending`
   and `last_downloaded`. **Ignore `indexed`:** Google marks it "Deprecated; do not use"
   in the API reference, and it was 0 in 23 of our 25 content rows (04.11.2026) while the
   pages were indexed (added 193, SEO Myaso CC 4.6). Indexed coverage per sitemap comes from
   the UI (Indexing > Pages, filter by sitemap) or from `gsc inspect` on a sample of the
   sitemap's URLs (`verdict == "PASS"` = indexed).
3. A valid, public sitemap that Search Console reports as "Couldn't fetch" is often not a
   file problem. John Mueller (Search Off the Record, 01.10.2026) names two causes: host
   load (Google is too busy to fetch it) and low crawl demand, which "is very often based on
   the perceived quality of a website". Check the file first (status 200, valid XML, not
   blocked by robots.txt, no unresolved manual action); if it is clean, treat a persistent
   "Couldn't fetch" as a site-quality signal, not something resubmitting will fix.
4. Read `last_downloaded` as days since Google last fetched the file. A sitemap untouched
   for months (Adam Gent's example: 253 days) points the same way as step 3: low crawl
   demand for those URLs. To see which URLs drag it down, split sitemaps by section or
   by age (stable old URLs apart from frequently updated ones) and compare
   `last_downloaded` and indexed/submitted per file (from the UI filter, not the API `indexed`). Keep pages under construction,
   redirects and noindexed URLs out of every sitemap.
5. The API's `errors`/`warnings` count file-level problems (a sitemap index that lists
   another index shows up as the error "Nested sitemap indexes"). They say nothing about
   listed URLs that redirect, carry noindex or canonicalize elsewhere. Check those by
   fetching the listed URLs, or in the Page indexing report filtered to that sitemap.
   Joost de Valk (joost.blog/broken-sitemaps, 27.09.2026) found such entries in the
   sitemaps of Adobe, Anthropic, Manchester City, GOV.UK and Semrush.
6. **Very large sites: the practical index size is far below the official limit.** One
   documented case (SEO Community Slack, 10.2026, a site with ~1 billion URLs) had a
   sitemap index with ~19,000 child sitemaps, every file within the official limits, show
   zero processed children after a month while Bing parsed thousands a day; several
   Google help threads (05-08.2026) describe valid indexes that GSC processes only
   partly. What worked there: ~100 index files with under ~200 children each. Treat the
   number as one site's result, not a rule. If a large index stalls, test in steps
   (10, 50, 100, 500 children per index, nothing else changed), watch the server logs for
   Googlebot fetching the child files, and allow one to two weeks per step before calling
   it failed. Splitting by section or subfolder, or a separate GSC property per subfolder,
   are the structural alternatives. Irrelevant for sites with a few thousand URLs.

7. **Two sitemap-trust probes** (DrMax, SEO Monstr 2027 §2.4.4; the percentages are the
   author's heuristics). (a) In the Page indexing report filtered to All submitted pages, the
   three duplicate statuses (Alternate page with proper canonical, Google chose different
   canonical, Submitted URL not selected as canonical) should be zero; hundreds there mean the
   generator exports raw or unnormalized URLs instead of the canonical field. (b) lastmod
   credibility: take about 25 URLs whose `lastmod` changed in the last week and run `gsc inspect`
   on each; recrawled within 24-72 h = Google trusts the dates; old `last_crawl_time` despite a
   fresh lastmod with unchanged content = the generator stamps fake dates, fix it before relying
   on lastmod. Indexed/submitted per child sitemap (UI Page indexing filtered by sitemap) of roughly 90%+ is healthy, under about
   60-70% points at that template.

## Presentation

Table of sitemaps with `submitted` per content type; an indexed/submitted ratio only when it
comes from the UI filter or an inspected sample (say which), never from the API `indexed`.
Flag entries with errors > 0, large submitted-vs-indexed gaps, `is_pending = true`, or a stale
`last_downloaded`. Before any `submit`/`delete`, confirm the intent with the user —
these mutate the property.
