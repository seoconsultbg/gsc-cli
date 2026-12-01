"""``gsc query`` with Google's branded split and the API types added on 2026-11-16."""

from __future__ import annotations

import json

import httplib2
import pytest
from click.testing import CliRunner
from googleapiclient.errors import HttpError

from gsc.cli import query as query_module
from gsc.cli.main import cli
from gsc.models import SearchAnalyticsResponse

SITE = "https://www.example.com/"
BRANDED_PAYLOAD = {
    "rows": [
        {
            "keys": ["NON_BRANDED"],
            "clicks": 33762,
            "impressions": 462405,
            "ctr": 0.073,
            "position": 5.08,
        },
        {
            "keys": ["BRANDED"],
            "clicks": 9931,
            "impressions": 76233,
            "ctr": 0.1303,
            "position": 1.62,
        },
    ],
    "responseAggregationType": "byProperty",
}


class _RecordingClient:
    """Fake client that records each request body and answers with a fixed payload."""

    def __init__(self, payload: dict | None = None, error: Exception | None = None) -> None:
        self.payload = payload or {"rows": []}
        self.error = error
        self.bodies: list[dict] = []

    def query(self, site_url: str, body: dict) -> SearchAnalyticsResponse:
        self.bodies.append(body)
        if self.error is not None:
            raise self.error
        return SearchAnalyticsResponse.from_api(self.payload)


def _run(monkeypatch: pytest.MonkeyPatch, client: _RecordingClient, *args: str):
    monkeypatch.setattr(query_module, "get_client", lambda ctx: client)
    return CliRunner().invoke(
        cli,
        [
            "--format",
            "json",
            "query",
            SITE,
            "--start-date",
            "2026-10-01",
            "--end-date",
            "2026-11-14",
            *args,
        ],
    )


def _http_error(status: int, message: str) -> HttpError:
    resp = httplib2.Response({"status": str(status), "reason": "Bad Request"})
    content = json.dumps({"error": {"code": status, "message": message}}).encode()
    return HttpError(resp, content, uri="https://www.googleapis.com/webmasters/v3/x")


def test_branded_dimension_reaches_the_api_and_rows_carry_the_class(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = _RecordingClient(BRANDED_PAYLOAD)
    result = _run(monkeypatch, client, "-d", "brandedClassification")
    assert result.exit_code == 0, result.output
    assert client.bodies[0]["dimensions"] == ["brandedClassification"]
    rows = json.loads(result.stdout)
    assert rows == [
        {
            "brandedClassification": "NON_BRANDED",
            "clicks": 33762,
            "impressions": 462405,
            "ctr": "7.30%",
            "position": 5.1,
            "ctr_value": 0.073,
        },
        {
            "brandedClassification": "BRANDED",
            "clicks": 9931,
            "impressions": 76233,
            "ctr": "13.03%",
            "position": 1.6,
            "ctr_value": 0.1303,
        },
    ]
    assert result.stderr == ""


def test_branded_filter_with_query_grouping_is_sent_as_an_equals_filter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "rows": [
            {
                "keys": ["dongfeng"],
                "clicks": 2316,
                "impressions": 9000,
                "ctr": 0.2573,
                "position": 1.2,
            }
        ]
    }
    client = _RecordingClient(payload)
    result = _run(
        monkeypatch, client, "-d", "query", "--filter", "brandedClassification equals BRANDED"
    )
    assert result.exit_code == 0, result.output
    assert client.bodies[0]["dimensionFilterGroups"] == [
        {
            "groupType": "and",
            "filters": [
                {
                    "dimension": "brandedClassification",
                    "operator": "equals",
                    "expression": "BRANDED",
                },
            ],
        }
    ]
    assert json.loads(result.stdout)[0]["query"] == "dongfeng"


def test_branded_with_a_query_filter_stops_before_any_api_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = _RecordingClient(BRANDED_PAYLOAD)
    result = _run(
        monkeypatch, client, "-d", "brandedClassification", "--filter", "query contains dongfeng"
    )
    assert result.exit_code == 2
    assert "cannot be combined with a query filter" in result.stderr
    assert client.bodies == []


def test_empty_branded_result_explains_eligibility_on_stderr(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = _RecordingClient({"rows": []})
    result = _run(monkeypatch, client, "-d", "brandedClassification")
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == []
    assert "data starts 2026-02-21" in result.stderr
    assert "top-level properties" in result.stderr


def test_empty_result_without_branded_has_no_note(monkeypatch: pytest.MonkeyPatch) -> None:
    result = _run(monkeypatch, _RecordingClient({"rows": []}), "-d", "page")
    assert result.exit_code == 0, result.output
    assert result.stderr == ""


def test_web_multimodal_type_is_passed_through(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _RecordingClient(
        {
            "rows": [
                {
                    "keys": ["https://www.example.com/p"],
                    "clicks": 142,
                    "impressions": 2716,
                    "ctr": 0.0523,
                    "position": 1.8,
                }
            ]
        }
    )
    result = _run(monkeypatch, client, "--search-type", "webMultimodal", "-d", "page")
    assert result.exit_code == 0, result.output
    assert client.bodies[0]["type"] == "webMultimodal"
    assert json.loads(result.stdout)[0]["impressions"] == 2716


def test_api_error_prints_googles_message_without_a_traceback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    error = _http_error(400, "Request for WEB_MULTIMODAL cannot be grouped by query")
    client = _RecordingClient(error=error)
    result = _run(monkeypatch, client, "--search-type", "webMultimodal", "-d", "query")
    assert result.exit_code == 1
    assert (
        "Search Analytics API error 400: Request for WEB_MULTIMODAL cannot be grouped by query"
        in result.stderr
    )
    assert "Traceback" not in result.output
