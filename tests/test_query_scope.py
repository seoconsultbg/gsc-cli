"""``gsc query --scope generativeAi`` and platform properties (Search Console API, 2026-12-09)."""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from gsc.cli import query as query_module
from gsc.cli import sites as sites_module
from gsc.cli.main import cli
from gsc.models import SearchAnalyticsResponse, Site

SITE = "https://www.example.com/"
# Shape of a live answer (seoconsult.bg, 2026-12-09): the AI scope carries no position.
AI_PAYLOAD = {
    "rows": [
        {
            "keys": ["https://www.example.com/guide"],
            "clicks": 420,
            "impressions": 12500,
            "ctr": 0.0336,
        },
        {
            "keys": ["https://www.example.com/overview"],
            "clicks": 185,
            "impressions": 5000,
            "ctr": 0.037,
        },
    ],
    "responseAggregationType": "byPage",
}


class _RecordingClient:
    def __init__(self, payload: dict | None = None) -> None:
        self.payload = payload or {"rows": []}
        self.bodies: list[dict] = []

    def query(self, site_url: str, body: dict) -> SearchAnalyticsResponse:
        self.bodies.append(body)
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
            "2026-11-01",
            "--end-date",
            "2026-11-30",
            *args,
        ],
    )


def test_ai_scope_is_sent_and_rows_have_no_fake_position(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = _RecordingClient(AI_PAYLOAD)
    result = _run(monkeypatch, client, "--scope", "GENERATIVEAI", "-d", "page")
    assert result.exit_code == 0, result.output
    assert client.bodies[0]["scope"] == "generativeAi"
    assert client.bodies[0]["dimensions"] == ["page"]
    rows = json.loads(result.stdout)
    assert rows[0] == {
        "page": "https://www.example.com/guide",
        "clicks": 420,
        "impressions": 12500,
        "ctr": "3.36%",
        "ctr_value": 0.0336,
        "page_decoded": "https://www.example.com/guide",
    }
    assert "position" not in rows[1]
    assert result.stderr == ""


def test_without_scope_the_body_has_no_scope_and_position_stays(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "rows": [
            {
                "keys": ["2026-11-01"],
                "clicks": 7,
                "impressions": 900,
                "ctr": 0.0078,
                "position": 9.34,
            }
        ]
    }
    client = _RecordingClient(payload)
    result = _run(monkeypatch, client, "-d", "date")
    assert result.exit_code == 0, result.output
    assert "scope" not in client.bodies[0]
    assert json.loads(result.stdout)[0]["position"] == 9.3


def test_discover_rows_without_position_no_longer_show_zero(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {"rows": [{"keys": ["2026-11-01"], "clicks": 3, "impressions": 40, "ctr": 0.075}]}
    client = _RecordingClient(payload)
    result = _run(monkeypatch, client, "--search-type", "discover", "-d", "date")
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == [
        {"date": "2026-11-01", "clicks": 3, "impressions": 40, "ctr": "7.50%", "ctr_value": 0.075}
    ]


@pytest.mark.parametrize(
    "args, message",
    [
        (("-d", "query"), "cannot be grouped by query"),
        (("-d", "page,brandedClassification"), "cannot be grouped by brandedClassification"),
        (("--filter", "brandedClassification equals BRANDED"), "cannot be filtered by"),
        (("--search-type", "image"), "works only with --search-type web, webMultimodal"),
    ],
)
def test_requests_the_api_refuses_stop_before_a_call(
    monkeypatch: pytest.MonkeyPatch, args: tuple[str, ...], message: str
) -> None:
    client = _RecordingClient(AI_PAYLOAD)
    result = _run(monkeypatch, client, "--scope", "generativeAi", *args)
    assert result.exit_code == 2
    assert message in result.output
    assert client.bodies == []


def test_empty_ai_answer_and_early_start_are_explained_on_stderr(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = _RecordingClient({"rows": []})
    monkeypatch.setattr(query_module, "get_client", lambda ctx: client)
    result = CliRunner().invoke(
        cli,
        [
            "--format",
            "json",
            "query",
            SITE,
            "--start-date",
            "2026-05-01",
            "--end-date",
            "2026-05-31",
            "--scope",
            "generativeAi",
        ],
    )
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == []
    assert "starts 2026-05-18" in result.stderr
    assert "no AI-feature impressions" in result.stderr


def test_sites_list_shows_platform_and_handle(monkeypatch: pytest.MonkeyPatch) -> None:
    entries = [
        {
            "siteUrl": "sc-creator-profile:youtube.com/channel/abc",
            "permissionLevel": "siteOwner",
            "platformProperty": {"platform": "youtube", "handle": "examplechannel"},
        },
        {"siteUrl": SITE, "permissionLevel": "siteOwner"},
    ]

    class _Client:
        def list_sites(self) -> list[Site]:
            return [Site.from_api(e) for e in entries]

    monkeypatch.setattr(sites_module, "get_client", lambda ctx: _Client())
    result = CliRunner().invoke(cli, ["--format", "json", "sites", "list"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == [
        {
            "site_url": "sc-creator-profile:youtube.com/channel/abc",
            "permission_level": "siteOwner",
            "platform": "youtube",
            "handle": "examplechannel",
        },
        {"site_url": SITE, "permission_level": "siteOwner", "platform": "", "handle": ""},
    ]
