"""Offline unit tests for decimal currency conversion arithmetic (T023)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from currency_converter.converter import convert, format_amount, format_effective_rate
from currency_converter.models import (
    ConversionError,
    ConversionRequest,
    Rate,
    RateTable,
)


def test_mdl_as_source_and_target(weekday_table: RateTable) -> None:
    d = weekday_table.rate_date

    res_from_mdl = convert(ConversionRequest(Decimal("100.00"), "MDL", "EUR", d), weekday_table)
    # 100.00 / 20.1312 = 4.9674137... -> 4.97
    assert res_from_mdl.amount == Decimal("4.97")
    assert res_from_mdl.rate_date == date(2026, 11, 27)
    assert res_from_mdl.status == "live"

    res_to_mdl = convert(ConversionRequest(Decimal("100.00"), "EUR", "MDL", d), weekday_table)
    # 100.00 * 20.1312 = 2013.12
    assert res_to_mdl.amount == Decimal("2013.12")
    assert format_effective_rate(res_to_mdl.rate) == "20.1312"


def test_foreign_cross_rate_through_mdl(weekday_table: RateTable) -> None:
    d = weekday_table.rate_date

    res = convert(ConversionRequest(Decimal("100.00"), "EUR", "USD", d), weekday_table)
    # 100 * 20.1312 / 18.3536 = 109.6852933... -> 109.69
    assert res.amount == Decimal("109.69")
    # 20.1312 / 18.3536 = 1.0968529... -> 1.09685 (6 significant digits)
    assert format_effective_rate(res.rate) == "1.09685"


def test_nominal_other_than_one(weekday_table: RateTable) -> None:
    d = weekday_table.rate_date

    # HUF: Nominal=100, Value=5.4089 -> 0.054089 MDL per 1 HUF
    res_huf = convert(ConversionRequest(Decimal("1000"), "HUF", "MDL", d), weekday_table)
    assert res_huf.amount == Decimal("54.09")

    # ALL: Nominal=10, Value=2.2437 -> 0.22437 MDL per 1 ALL
    # 100 ALL -> EUR: 22.437 / 20.1312 = 1.1145386... -> 1.11
    res_all_eur = convert(ConversionRequest(Decimal("100"), "ALL", "EUR", d), weekday_table)
    assert res_all_eur.amount == Decimal("1.11")


def test_same_currency_conversion(weekday_table: RateTable) -> None:
    d = weekday_table.rate_date

    res_eur = convert(ConversionRequest(Decimal("12.345"), "EUR", "EUR", d), weekday_table)
    assert res_eur.amount == Decimal("12.35")
    assert res_eur.rate == Decimal("1")
    assert format_effective_rate(res_eur.rate) == "1"

    res_mdl = convert(ConversionRequest(Decimal("50"), "MDL", "MDL", d), weekday_table)
    assert res_mdl.amount == Decimal("50.00")
    assert res_mdl.rate == Decimal("1")


def test_half_up_rounding_and_sub_cent_result(weekday_table: RateTable) -> None:
    custom_table = RateTable(
        rate_date=date(2026, 11, 27),
        rates={
            "AAA": Rate(code="AAA", nominal=Decimal("1"), value=Decimal("2.005")),
            "BBB": Rate(code="BBB", nominal=Decimal("1"), value=Decimal("2.015")),
        },
    )

    assert convert(ConversionRequest(Decimal("1"), "AAA", "MDL", custom_table.rate_date), custom_table).amount == Decimal("2.01")
    assert convert(ConversionRequest(Decimal("1"), "BBB", "MDL", custom_table.rate_date), custom_table).amount == Decimal("2.02")
    assert convert(ConversionRequest(Decimal("0.005"), "MDL", "MDL", custom_table.rate_date), custom_table).amount == Decimal("0.01")
    assert convert(ConversionRequest(Decimal("0.004"), "MDL", "MDL", custom_table.rate_date), custom_table).amount == Decimal("0.00")

    tiny = convert(
        ConversionRequest(Decimal("0.0001"), "RUB", "EUR", weekday_table.rate_date),
        weekday_table,
    )
    assert tiny.amount == Decimal("0.00")
    assert format_amount(tiny.amount) == "0.00"


def test_unknown_currency_raises_conversion_error(weekday_table: RateTable) -> None:
    with pytest.raises(ConversionError):
        convert(ConversionRequest(Decimal("10"), "ZZZ", "MDL", weekday_table.rate_date), weekday_table)


@pytest.mark.parametrize("amount_str", ["10.00", "123.45", "10000.00"])
@pytest.mark.parametrize(
    ("from_code", "to_code"),
    [
        ("MDL", "EUR"),
        ("EUR", "MDL"),
        ("EUR", "USD"),
        ("USD", "EUR"),
    ],
)
def test_round_trip_within_sc003_tolerance(
    weekday_table: RateTable,
    amount_str: str,
    from_code: str,
    to_code: str,
) -> None:
    original = Decimal(amount_str)
    d = weekday_table.rate_date

    first = convert(ConversionRequest(original, from_code, to_code, d), weekday_table)
    second = convert(ConversionRequest(first.amount, to_code, from_code, d), weekday_table)

    unit_a = (
        Decimal("1")
        if from_code == "MDL"
        else weekday_table.rates[from_code].value / weekday_table.rates[from_code].nominal
    )
    unit_b = (
        Decimal("1")
        if to_code == "MDL"
        else weekday_table.rates[to_code].value / weekday_table.rates[to_code].nominal
    )
    return_rate = unit_b / unit_a
    tolerance = Decimal("0.005") * (Decimal("1") + return_rate)

    diff = abs(second.amount - original)
    assert diff <= tolerance
    if return_rate <= Decimal("1"):
        assert diff <= Decimal("0.01")
