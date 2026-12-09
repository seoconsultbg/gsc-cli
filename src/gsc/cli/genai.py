"""``gsc genai`` — ingest a Search Console Generative AI report export (AI Overviews + AI Mode).

The Generative AI performance report (launched 2026-06-03) carried impressions only until
2026-11-30; since 2026-12-01 it also carries clicks and CTR (no position or queries), grouped
by page, country, device or date. Since 2026-12-09 the Search Analytics API returns the same
data with ``scope: generativeAi`` (history from 2026-05-18; on seoconsult.bg the API totals
equal the UI export to the unit), so without EXPORT the command reads the API: no row cap,
clicks included, page rows counted per page (their sum is above the property total). An
EXPORT is still read as before and is capped at 1,000 rows. Rows
get ``ai_clicks`` and ``ai_ctr`` (computed from clicks and impressions) whenever the export
has a clicks column; an older impressions-only export keeps ``{key, ai_impressions}``.

``--compare`` joins the page table with API ``web`` for the same dates and computes an AI
lift index per page: the page's share of AI impressions divided by its share of organic
impressions, both inside the matched sample (method: iamveru.com, "Google AI visibility and
organic ranking data", 2026). Lift > 1 means the page takes more AI visibility than its
organic weight predicts. Tiny denominators produce absurd ratios, so rows below the
``--min-ai`` / ``--min-organic`` floors are marked ``qualified: false``.

Export layout (verified on a live property, 2026-09-28): Pages.csv, Countries.csv,
Devices.csv, Chart.csv (daily) and Filters.csv, each ``key,Impressions``; Filters.csv
records ``Search type,Web`` and the UI filter reads "Web (text)", so API ``web`` is the
matching organic denominator. The impressions column is still found by header name
(localized stems) with a positional fallback, in case a localized UI changes headers.
Layout with clicks (verified on seoconsult.bg, 2026-12-01): every table is
``key,Clicks,Impressions,CTR`` and Filters.csv records ``Search type,Web (text-based)``.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path
from urllib.parse import unquote

import click
from googleapiclient.errors import HttpError

from ..client import GSCClient
from ..formatters import format_output
from .multimodal import _number, _pct, _read_export_file
from .query import GENAI_DATA_START, GENAI_SCOPE, GENAI_TYPES
from .sites import get_client

_API_PAGE_SIZE = 25000
# Verified on a live export 2026-09-28: the daily table is Chart.csv, not Dates.csv.
_EXPORT_FILES = {
    "page": "Pages.csv",
    "country": "Countries.csv",
    "device": "Devices.csv",
    "date": "Chart.csv",
}
# Band labels follow the gsc-core benchmarks.
_BANDS = (("1-3", 3.0), ("4-10", 10.0), ("11-20", 20.0), ("21+", float("inf")))
_IMPRESSION_HEADERS = ("impression", "показван", "импресии", "zobrazen", "afișăr", "показы")
_CLICK_HEADERS = ("click", "клик", "kliknut", "kliky", "clic")


def _impressions_column(header: list[str]) -> int:
    """Index of the impressions column: by (localized) name, else by layout."""
    for index, name in enumerate(header):
        if any(stem in name.strip().lower() for stem in _IMPRESSION_HEADERS):
            return index
    # Impressions-only export: key, impressions. Performance layout: key, clicks, impressions.
    return 1 if len(header) <= 2 else 2


def _clicks_column(header: list[str], impressions_column: int) -> int | None:
    """Index of the clicks column, or None for an impressions-only export (before 2026-12-01).

    The first header matching a (localized) clicks stem wins, so a localized CTR label that
    contains the same stem is never picked over the clicks column before it.
    """
    for index, name in enumerate(header[1:], start=1):
        lowered = name.strip().lower()
        if index == impressions_column or "ctr" in lowered:
            continue
        if any(stem in lowered for stem in _CLICK_HEADERS):
            return index
    # Unrecognised localized headers: the Performance layout is key, clicks, impressions[, CTR].
    if len(header) >= 3 and impressions_column != 1:
        return 1
    return None


def parse_genai_rows(text: str, key_name: str) -> list[dict]:
    """Parse a Generative AI export CSV into ``{key_name, [ai_clicks,] ai_impressions,
    [ai_ctr]}`` rows; the click fields appear only when the export has a clicks column."""
    reader = csv.reader(io.StringIO(text))
    header = next(reader, None) or []
    column = _impressions_column(header)
    clicks_column = _clicks_column(header, column)
    rows: list[dict] = []
    for record in reader:
        if len(record) <= column or not record[0].strip():
            continue
        impressions = int(_number(record[column]))
        row: dict = {key_name: record[0].strip()}
        if clicks_column is not None and len(record) > clicks_column:
            clicks = int(_number(record[clicks_column]))
            row["ai_clicks"] = clicks
            row["ai_impressions"] = impressions
            row["ai_ctr"] = f"{(clicks / impressions * 100) if impressions else 0:.2f}%"
        else:
            row["ai_impressions"] = impressions
        rows.append(row)
    return rows


def _band(position: float) -> str:
    for label, upper in _BANDS:
        if position <= upper:
            return label
    return _BANDS[-1][0]


def _ai_row(key_name: str, key: str, clicks: int, impressions: int) -> dict:
    ctr = (clicks / impressions * 100) if impressions else 0
    return {
        key_name: key,
        "ai_clicks": clicks,
        "ai_impressions": impressions,
        "ai_ctr": f"{ctr:.2f}%",
    }


def _fetch_genai_rows(
    client: GSCClient,
    site_url: str,
    grouping: str,
    start_date: str,
    end_date: str,
    search_type: str,
) -> list[dict]:
    """AI-feature rows from the API (``scope: generativeAi``), paginated, same shape as an
    export with clicks."""
    rows: list[dict] = []
    start_row = 0
    while True:
        body = GSCClient.build_query_body(
            start_date=start_date,
            end_date=end_date,
            dimensions=[grouping],
            search_type=search_type,
            scope=GENAI_SCOPE,
            row_limit=_API_PAGE_SIZE,
            start_row=start_row,
        )
        response = client.query(site_url, body)
        for row in response.rows:
            rows.append(_ai_row(grouping, row.keys[0], int(row.clicks), int(row.impressions)))
        if len(response.rows) < _API_PAGE_SIZE:
            return rows
        start_row += _API_PAGE_SIZE


def _fetch_organic_by_page(
    client: GSCClient,
    site_url: str,
    start_date: str,
    end_date: str,
    search_type: str = "web",
) -> dict[str, tuple[int, int, float]]:
    """All pages' API clicks, impressions and position for the search type (overall scope,
    AI included, as in the report's Web filter), keyed by decoded URL."""
    totals: dict[str, tuple[int, int, float]] = {}
    start_row = 0
    while True:
        body = GSCClient.build_query_body(
            start_date=start_date,
            end_date=end_date,
            dimensions=["page"],
            search_type=search_type,
            row_limit=_API_PAGE_SIZE,
            start_row=start_row,
        )
        response = client.query(site_url, body)
        for row in response.rows:
            totals[unquote(row.keys[0])] = (
                int(row.clicks),
                int(row.impressions),
                float(row.position),
            )
        if len(response.rows) < _API_PAGE_SIZE:
            return totals
        start_row += _API_PAGE_SIZE


