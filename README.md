# gsc-cli

[![PyPI version](https://img.shields.io/pypi/v/gsc-cli.svg)](https://pypi.org/project/gsc-cli/)
[![Python versions](https://img.shields.io/pypi/pyversions/gsc-cli.svg)](https://pypi.org/project/gsc-cli/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

**A fast, scriptable Google Search Console CLI** - pull Search Analytics, inspect
URLs, and manage sitemaps straight from your terminal, with clean `--format json`
output that pipes into any tool. It also powers a set of Claude Code SEO-analysis
skills.

> Built and maintained by **[SEO Consult](https://seoconsult.bg)**, a Bulgarian
> [SEO агенция](https://seoconsult.bg) that lives in Search Console data.

---

## Why gsc-cli

- **Everything as JSON.** `--format json` on any command → feed rankings, CTR, and
  impressions into scripts, notebooks, or LLM prompts without scraping the UI.
- **Search Analytics done right.** Query by `query`, `page`, `country`, `device`,
  `date`, or Google's branded / non-branded split (`brandedClassification`), with
  repeatable AND-combined `--filter` expressions. `--search-type webMultimodal`
  returns Google Lens / Circle to Search traffic.
- **URL Inspection & sitemaps.** Check index coverage for any URL and list/submit/
  delete sitemaps.
- **Multi-profile auth.** OAuth2 *and* service accounts, with per-site
  auto-detection - juggle many client properties from one config.
- **Table / CSV / JSON** output for humans and machines alike.
- **AI Overviews and AI Mode.** `gsc query --scope generativeAi` returns the
  clicks, impressions and CTR of Google's AI features (API since 2026-12-09, data
  from 2026-05-18). `gsc genai` reads them by page, country, device or date (from
  the API, or from an older UI export) and joins them with the overall numbers for
  the same dates. `gsc multimodal` parses older Web: multimodal exports (the API
  serves that data since 2026-11-16).

## Install

```bash
pip install gsc-cli          # from PyPI
# or, for local development:
uv sync                      # create venv + install + register the `gsc` binary
```

## Quick start

```bash
export GSC_CLIENT_SECRETS=/path/to/client_secrets.json   # from Google Cloud Console
gsc auth login                                           # OAuth2 browser flow
gsc sites list                                           # confirm access

# Top queries for the last 28 days, as JSON:
gsc --format json query https://www.example.com/ \
    --start-date 2026-01-01 --end-date 2026-01-28 --dimensions query
```

`--format` is **global** and precedes the subcommand
(`gsc --format json query ...`). Filters use `'dimension operator expression'`,
e.g. `--filter 'query contains running shoes'`.

## Commands

| Command | What it does |
| --- | --- |
| `gsc auth` | `login`, `add-profile`, `list/remove-profile`, `status` |
| `gsc sites` | List and inspect verified properties |
| `gsc query` | Search Analytics (clicks, impressions, CTR, position) |
| `gsc inspect` | URL Inspection API - index/coverage verdict, crawler, sitemaps, referring URLs and rich results for a URL; `--urls-file` inspects a list within the 2,000/day, 600/min quota |
| `gsc sitemaps` | `list`, `get`, `submit`, `delete` |
| `gsc multimodal` | Parse a Web: multimodal export; `--compare` adds the camera share per page |
| `gsc genai` | AI Overviews and AI Mode performance from the API (or a report export); `--compare` adds the AI lift index per page |

Run `gsc --help` or `gsc <command> --help` for the full flag reference.

## AI Overviews and AI Mode by page

The Generative AI report in Search Console shows how often each page appeared
inside AI Overviews and AI Mode. Since 2026-12-09 the Search Analytics API returns
the same numbers (`scope: generativeAi`, history from 2026-05-18), so no export is
needed:

```bash
gsc genai https://www.example.com/ --compare --start-date 2026-11-01 --end-date 2026-11-30
```

For a quick total, `gsc query https://www.example.com/ --scope generativeAi
--start-date 2026-11-01 --end-date 2026-11-30 --aggregation byProperty`. The AI scope
has no position and cannot be grouped by query, search appearance or brand. An
export from the UI (Performance -> Generative AI -> Export -> Download CSV) still
works: put the zip after the site URL; it is capped at 1,000 rows.

For every page you get its AI impressions next to its organic clicks, impressions
and average position, plus `ai_lift`: the page's share of AI impressions divided by
its share of organic impressions. Above 1, AI uses the page more than its organic
weight would suggest. Pages with fewer than 100 AI or 1,000 organic impressions are
marked `qualified: false`, because small numbers give silly ratios.

Since 2026-12-01 the report also shows clicks and CTR; on the property we checked,
the clicks go back to the first days of the report. `gsc genai` then adds
`ai_clicks` and `ai_ctr` to every row, and an older impressions-only export parses
as before. AI clicks are already counted in the Web clicks of the Performance
report, so never add them on top.

Add `--bands` to see how AI impressions split across position bands (1-3, 4-10,
11-20, 21+). On the sites we have checked so far, most AI visibility sits on pages
ranking 4-10, not in the top 3. Informational pages score high lift. Stock, deals
and dealer-locator pages score close to zero, because Google rarely shows an AI
answer for those searches.

`--by date` gives the daily series. Put it next to `gsc query --dimensions date`:
if the AI-to-organic ratio suddenly collapses, check whether Googlebot can still
reach the site. On one site, a firewall block cut organic impressions by 42% and AI
impressions by 93%.

Some skill files mention companion skills (for example `ai-visibility-tracking`)
from a larger private setup. They are optional; the `gsc-*` skills work on their own.

## Use with Claude Code

`gsc-cli` is the backend for a suite of Claude Code SEO skills (performance
overviews, cannibalization detection, quick-win opportunities, period compares,
indexing audits). The skills shell out to `gsc --format json` and reason over the
output. They ship as a Claude Code plugin in [`plugins/gsc-cli`](plugins/gsc-cli):

```
/plugin marketplace add seoconsultbg/gsc-cli
/plugin install gsc-cli@seoconsult
```

The plugin needs the `gsc` command on your PATH (`uv tool install gsc-cli` or
`pipx install gsc-cli`). See [CLAUDE.md](CLAUDE.md) for the architecture.

## Configuration

Profiles live in `~/.config/gsc/config.yaml` (override with `GSC_CONFIG_DIR`).
A command resolves its profile by precedence: explicit `--profile`/`$GSC_PROFILE`
→ the profile whose `sites` list contains the target URL → `default`. Full details
in [CLAUDE.md](CLAUDE.md).

## Troubleshooting

- **`invalid_grant` / "Error refreshing OAuth token" about a week after login.** Your
  OAuth consent screen is External and still in "Testing", and Google expires those
  refresh tokens after 7 days. Publish the app (Google Cloud Console > OAuth consent
  screen > Publish app) and run `gsc auth login` again.
- **Old logins stop working after many re-logins.** Google keeps at most 100 refresh
  tokens per account per OAuth client and revokes the oldest without warning.
- **Service account works but `gsc sites list` is empty.** Add the service account's
  `client_email` as a user on each Search Console property.

## Contributing

Issues and PRs welcome. Lint/format with `ruff` (line-length 100):

```bash
uv run ruff check .
uv run pytest
```

## License

[MIT](LICENSE) - © 2026 [SEO Consult](https://seoconsult.bg).

---

<sub>Maintained by the team at <a href="https://seoconsult.bg">SEO Consult</a>. If gsc-cli
saves you time, a ⭐ on GitHub helps others find it.</sub>
