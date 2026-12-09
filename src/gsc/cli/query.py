"""``gsc query`` command and the filter-string parser."""

from __future__ import annotations

from urllib.parse import unquote

import click
from googleapiclient.errors import HttpError

from ..client import GSCClient
from ..formatters import format_output
from .sites import get_client

# Google's branded / non-branded split (Search Analytics API, 2026-11-16).
BRANDED_DIMENSION = "brandedClassification"
BRANDED_DATA_START = "2026-02-21"

# Generative AI performance in the API (Search Central blog and API reference, 2026-12-09).
GENAI_SCOPE = "generativeAi"
GENAI_DATA_START = "2026-05-18"
GENAI_TYPES = ("web", "webMultimodal", "discover")
# Checked on a live property 2026-12-09: the API answers HTTP 400 for these with the AI scope.
GENAI_BLOCKED_DIMENSIONS = ("query", "searchAppearance", BRANDED_DIMENSION)


def parse_filter(filter_str: str) -> dict:
    """Parse a ``dimension operator expression`` filter string into an API dict.

    The string is split into exactly three parts on whitespace, so the
    expression may itself contain spaces (e.g. ``query contains best shoes``).
    """
    parts = filter_str.split(None, 2)
    if len(parts) != 3:
        raise click.BadParameter(
            f"Filter must be 'dimension operator expression', got: {filter_str!r}"
        )
    dimension, operator, expression = parts
    return {
        "dimension": dimension,
        "operator": operator,
        "expression": expression,
    }


@click.command()
@click.argument("site_url")
@click.option("--start-date", required=True, help="Start date (YYYY-MM-DD).")
@click.option("--end-date", required=True, help="End date (YYYY-MM-DD).")
@click.option(
    "--dimensions",
    "-d",
    default="",
    help=(
        "Comma-separated dimensions (query,page,country,device,date,hour,"
        "searchAppearance,brandedClassification)."
    ),
)
@click.option(
    "--search-type",
    default=None,
    help="Search type: web, image, video, news, discover, googleNews, webMultimodal.",
)
@click.option(
    "--scope",
    type=click.Choice(["overall", GENAI_SCOPE], case_sensitive=False),
    default=None,
    help=(
        "overall (Google's default, AI features included) or generativeAi: AI Overviews and "
        "AI Mode (or Discover AI) only, clicks/impressions/CTR, no position, from 2026-05-18."
    ),
)
@click.option(
    "--filter",
    "filters",
    multiple=True,
    help=(
        "Filter as 'dimension operator expression'. Repeatable. Brand split: "
        "'brandedClassification equals BRANDED' (or NON_BRANDED)."
    ),
)
@click.option(
    "--aggregation", "aggregation_type", default=None, help="auto, byPage, or byProperty."
)
@click.option("--row-limit", type=int, default=1000, help="Max rows (1-25000).")
@click.option("--start-row", type=int, default=0, help="Pagination start row.")
@click.option(
    "--data-state",
    default=None,
    help="all (include fresh) or final (default Google behaviour).",
)
@click.pass_context
def query(
    ctx: click.Context,
    site_url: str,
    start_date: str,
    end_date: str,
    dimensions: str,
    search_type: str | None,
    scope: str | None,
    filters: tuple[str, ...],
    aggregation_type: str | None,
    row_limit: int,
    start_row: int,
    data_state: str | None,
) -> None:
    """Query Search Analytics for SITE_URL."""
    ctx.obj["site_url"] = site_url
    dimension_list = [d.strip() for d in dimensions.split(",") if d.strip()]
    parsed_filters = [parse_filter(f) for f in filters]

    uses_branded = BRANDED_DIMENSION in dimension_list or any(
        f["dimension"] == BRANDED_DIMENSION for f in parsed_filters
    )
    if uses_branded and any(f["dimension"] == "query" for f in parsed_filters):
        # The API answers HTTP 400; stop before spending a request on it.
        raise click.UsageError(
            "brandedClassification cannot be combined with a query filter in one request. "
            "Drop the query filter (group by query instead), or split brand with a "
            "'query includingRegex' filter."
        )

    if scope == GENAI_SCOPE:
        _check_genai_request(search_type, dimension_list, parsed_filters)

    client = get_client(ctx)

    body = GSCClient.build_query_body(
        start_date=start_date,
        end_date=end_date,
        dimensions=dimension_list or None,
        search_type=search_type,
        scope=scope,
        filters=parsed_filters or None,
        aggregation_type=aggregation_type,
        row_limit=row_limit,
        start_row=start_row,
        data_state=data_state,
    )

    try:
        response = client.query(site_url, body)
    except HttpError as err:
        raise click.ClickException(
            f"Search Analytics API error {err.status_code}: {err.reason}"
        ) from err
    machine = ctx.obj["format"] == "json"
    rows = [_format_row(row, dimension_list, machine=machine) for row in response.rows]
    click.echo(format_output(rows, fmt=ctx.obj["format"]))
    if uses_branded and not rows:
        # Google returns empty rows, not an error, for properties without the split.
        click.echo(
            "No rows for brandedClassification: data starts "
            f"{BRANDED_DATA_START} and exists only for top-level properties with "
            "enough query volume.",
            err=True,
        )
    if scope == GENAI_SCOPE:
        if start_date < GENAI_DATA_START:
            click.echo(f"Note: AI-feature data in the API starts {GENAI_DATA_START}.", err=True)
        if not rows:
            # Google sends no rows, not zeros, when a property had no AI impressions.
            click.echo(
                "No rows for --scope generativeAi: no AI-feature impressions in the window.",
                err=True,
            )
    if response.first_incomplete_date:
        # stderr keeps stdout parseable for skills that read the JSON rows.
        click.echo(
            f"firstIncompleteDate: {response.first_incomplete_date} "
            "(the last complete day is the day before)",
            err=True,
        )