def _lift(ai_share: float, organic_share: float) -> float | None:
    return round(ai_share / organic_share, 3) if organic_share else None


def compare_rows(
    rows: list[dict],
    organic_by_page: dict[str, tuple[int, int, float]],
    min_ai: int,
    min_organic: int,
) -> tuple[list[dict], int]:
    """Join AI page rows with organic totals; return (matched rows, unmatched count).

    Shares are computed inside the matched sample, so both sides cover the same URLs.
    """
    matched: list[dict] = []
    for row in rows:
        organic = organic_by_page.get(unquote(row["page"]))
        if not organic or not organic[1]:
            continue
        clicks, impressions, position = organic
        matched.append(
            {
                **row,
                "organic_clicks": clicks,
                "organic_impressions": impressions,
                "organic_position": round(position, 1),
                "band": _band(position),
            }
        )
    ai_total = sum(r["ai_impressions"] for r in matched)
    organic_total = sum(r["organic_impressions"] for r in matched)
    for row in matched:
        ai_share = row["ai_impressions"] / ai_total if ai_total else 0.0
        organic_share = row["organic_impressions"] / organic_total if organic_total else 0.0
        row["ai_share"] = f"{ai_share * 100:.3f}%"
        row["organic_share"] = f"{organic_share * 100:.3f}%"
        row["ai_lift"] = _lift(ai_share, organic_share)
        row["qualified"] = (
            row["ai_impressions"] >= min_ai and row["organic_impressions"] >= min_organic
        )
    return matched, len(rows) - len(matched)


