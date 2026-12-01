"""``gsc inspect``: the extra URL Inspection fields and the ``--urls-file`` batch mode."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from gsc.cli import inspect_cmd
from gsc.cli.main import cli
from gsc.models import InspectionResult

SITE = "https://www.example.com/"

FULL_PAYLOAD = {
    "inspectionResult": {
        "inspectionResultLink": "https://search.google.com/search-console/inspect?id=1",
        "indexStatusResult": {
            "verdict": "PASS",
            "coverageState": "Submitted and indexed",
            "robotsTxtState": "ALLOWED",
            "indexingState": "INDEXING_ALLOWED",
            "pageFetchState": "SUCCESSFUL",
            "googleCanonical": "https://www.example.com/a",
            "userCanonical": "https://www.example.com/a",
            "lastCrawlTime": "2026-11-08T10:00:00Z",
            "crawledAs": "MOBILE",
            "sitemap": ["https://www.example.com/sitemap.xml", "https://www.example.com/s2.xml"],
            "referringUrls": ["https://www.example.com/", "https://other.example.org/post"],
        },
        "richResultsResult": {
            "verdict": "PASS",
            "detectedItems": [
                {"richResultType": "Breadcrumbs", "items": [{"name": "Unnamed item"}]},
                {
                    "richResultType": "FAQ",
                    "items": [
                        {
                            "name": "Q1",
                            "issues": [
                                {"issueMessage": 'Missing field "name"', "severity": "WARNING"}
                            ],
                        }
                    ],
                },
            ],
        },
    }
}

MINIMAL_PAYLOAD = {
    "inspectionResult": {
        "inspectionResultLink": "https://search.google.com/search-console/inspect?id=2",
        "indexStatusResult": {"verdict": "NEUTRAL", "coverageState": "Excluded by 'noindex' tag"},
    }
}


class _HttpError(Exception):
    """Stand-in for googleapiclient's HttpError: carries ``resp.status``."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.resp = type("Resp", (), {"status": status})()


class _FakeClient:
    def __init__(self, outcomes: dict[str, object] | None = None) -> None:
        self.outcomes = outcomes or {}
        self.calls: list[str] = []

    def inspect_url(self, site_url: str, inspection_url: str) -> InspectionResult:
        self.calls.append(inspection_url)
        outcome = self.outcomes.get(inspection_url, FULL_PAYLOAD)
        if isinstance(outcome, Exception):
            raise outcome
        return InspectionResult.from_api(outcome)


def _invoke(monkeypatch: pytest.MonkeyPatch, client: _FakeClient, args: list[str]):
    monkeypatch.setattr(inspect_cmd, "get_client", lambda ctx: client)
    monkeypatch.setattr(inspect_cmd, "_sleep", lambda seconds: None)
    return CliRunner().invoke(cli, args)


def _urls_file(tmp_path: Path, text: str) -> str:
    path = tmp_path / "urls.txt"
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_single_url_json_has_the_new_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    args = ["--format", "json", "inspect", SITE, "https://www.example.com/a"]
    result = _invoke(monkeypatch, _FakeClient(), args)
    assert result.exit_code == 0, result.output
    out = json.loads(result.stdout)
    assert out["verdict"] == "PASS"
    assert out["coverage_state"] == "Submitted and indexed"
    assert out["last_crawl_time"] == "2026-11-08T10:00:00Z"
    assert out["crawled_as"] == "MOBILE"
    assert out["sitemaps"] == [
        "https://www.example.com/sitemap.xml",
        "https://www.example.com/s2.xml",
    ]
    assert out["referring_urls"] == ["https://www.example.com/", "https://other.example.org/post"]
    assert out["rich_results_verdict"] == "PASS"
    assert out["rich_results"] == [
        {"rich_result_type": "Breadcrumbs", "name": "Unnamed item", "issues": []},
        {
            "rich_result_type": "FAQ",
            "name": "Q1",
            "issues": [{"severity": "WARNING", "message": 'Missing field "name"'}],
        },
    ]


def test_single_url_csv_joins_lists_on_one_line(monkeypatch: pytest.MonkeyPatch) -> None:
    args = ["--format", "csv", "inspect", SITE, "https://www.example.com/a"]
    result = _invoke(monkeypatch, _FakeClient(), args)
    assert result.exit_code == 0, result.output
    lines = result.stdout.strip().splitlines()
    assert len(lines) == 2
    assert "https://www.example.com/sitemap.xml | https://www.example.com/s2.xml" in lines[1]
    assert 'Breadcrumbs: Unnamed item; FAQ: Q1 [WARNING: Missing field ""name""]' in lines[1]


