"""Tests for ``parse_filter`` and the ``--filter`` path of ``gsc query``."""

from __future__ import annotations

import click
import pytest

from gsc.cli.query import parse_filter


def test_filter_splits_into_dimension_operator_expression() -> None:
    assert parse_filter("page equals https://x.bg/a") == {
        "dimension": "page",
        "operator": "equals",
        "expression": "https://x.bg/a",
    }


def test_filter_expression_keeps_its_spaces() -> None:
    assert parse_filter("query contains best running shoes") == {
        "dimension": "query",
        "operator": "contains",
        "expression": "best running shoes",
    }


def test_filter_ignores_extra_whitespace_between_parts() -> None:
    assert parse_filter("  country   equals   bgr") == {
        "dimension": "country",
        "operator": "equals",
        "expression": "bgr",
    }


def test_filter_keeps_cyrillic_and_regex_expressions() -> None:
    assert parse_filter("query includingRegex ^ремонт (на )?покрив")["expression"] == (
        "^ремонт (на )?покрив"
    )


@pytest.mark.parametrize("bad", ["", "query", "query contains", "   "])
def test_filter_with_fewer_than_three_parts_is_rejected(bad: str) -> None:
    with pytest.raises(click.BadParameter, match="dimension operator expression"):
        parse_filter(bad)
