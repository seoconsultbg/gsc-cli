"""Tests for ``format_output`` in json, table and csv modes."""

from __future__ import annotations

import csv
import io
import json
from datetime import date

from gsc.formatters import format_output

ROWS = [
    {"query": "ремонт на покрив", "clicks": 12, "ctr": "3.10%"},
    {"query": "shoes, running", "clicks": 0, "ctr": "0.00%"},
]


def test_json_round_trips_rows_with_cyrillic() -> None:
    assert json.loads(format_output(ROWS, fmt="json")) == ROWS


def test_json_stringifies_values_json_cannot_hold() -> None:
    assert json.loads(format_output({"day": date(2026, 10, 24)}, fmt="json")) == {
        "day": "2026-10-24"
    }


def test_csv_has_header_and_quotes_commas() -> None:
    out = format_output(ROWS, fmt="csv")
    assert out.splitlines()[0] == "query,clicks,ctr"
    assert list(csv.DictReader(io.StringIO(out))) == [
        {"query": "ремонт на покрив", "clicks": "12", "ctr": "3.10%"},
        {"query": "shoes, running", "clicks": "0", "ctr": "0.00%"},
    ]


def test_csv_header_is_union_of_keys_in_first_seen_order() -> None:
    out = format_output([{"a": 1, "b": 2}, {"b": 3, "c": 4}], fmt="csv")
    assert out.splitlines() == ["a,b,c", "1,2,", ",3,4"]


def test_single_dict_becomes_one_row() -> None:
    assert format_output({"site": "sc-domain:x.bg", "level": "owner"}, fmt="csv").splitlines() == [
        "site,level",
        "sc-domain:x.bg,owner",
    ]


def test_table_shows_headers_and_every_value() -> None:
    lines = format_output(ROWS, fmt="table").splitlines()
    assert lines[0].split() == ["query", "clicks", "ctr"]
    assert set(lines[1]) <= {"-", " "}
    assert "ремонт на покрив" in lines[2] and "12" in lines[2] and "3.10%" in lines[2]
    assert "shoes, running" in lines[3] and "0.00%" in lines[3]


def test_empty_input_per_format() -> None:
    assert format_output([], fmt="table") == "No data."
    assert format_output(None, fmt="table") == "No data."
    assert format_output([], fmt="csv") == ""
    assert format_output([], fmt="json") == "[]"