def test_missing_rich_results_give_empty_values(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _FakeClient({"https://www.example.com/b": MINIMAL_PAYLOAD})
    args = ["--format", "json", "inspect", SITE, "https://www.example.com/b"]
    result = _invoke(monkeypatch, client, args)
    out = json.loads(result.stdout)
    assert out["verdict"] == "NEUTRAL"
    assert out["crawled_as"] == ""
    assert out["sitemaps"] == []
    assert out["rich_results_verdict"] == ""
    assert out["rich_results"] == []


def test_batch_skips_comments_and_duplicates_and_keeps_going_after_an_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    urls = _urls_file(
        tmp_path,
        "# money pages\nhttps://www.example.com/a\n\nhttps://www.example.com/x\n"
        "https://www.example.com/a\nhttps://www.example.com/b\n",
    )
    client = _FakeClient(
        {
            "https://www.example.com/x": _HttpError(500, "Internal error"),
            "https://www.example.com/b": MINIMAL_PAYLOAD,
        }
    )
    result = _invoke(
        monkeypatch, client, ["--format", "json", "inspect", SITE, "--urls-file", urls]
    )
    assert result.exit_code == 0, result.output
    rows = json.loads(result.stdout)
    assert [(r["url"], r["status"]) for r in rows] == [
        ("https://www.example.com/a", "ok"),
        ("https://www.example.com/x", "error"),
        ("https://www.example.com/b", "ok"),
    ]
    assert rows[1]["error"] == "Internal error"
    assert rows[1]["sitemaps"] == []
    assert rows[0]["crawled_as"] == "MOBILE"
    assert rows[2]["coverage_state"] == "Excluded by 'noindex' tag"
    assert client.calls == [
        "https://www.example.com/a",
        "https://www.example.com/x",
        "https://www.example.com/b",
    ]
    assert "Inspected 3 of 3 URLs: 2 ok, 1 errors, 0 skipped." in result.stderr
    assert "1 duplicate line(s) ignored." in result.stderr


def test_batch_stops_at_the_run_cap(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    urls = _urls_file(
        tmp_path,
        "https://www.example.com/1\nhttps://www.example.com/2\nhttps://www.example.com/3\n",
    )
    client = _FakeClient()
    args = ["--format", "json", "inspect", SITE, "--urls-file", urls, "--max-urls", "2"]
    result = _invoke(monkeypatch, client, args)
    rows = json.loads(result.stdout)
    assert [r["status"] for r in rows] == ["ok", "ok", "skipped"]
    assert rows[2]["error"] == "run cap of 2 reached"
    assert len(client.calls) == 2
    assert "Inspected 2 of 3 URLs: 2 ok, 0 errors, 1 skipped." in result.stderr
    assert "2,000 inspections per property per day" in result.stderr


def test_batch_stops_on_quota_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    urls = _urls_file(
        tmp_path,
        "https://www.example.com/1\nhttps://www.example.com/2\nhttps://www.example.com/3\n",
    )
    client = _FakeClient({"https://www.example.com/2": _HttpError(429, "Quota exceeded")})
    result = _invoke(
        monkeypatch, client, ["--format", "json", "inspect", SITE, "--urls-file", urls]
    )
    rows = json.loads(result.stdout)
    assert [r["status"] for r in rows] == ["ok", "skipped", "skipped"]
    assert rows[2]["error"] == "quota exhausted (HTTP 429)"
    assert client.calls == ["https://www.example.com/1", "https://www.example.com/2"]
    assert "Inspected 1 of 3 URLs: 1 ok, 0 errors, 2 skipped." in result.stderr


def test_batch_waits_when_the_per_minute_limit_is_full(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    now = [0.0]
    sleeps: list[float] = []

    def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        now[0] += seconds

    urls = _urls_file(tmp_path, "".join(f"https://www.example.com/{i}\n" for i in range(7)))
    monkeypatch.setattr(inspect_cmd, "get_client", lambda ctx: _FakeClient())
    monkeypatch.setattr(inspect_cmd, "PER_MINUTE_LIMIT", 3)
    monkeypatch.setattr(inspect_cmd, "_clock", lambda: now[0])
    monkeypatch.setattr(inspect_cmd, "_sleep", fake_sleep)
    result = CliRunner().invoke(cli, ["--format", "json", "inspect", SITE, "--urls-file", urls])
    assert result.exit_code == 0, result.output
    assert sleeps == [60.0, 60.0]
    assert len(json.loads(result.stdout)) == 7


@pytest.mark.parametrize(
    "extra",
    [[], ["https://www.example.com/a", "--urls-file", "PLACEHOLDER"]],
)
def test_url_and_urls_file_are_mutually_exclusive(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, extra: list[str]
) -> None:
    urls = _urls_file(tmp_path, "https://www.example.com/a\n")
    args = ["inspect", SITE, *[urls if a == "PLACEHOLDER" else a for a in extra]]
    result = _invoke(monkeypatch, _FakeClient(), args)
    assert result.exit_code == 2
    assert "Give either INSPECTION_URL or --urls-file, not both." in result.output
