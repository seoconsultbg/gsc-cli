"""``gsc genai`` without an export: AI rows from the API (scope generativeAi, 2026-12-09)."""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from gsc.cli import genai as genai_module
from gsc.cli.main import cli
from gsc.models import SearchAnalyticsResponse

SITE = "https://www.example.com/"
AI = {
    "rows": [
        {"keys": ["https://www.example.com/a"], "clicks": 30, "impressions": 3000, "ctr": 0.01},
        {"keys": ["https://www.example.com/b"], "clicks": 10, "impressions": 1000, "ctr": 0.01},
    ]
}
OVERALL = {
    "rows": [
        {
            "keys": ["https://www.example.com/a"],
            "clicks": 100,
            "impressions": 10000,
            "ctr": 0.01,
            "position": 5.0,
        },
        {
            "keys": ["https://www.example.com/b"],
            "clicks": 300,
            "impressions": 30000,
            "ctr": 0.01,
            "position": 2.0,
        },
    ]
}


class _ScopeClient:
    """Answers AI rows for scope generativeAi and overall rows otherwise."""

    def __init__(self) -> None:
        self.bodies: list[dict] = []

    def query(self, site_url: str, body: dict) -> SearchAnalyticsResponse:
        self.bodies.append(body)
        payload = AI if body.get("scope") == "generativeAi" else OVERALL
        return SearchAnalyticsResponse.from_api(payload)


def _run(monkeypatch: pytest.MonkeyPatch, client: _ScopeClient, *args: str):
    monkeypatch.setattr(genai_module, "get_client", lambda ctx: client)
    return CliRunner().invoke(cli, ["--format", "json", "genai", SITE, *args])


def test_api_mode_reads_ai_rows_and_computes_lift(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _ScopeClient()
    result = _run(
        monkeypatch,
        client,
        "--compare",
        "--start-date",
        "2026-11-01",
        "--end-date",
        "2026-11-30",
        "--min-ai",
        "1",
        "--min-organic",
        "1",
    )
    assert result.exit_code == 0, result.output
    assert client.bodies[0]["scope"] == "generativeAi"
    assert client.bodies[0]["dimensions"] == ["page"]
    assert client.bodies[0]["type"] == "web"
    assert "scope" not in client.bodies[1]
    rows = json.loads(result.stdout)
    assert [r["page"] for r in rows] == ["https://www.example.com/a", "https://www.example.com/b"]
    # a: 75% of AI impressions vs 25% organic -> 3.0; b: 25% vs 75% -> 0.333.
    assert rows[0]["ai_clicks"] == 30 and rows[0]["ai_ctr"] == "1.00%"
    assert rows[0]["ai_lift"] == 3.0
    assert rows[1]["ai_lift"] == 0.333
    assert rows[1]["band"] == "1-3" and rows[0]["band"] == "4-10"


def test_api_mode_needs_dates(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _ScopeClient()
    result = _run(monkeypatch, client)
    assert result.exit_code == 2
    assert "pass --start-date and --end-date" in result.output
    assert client.bodies == []


def test_discover_has_no_position_so_compare_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = _ScopeClient()
    result = _run(
        monkeypatch,
        client,
        "--search-type",
        "discover",
        "--compare",
        "--start-date",
        "2026-11-01",
        "--end-date",
        "2026-11-30",
    )
    assert result.exit_code == 2
    assert "Discover has none" in result.output
    assert client.bodies == []
