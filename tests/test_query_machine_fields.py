"""``gsc query`` JSON rows carry a numeric CTR and a decoded page URL; table output does not."""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from gsc.cli import query as query_module
from gsc.cli.main import cli
from gsc.models import SearchAnalyticsResponse

ENCODED = "https://www.example.com/%D1%80%D0%B5%D0%BC%D0%BE%D0%BD%D1%82-%D0%BD%D0%B0-%D0%BF%D0%BE%D0%BA%D1%80%D0%B8%D0%B2/"
DECODED = "https://www.example.com/ремонт-на-покрив/"
PAYLOAD = {
    "rows": [
        {"keys": [ENCODED], "clicks": 173, "impressions": 5545, "ctr": 0.0312, "position": 4.26},
    ],
}


class _FakeClient:
    def query(self, site_url: str, body: dict) -> SearchAnalyticsResponse:
        return SearchAnalyticsResponse.from_api(PAYLOAD)


def _run(monkeypatch: pytest.MonkeyPatch, fmt: str):
    monkeypatch.setattr(query_module, "get_client", lambda ctx: _FakeClient())
    return CliRunner().invoke(
        cli,
        [
            "--format",
            fmt,
            "query",
            "https://www.example.com/",
            "--start-date",
            "2026-11-01",
            "--end-date",
            "2026-11-20",
            "-d",
            "page",
        ],
    )


def test_json_row_has_numeric_ctr_and_decoded_page(monkeypatch: pytest.MonkeyPatch) -> None:
    result = _run(monkeypatch, "json")
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == [
        {
            "page": ENCODED,
            "clicks": 173,
            "impressions": 5545,
            "ctr": "3.12%",
            "position": 4.3,
            "ctr_value": 0.0312,
            "page_decoded": DECODED,
        }
    ]


def test_table_output_keeps_the_human_columns_only(monkeypatch: pytest.MonkeyPatch) -> None:
    result = _run(monkeypatch, "table")
    assert result.exit_code == 0, result.output
    assert "3.12%" in result.stdout
    assert "ctr_value" not in result.stdout
    assert "page_decoded" not in result.stdout
