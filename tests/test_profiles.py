"""Tests for profile resolution: explicit name, site-URL match, then ``default``."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

import gsc.auth
import gsc.cli.sites
from gsc.auth import resolve_profile
from gsc.cli.main import cli
from gsc.models import SearchAnalyticsResponse

CONFIG = """\
profiles:
  default:
    auth_type: oauth2
    credentials: /tokens/default.json
    sites: []
  client-acme:
    auth_type: service_account
    credentials: /keys/acme-sa.json
    sites: ["https://www.acme.com/", "sc-domain:acme.com"]
"""


@pytest.fixture
def config_path(tmp_path: Path) -> Path:
    path = tmp_path / "config.yaml"
    path.write_text(CONFIG, encoding="utf-8")
    return path


def test_site_url_in_profile_sites_selects_that_profile(config_path: Path) -> None:
    profile = resolve_profile(site_url="sc-domain:acme.com", config_path=config_path)
    assert profile is not None
    assert profile.name == "client-acme"
    assert profile.auth_type == "service_account"
    assert profile.credentials == "/keys/acme-sa.json"


def test_unknown_site_falls_back_to_default(config_path: Path) -> None:
    profile = resolve_profile(site_url="https://www.other.bg/", config_path=config_path)
    assert profile is not None and profile.name == "default"


def test_site_match_is_exact_so_missing_trailing_slash_falls_back(config_path: Path) -> None:
    profile = resolve_profile(site_url="https://www.acme.com", config_path=config_path)
    assert profile is not None and profile.name == "default"


def test_explicit_name_beats_site_match(config_path: Path) -> None:
    profile = resolve_profile(
        name="default", site_url="https://www.acme.com/", config_path=config_path
    )
    assert profile is not None and profile.name == "default"


def test_unknown_explicit_name_does_not_fall_back(config_path: Path) -> None:
    site = "sc-domain:acme.com"
    found = resolve_profile(name="client-acme", site_url=site, config_path=config_path)
    assert found is not None and found.name == "client-acme"
    assert resolve_profile(name="typo", site_url=site, config_path=config_path) is None


def test_no_config_file_resolves_to_nothing(config_path: Path, tmp_path: Path) -> None:
    site = "sc-domain:acme.com"
    found = resolve_profile(site_url=site, config_path=config_path)
    assert found is not None and found.name == "client-acme"
    assert resolve_profile(site_url=site, config_path=tmp_path / "none.yaml") is None


class _FakeClient:
    """Stands in for ``GSCClient``: records the call, returns one row."""

    calls: list[tuple[str, dict]] = []

    def __init__(self, credentials: str) -> None:
        self.credentials = credentials

    def query(self, site_url: str, body: dict) -> SearchAnalyticsResponse:
        _FakeClient.calls.append((self.credentials, body))
        return SearchAnalyticsResponse.from_api(
            {
                "rows": [
                    {
                        "keys": ["running shoes"],
                        "clicks": 7,
                        "impressions": 350,
                        "ctr": 0.02,
                        "position": 4.26,
                    }
                ]
            }
        )


@pytest.fixture
def cli_env(config_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, dict]]:
    """Point the CLI at the test config and replace Google auth and the API client."""
    monkeypatch.setattr(gsc.auth, "CONFIG_PATH", config_path)
    monkeypatch.setattr(gsc.cli.sites, "get_credentials", lambda p, writable=False: p.name)
    monkeypatch.setattr(gsc.cli.sites, "GSCClient", _FakeClient)
    monkeypatch.delenv("GSC_PROFILE", raising=False)
    _FakeClient.calls = []
    return _FakeClient.calls


QUERY_ARGS = [
    "--format",
    "json",
    "query",
    "https://www.acme.com/",
    "--start-date",
    "2026-10-01",
    "--end-date",
    "2026-10-24",
    "-d",
    "query",
    "--filter",
    "query contains running shoes",
    "--filter",
    "country equals bgr",
]


def test_query_command_auto_detects_profile_and_and_combines_filters(
    cli_env: list[tuple[str, dict]],
) -> None:
    result = CliRunner().invoke(cli, QUERY_ARGS)
    assert result.exit_code == 0, result.output

    [(profile_name, body)] = cli_env
    assert profile_name == "client-acme"
    assert body["dimensionFilterGroups"] == [
        {
            "groupType": "and",
            "filters": [
                {"dimension": "query", "operator": "contains", "expression": "running shoes"},
                {"dimension": "country", "operator": "equals", "expression": "bgr"},
            ],
        }
    ]
    assert json.loads(result.output) == [
        {
            "query": "running shoes",
            "clicks": 7,
            "impressions": 350,
            "ctr": "2.00%",
            "position": 4.3,
            "ctr_value": 0.02,
        }
    ]


def test_gsc_profile_env_overrides_site_match(
    cli_env: list[tuple[str, dict]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GSC_PROFILE", "default")
    result = CliRunner().invoke(cli, QUERY_ARGS)
    assert result.exit_code == 0, result.output
    assert [name for name, _ in cli_env] == ["default"]


def test_unknown_profile_flag_stops_with_a_clear_error(cli_env: list[tuple[str, dict]]) -> None:
    ok = CliRunner().invoke(cli, ["--profile", "default", *QUERY_ARGS])
    assert ok.exit_code == 0, ok.output
    assert [name for name, _ in cli_env] == ["default"]

    result = CliRunner().invoke(cli, ["--profile", "typo", *QUERY_ARGS])
    assert result.exit_code != 0
    assert "No matching auth profile" in result.output
    assert len(cli_env) == 1


def test_malformed_filter_fails_before_any_api_call(cli_env: list[tuple[str, dict]]) -> None:
    args = [a if a != "country equals bgr" else "country" for a in QUERY_ARGS]
    result = CliRunner().invoke(cli, args)
    assert result.exit_code != 0
    assert "dimension operator expression" in result.output
    assert cli_env == []
