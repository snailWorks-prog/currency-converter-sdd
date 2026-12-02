"""Offline unit tests for amount and date validation (T024, T028)."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfoNotFoundError

import pytest

from currency_converter.models import MAX_AMOUNT, ValidationError
from currency_converter.validation import get_today, parse_amount, parse_requested_date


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


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("01.12.2026", date(2026, 12, 1)),
        (" 27.11.2026 ", date(2026, 11, 27)),
        ("29.02.2024", date(2024, 2, 29)),
        ("01.01.2026", date(2026, 1, 1)),
    ],
)
def test_parse_requested_date_accepts_valid_non_future_dates(
    raw: str, expected: date
) -> None:
    assert parse_requested_date(raw, today=date(2026, 12, 1)) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "2026-12-01",
        "1.12.2026",
        "01/12/2026",
        "not-a-date",
        "31.02.2026",
        "29.02.2025",
        "31.04.2026",
        "00.01.2026",
        "01.13.2026",
        "02.12.2026",
        "15.06.2027",
    ],
)
def test_parse_requested_date_rejects_malformed_impossible_and_future_dates(
    raw: str,
) -> None:
    with pytest.raises(ValidationError) as exc_info:
        parse_requested_date(raw, today=date(2026, 12, 1))
    assert str(exc_info.value)


def test_get_today_uses_chisinau_when_available_and_falls_back_to_os_date(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeZoneInfo:
        def __init__(self, key: str) -> None:
            assert key == "Europe/Chisinau"

    class FakeLocalDateTime:
        @staticmethod
        def astimezone() -> datetime:
            return datetime(2026, 12, 1, 23, 45, tzinfo=timezone.utc)

    class FakeDateTime:
        @staticmethod
        def now(tz: object = None) -> object:
            if tz is None:
                return FakeLocalDateTime()
            return datetime(2026, 12, 2, 0, 15, tzinfo=timezone.utc)

    monkeypatch.setattr("currency_converter.validation.ZoneInfo", FakeZoneInfo)
    monkeypatch.setattr("currency_converter.validation.datetime", FakeDateTime)
    assert get_today() == date(2026, 12, 2)

    def missing_zone(key: str) -> object:
        raise ZoneInfoNotFoundError(key)

    monkeypatch.setattr("currency_converter.validation.ZoneInfo", missing_zone)
    assert get_today() == date(2026, 12, 1)
