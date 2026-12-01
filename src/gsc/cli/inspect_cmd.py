"""``gsc inspect`` command: index inspection for one URL or a list of URLs."""

from __future__ import annotations

import time
from collections import deque
from dataclasses import asdict, fields
from pathlib import Path
from typing import Any

import click

from ..formatters import format_output
from ..models import IndexStatus, InspectionResult
from .sites import get_client

# Google's per-property URL Inspection quota (Search Console API usage limits page).
DAILY_LIMIT = 2000
PER_MINUTE_LIMIT = 600
_WINDOW_SECONDS = 60.0

# Indirection so tests can replace the clock and the sleep.
_clock = time.monotonic
_sleep = time.sleep

_BATCH_KEYS = [
    "url",
    "status",
    "inspection_result_link",
    *(f.name for f in fields(IndexStatus)),
    "rich_results_verdict",
    "rich_results",
    "error",
]


def _result_row(result: InspectionResult) -> dict:
    """Flatten an inspection result into the command's output keys."""
    out: dict = {"inspection_result_link": result.inspection_result_link}
    if result.index_status is not None:
        out.update(asdict(result.index_status))
    rich = result.rich_results
    out["rich_results_verdict"] = rich.verdict if rich is not None else ""
    out["rich_results"] = [asdict(item) for item in rich.items] if rich is not None else []
    return out


def _describe_rich_item(item: dict) -> str:
    text = item["rich_result_type"]
    if item["name"]:
        text += f": {item['name']}"
    if item["issues"]:
        issues = ", ".join(f"{i['severity']}: {i['message']}" for i in item["issues"])
        text += f" [{issues}]"
    return text


def _tabular(row: dict) -> dict:
    """Join list values so table and CSV output stay one line per URL."""
    flat: dict = {}
    for key, value in row.items():
        if key == "rich_results":
            flat[key] = "; ".join(_describe_rich_item(item) for item in value)
        elif isinstance(value, list):
            flat[key] = " | ".join(str(v) for v in value)
        else:
            flat[key] = value
    return flat


def _read_urls(path: Path) -> tuple[list[str], int]:
    """Return the unique URLs in ``path`` (order kept) and the number of duplicates."""
    urls: list[str] = []
    seen: set[str] = set()
    duplicates = 0
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        url = line.strip()
        if not url or url.startswith("#"):
            continue
        if url in seen:
            duplicates += 1
            continue
        seen.add(url)
        urls.append(url)
    return urls, duplicates


def _http_status(exc: Exception) -> int | None:
    status = getattr(exc, "status_code", None) or getattr(
        getattr(exc, "resp", None), "status", None
    )
    try:
        return int(status) if status is not None else None
    except (TypeError, ValueError):
        return None


def _wait_for_slot(sent: deque[float]) -> None:
    """Block until a call fits under PER_MINUTE_LIMIT in a rolling 60-second window."""
    now = _clock()
    while sent and now - sent[0] >= _WINDOW_SECONDS:
        sent.popleft()
    if len(sent) >= PER_MINUTE_LIMIT:
        _sleep(_WINDOW_SECONDS - (now - sent[0]))
        now = _clock()
        while sent and now - sent[0] >= _WINDOW_SECONDS:
            sent.popleft()
    sent.append(now)


def _batch_row(url: str, status: str, error: str = "", result: dict | None = None) -> dict:
    row: dict[str, Any] = {key: "" for key in _BATCH_KEYS}
    for key in ("sitemaps", "referring_urls", "rich_results"):
        row[key] = []
    row.update(result or {})
    row.update({"url": url, "status": status, "error": error})
    return row


def _inspect_batch(client: Any, site_url: str, urls: list[str], max_urls: int) -> tuple[list, str]:
    """Inspect ``urls`` in order; return the rows and the reason the run stopped early."""
    rows: list[dict] = []
    sent: deque[float] = deque()
    stop_reason = ""
    for index, url in enumerate(urls):
        if not stop_reason and index >= max_urls:
            stop_reason = f"run cap of {max_urls} reached"
        if stop_reason:
            rows.append(_batch_row(url, "skipped", stop_reason))
            continue
        _wait_for_slot(sent)
        try:
            result = client.inspect_url(site_url, url)
        except Exception as exc:  # one bad URL must not abort the batch
            if _http_status(exc) == 429:
                stop_reason = "quota exhausted (HTTP 429)"
                rows.append(_batch_row(url, "skipped", stop_reason))
                continue
            rows.append(_batch_row(url, "error", str(exc).strip() or type(exc).__name__))
            continue
        rows.append(_batch_row(url, "ok", result=_result_row(result)))
    return rows, stop_reason


@click.command()
@click.argument("site_url")
@click.argument("inspection_url", required=False)
@click.option(
    "--urls-file",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="Inspect every URL in this file (one per line; blank lines and # comments ignored).",
)
@click.option(
    "--max-urls",
    type=click.IntRange(1, DAILY_LIMIT),
    default=DAILY_LIMIT,
    show_default=True,
    help="With --urls-file: inspect at most N URLs in this run. Google allows 2,000 "
    "inspections per property per day, counted across all runs.",
)
@click.pass_context
def inspect_url(
    ctx: click.Context,
    site_url: str,
    inspection_url: str | None,
    urls_file: Path | None,
    max_urls: int,
) -> None:
    """Inspect INSPECTION_URL (or every URL in --urls-file) in SITE_URL's index."""
    if (inspection_url is None) == (urls_file is None):
        raise click.UsageError("Give either INSPECTION_URL or --urls-file, not both.")
    ctx.obj["site_url"] = site_url
    fmt = ctx.obj["format"]

    if urls_file is None:
        client = get_client(ctx)
        row = _result_row(client.inspect_url(site_url, inspection_url))
        click.echo(format_output(row if fmt == "json" else _tabular(row), fmt=fmt))
        return

    urls, duplicates = _read_urls(urls_file)
    if not urls:
        raise click.ClickException(f"No URLs found in {urls_file}.")
    client = get_client(ctx)
    rows, stop_reason = _inspect_batch(client, site_url, urls, max_urls)
    shown = rows if fmt == "json" else [_tabular(row) for row in rows]
    click.echo(format_output(shown, fmt=fmt))

    counts = {s: sum(1 for r in rows if r["status"] == s) for s in ("ok", "error", "skipped")}
    summary = (
        f"Inspected {counts['ok'] + counts['error']} of {len(urls)} URLs: "
        f"{counts['ok']} ok, {counts['error']} errors, {counts['skipped']} skipped."
    )
    if duplicates:
        summary += f" {duplicates} duplicate line(s) ignored."
    if stop_reason:
        summary += (
            f" Stopped: {stop_reason}. Google allows {DAILY_LIMIT:,} inspections per property "
            "per day across all runs; rerun the skipped URLs later."
        )
    click.echo(summary, err=True)
