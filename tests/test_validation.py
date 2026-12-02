"""Offline unit tests for amount and date validation (T024, T028)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from currency_converter.models import MAX_AMOUNT, ValidationError
from currency_converter.validation import parse_amount


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1", Decimal("1")),
        ("10.50", Decimal("10.50")),
        ("10,50", Decimal("10.50")),
        (" 12.34 ", Decimal("12.34")),
        (".5", Decimal("0.5")),
        (",25", Decimal("0.25")),
        ("0.0001", Decimal("0.0001")),
        ("999999999999.99", MAX_AMOUNT),
        ("999999999999,99", MAX_AMOUNT),
    ],
)
def test_parse_amount_accepts_valid_inputs(raw: str, expected: Decimal) -> None:
    assert parse_amount(raw) == expected


def test_parse_amount_dot_and_comma_equivalence() -> None:
    assert parse_amount("123.45") == parse_amount("123,45") == Decimal("123.45")


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "\t\n",
        "abc",
        "12abc",
        "1,000.50",
        "1.000,50",
        "1,000,000",
        "1.000.000",
        "1 000",
        "1_000",
        "1e5",
        "10.",
        "10,",
        "0",
        "0.00",
        "0,0",
        "-1",
        "-0.01",
        "NaN",
        "nan",
        "sNaN",
        "inf",
        "-inf",
        "Infinity",
        "-Infinity",
        "1000000000000",
        "1000000000000.00",
        "999999999999.999",
    ],
)
def test_parse_amount_rejects_invalid_and_over_limit_inputs(raw: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        parse_amount(raw)
    assert str(exc_info.value)