def band_summary(matched: list[dict]) -> list[dict]:
    """AI vs organic impressions per organic position band, with the band's lift."""
    ai_total = sum(r["ai_impressions"] for r in matched)
    organic_total = sum(r["organic_impressions"] for r in matched)
    summary: list[dict] = []
    for label, _ in _BANDS:
        members = [r for r in matched if r["band"] == label]
        ai = sum(r["ai_impressions"] for r in members)
        organic = sum(r["organic_impressions"] for r in members)
        summary.append(
            {
                "band": label,
                "urls": len(members),
                "ai_impressions": ai,
                "ai_share": _pct(ai, ai_total),
                "organic_impressions": organic,
                "organic_share": _pct(organic, organic_total),
                "ai_lift": _lift(
                    ai / ai_total if ai_total else 0.0,
                    organic / organic_total if organic_total else 0.0,
                ),
            }
        )
    return summary


@click.command()
@click.argument("site_url")
@click.argument("export", required=False, type=click.Path(exists=True, path_type=Path))
@click.option(
    "--by",
    "grouping",
    type=click.Choice(sorted(_EXPORT_FILES)),
    default="page",
    help="Which export table to read (default: page). The report has no query table.",
)
@click.option(
    "--search-type",
    type=click.Choice(GENAI_TYPES),
    default="web",
    show_default=True,
    help="API mode only (no EXPORT): web (text), webMultimodal or discover.",
)
@click.option("--start-date", default=None, help="Start date (API mode, or export + --compare).")
@click.option("--end-date", default=None, help="End date (API mode, or export + --compare).")
@click.option(
    "--compare",
    is_flag=True,
    help="Join with API web by page for the same dates and add the AI lift index.",
)
@click.option(
    "--bands",
    is_flag=True,
    help="With --compare: output the per-position-band summary instead of page rows.",
)
@click.option("--min-ai", default=100, show_default=True, help="AI impressions floor.")
@click.option("--min-organic", default=1000, show_default=True, help="Organic impr. floor.")
@click.pass_context
def genai(
    ctx: click.Context,
    site_url: str,
    export: Path | None,
    grouping: str,
    search_type: str,
    start_date: str | None,
    end_date: str | None,
    compare: bool,
    bands: bool,
    min_ai: int,
    min_organic: int,
) -> None:
    """AI Overviews + AI Mode (or Discover AI) performance for SITE_URL.

    Without EXPORT the Search Analytics API is read (scope generativeAi, needs --start-date
    and --end-date). EXPORT is a downloaded report zip, its extracted folder, or one CSV from
    it. Rows carry ai_clicks and ai_ctr (exports since 2026-12-01); AI clicks are part of Web
    clicks, never add them on top.
    """
    if bands and not compare:
        raise click.UsageError("--bands needs --compare.")
    client: GSCClient | None = None
    if export is None:
        if not (start_date and end_date):
            raise click.UsageError(
                "Without EXPORT the API is read: pass --start-date and --end-date."
            )
        if compare and search_type == "discover":
            raise click.UsageError(
                "--compare needs a position and Discover has none: use web or webMultimodal."
            )
        ctx.obj["site_url"] = site_url
        client = get_client(ctx)
        try:
            rows = _fetch_genai_rows(client, site_url, grouping, start_date, end_date, search_type)
        except HttpError as err:
            raise click.ClickException(
                f"Search Analytics API error {err.status_code}: {err.reason}"
            ) from err
        if start_date < GENAI_DATA_START:
            click.echo(f"Note: AI-feature data in the API starts {GENAI_DATA_START}.", err=True)
        if not rows:
            click.echo("No AI rows: no AI-feature impressions in the window.", err=True)
    else:
        if search_type != "web":
            raise click.UsageError(
                "--search-type is for API mode; an export carries its own filter."
            )
        text, _ = _read_export_file(export, _EXPORT_FILES[grouping])
        rows = parse_genai_rows(text, grouping)
        if len(rows) >= 1000:
            click.echo(
                "Note: 1,000 rows = the export cap; the tail of the site is cut off.", err=True
            )

    if compare:
        if grouping != "page" or not (start_date and end_date):
            raise click.UsageError("--compare needs --by page plus --start-date and --end-date.")
        if client is None:
            ctx.obj["site_url"] = site_url
            client = get_client(ctx)
        organic = _fetch_organic_by_page(client, site_url, start_date, end_date, search_type)
        rows, unmatched = compare_rows(rows, organic, min_ai, min_organic)
        if unmatched:
            click.echo(
                f"Note: {unmatched} AI page(s) had no organic web impressions in the window "
                "and were left out of the shares.",
                err=True,
            )
        if bands:
            click.echo(format_output(band_summary(rows), fmt=ctx.obj["format"]))
            return

    if grouping != "date":
        rows.sort(key=lambda r: r["ai_impressions"], reverse=True)
    click.echo(format_output(rows, fmt=ctx.obj["format"]))
