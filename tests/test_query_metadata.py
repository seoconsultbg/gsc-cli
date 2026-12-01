"""``gsc query`` keeps Google's ``metadata.firstIncompleteDate`` without changing stdout."""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from gsc.cli import query as query_module
from gsc.cli.main import cli
from gsc.models import SearchAnalyticsResponse

PAYLOAD_WITH_METADATA = {
    "rows": [
        {"keys": ["2026-11-01"], "clicks": 12, "impressions": 400, "ctr": 0.03, "position": 7.25},
        {"keys": ["2026-11-02"], "clicks": 0, "impressions": 0, "ctr": 0.0, "position": 0.0},
    ],
    "responseAggregationType": "byProperty",
    "metadata": {"firstIncompleteDate": "2026-11-03"},
}


class _FakeClient:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def query(self, site_url: str, body: dict) -> SearchAnalyticsResponse:
        return SearchAnalyticsResponse.from_api(self.payload)


def _run(monkeypatch: pytest.MonkeyPatch, payload: dict):
    monkeypatch.setattr(query_module, "get_client", lambda ctx: _FakeClient(payload))
    runner = CliRunner()
    return runner.invoke(
        cli,
        [
            "--format",
            "json",
            "query",
            "https://www.example.com/",
            "--start-date",
            "2026-11-01",
            "--end-date",
            "2026-11-03",
            "-d",
            "date",
            "--data-state",
            "all",
        ],
    )


def test_first_incomplete_date_goes_to_stderr_and_rows_stay_on_stdout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = _run(monkeypatch, PAYLOAD_WITH_METADATA)
    assert result.exit_code == 0, result.output
    rows = json.loads(result.stdout)
    assert rows[0] == {
        "date": "2026-11-01",
        "clicks": 12,
        "impressions": 400,
        "ctr": "3.00%",
        "position": 7.2,
        "ctr_value": 0.03,
    }
    assert len(rows) == 2
    assert "firstIncompleteDate: 2026-11-03" in result.stderr


def test_no_metadata_means_no_stderr_note(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {key: value for key, value in PAYLOAD_WITH_METADATA.items() if key != "metadata"}
    result = _run(monkeypatch, payload)
    assert result.exit_code == 0, result.output
    assert len(json.loads(result.stdout)) == 2
    assert "firstIncompleteDate" not in result.stderr


def test_model_reads_first_incomplete_date() -> None:
    parsed = SearchAnalyticsResponse.from_api(PAYLOAD_WITH_METADATA)
    assert parsed.first_incomplete_date == "2026-11-03"
    assert SearchAnalyticsResponse.from_api({"rows": []}).first_incomplete_date == ""
