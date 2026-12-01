---
name: gsc-analyze
description: 28-day Google Search Console performance overview via the gsc CLI — summary totals, daily trend, top queries and pages, device split, and quick wins. Use when the user wants a health check or "how is my site doing in search".
allowed-tools: Bash(gsc *)
---

# gsc-analyze

A one-shot 28-day performance overview for a property. See `gsc-core` for the date
convention (end = today − 3) and SEO benchmarks.

## Setup

Compute dates from the current date: `END = today − 3`, `START = today − 31`
(28-day window). Resolve `<SITE_URL>` from the user (or `gsc --format json sites
list` if unspecified).

## Workflow

1. Summary totals (no dimensions):

   ```bash
   gsc --format json query "<SITE_URL>" --start-date <START> --end-date <END>
   ```

2. Daily trend:

   ```bash
   gsc --format json query "<SITE_URL>" --start-date <START> --end-date <END> \
       --dimensions date
   ```

3. Top queries:

   ```bash
   gsc --format json query "<SITE_URL>" --start-date <START> --end-date <END> \
       --dimensions query --row-limit 25
   ```

4. Top pages:

   ```bash
   gsc --format json query "<SITE_URL>" --start-date <START> --end-date <END> \
       --dimensions page --row-limit 25
   ```

5. Device split:

   ```bash
   gsc --format json query "<SITE_URL>" --start-date <START> --end-date <END> \
       --dimensions device
   ```

6. Multimodal (image-as-query) share - from the API for the same window (`webMultimodal`,
   available since 16.11.2026, see `gsc-core`). It matters on image-heavy sites
   (e-commerce, travel, local, products):

   ```bash
   gsc --format json query "<SITE_URL>" --start-date <START> --end-date <END> \
       --search-type webMultimodal --dimensions page
   ```

   Group only by page, country, device or date (grouping by query returns HTTP 400). An
   older UI export still parses with `gsc multimodal "<SITE_URL>" <EXPORT.zip> --compare`.

## Analysis

- **Summary:** total clicks, impressions, site-wide CTR, impression-weighted avg
  position.
- **Trend:** compare the first vs. last 7 days of the daily series — rising, flat, or
  falling. Note any spikes/drops.
- **Top queries/pages:** which drive the most clicks; flag high-impression /
  low-position (11–20 striking distance) and page-1 / low-CTR rows per `gsc-core`.
- **Device:** clicks/CTR/position by device; call out underperformance (often
  mobile). For a per-page view, pull `--dimensions page,device` and flag pages
  with at least ~100 impressions on each device where the mobile position is 5+
  worse than desktop (mobile rendering or content problem - check the mobile
  render). Treat a CTR-only gap with caution: mobile CTR is structurally lower
  (zero-click, SERP features), so it is a weak signal on its own.
- **Brand vs non-brand** (updated 2026-11-17): first Google's split, `-d brandedClassification`
  (`gsc-core`); the two classes sum to the property total, anonymized queries included. No
  rows means the property is not eligible or the window starts before 2026-02-21: then total
  the brand queries with a regex filter (`--filter 'query includingRegex <brand|misspellings>'`),
  not by summing a row-capped pull. Name the definition used (Google's class or our word list)
  and report the non-brand share of clicks. Any "healthy share" cut-off is a judgment call -
  say which one you use and why for this site.
- **Multimodal:** pull `--search-type webMultimodal` for the same window (API since
  16.11.2026; `gsc multimodal` only for exports already on disk). Report the camera share
  of Web impressions = webMultimodal / (web + webMultimodal); top
  pages by multimodal impressions; pages where multimodal `ctr` is far below
  `text_ctr` (image matches, click is lost) - route to `seo-images` / `ecommerce-optimization`.
- **Quick wins:** 3–5 striking-distance or low-CTR opportunities.

- **Local pages: four query baskets** (DrMax §5.7.2). For a branch or city page split its
  queries into "service + place", "service without a place name", "staff name (+ place)" and
  "address / directions / phone". Growth only in the last basket means the page serves
  existing customers and brings no new ones.
- **New-page cohort.** Report pages first published in the last 90 days separately, so their
  launch growth does not hide decline on mature pages.

## Presentation

Lead with the summary line and trend direction. Then short tables for top queries,
top pages, and device split. End with a bulleted "Quick wins" list. State the window
and the ~3-day data lag.
