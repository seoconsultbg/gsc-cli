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
2. For health, compare per-`contents` `submitted` vs `indexed`, and read `warnings`,
   `errors`, `is_pending`, and `last_downloaded`.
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
   `last_downloaded` and indexed/submitted per file. Keep pages under construction,
   redirects and noindexed URLs out of every sitemap.
5. The API's `errors`/`warnings` count file-level problems (a sitemap index that lists
   another index shows up as the error "Nested sitemap indexes"). They say nothing about
   listed URLs that redirect, carry noindex or canonicalize elsewhere. Check those by
   fetching the listed URLs, or in the Page indexing report filtered to that sitemap.
   Joost de Valk (joost.blog/broken-sitemaps, 27.09.2026) found such entries in the
   sitemaps of Adobe, Anthropic, Manchester City, GOV.UK and Semrush.

## Presentation

Table of sitemaps with an indexed/submitted ratio per content type. Flag entries
with errors > 0, large submitted-vs-indexed gaps, `is_pending = true`, or a stale
`last_downloaded`. Before any `submit`/`delete`, confirm the intent with the user —
these mutate the property.