def _check_genai_request(
    search_type: str | None, dimensions: list[str], filters: list[dict]
) -> None:
    """Stop requests the API refuses with the AI scope before they spend a call."""
    if search_type and search_type not in GENAI_TYPES:
        raise click.UsageError(
            f"--scope generativeAi works only with --search-type {', '.join(GENAI_TYPES)}."
        )
    blocked = [d for d in dimensions if d in GENAI_BLOCKED_DIMENSIONS]
    if blocked:
        raise click.UsageError(
            f"--scope generativeAi cannot be grouped by {', '.join(blocked)}: Google gives no "
            "query or search-appearance rows and no brand split for AI features. Use page, "
            "country, device, date or hour."
        )
    if any(f["dimension"] == BRANDED_DIMENSION for f in filters):
        raise click.UsageError("--scope generativeAi cannot be filtered by brandedClassification.")


def _format_row(row, dimensions: list[str], machine: bool = False) -> dict:
    """One output row. ``machine`` (JSON output) adds fields a script can use as they are.

    ``ctr`` stays the human string ("3.12%") for compatibility; ``ctr_value`` is the API's own
    fraction (0.0312), so nobody has to parse a percent string. ``page_decoded`` is the page URL
    with percent-encoding removed: GSC returns Cyrillic paths encoded, a sitemap or a CMS export
    usually has them decoded, and comparing the two raw has already led to a page read as 0/0.
    """
    out: dict = {}
    for name, value in zip(dimensions, row.keys):
        out[name] = value
    out["clicks"] = int(row.clicks)
    out["impressions"] = int(row.impressions)
    out["ctr"] = f"{row.ctr * 100:.2f}%"
    if row.position is not None:
        # Absent for Discover, Google News and --scope generativeAi: never a fake 0.0.
        out["position"] = round(row.position, 1)
    if machine:
        out["ctr_value"] = round(float(row.ctr), 6)
        if "page" in out:
            out["page_decoded"] = unquote(out["page"])
    return out
