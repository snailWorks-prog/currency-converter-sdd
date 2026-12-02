"""Offline unit tests for BNM XML parsing (T022)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from currency_converter.models import BNM_SOURCE, BnmParseError
from currency_converter.parser import parse_bnm_xml


def test_parse_weekday_fixture(weekday_xml: str) -> None:
    table = parse_bnm_xml(weekday_xml)

    assert table.rate_date == date(2026, 11, 27)
    assert table.source == BNM_SOURCE
    assert len(table.rates) == 40
    assert "MDL" not in table.rates
    assert table.rates["EUR"].nominal == Decimal("1")
    assert table.rates["EUR"].value == Decimal("20.1312")
    assert table.rates["EUR"].name == "Euro"
    assert table.rates["USD"].value == Decimal("18.3536")
    assert table.rates["HUF"].nominal == Decimal("100")
    assert table.rates["HUF"].value == Decimal("5.4089")


def test_parse_weekend_fixture_preserves_response_date(weekend_xml: str) -> None:
    table = parse_bnm_xml(weekend_xml)

    assert table.rate_date == date(2026, 11, 29)
    assert len(table.rates) == 40
    assert table.rates["EUR"].value == Decimal("20.1312")


def test_parse_holiday_fixture(holiday_xml: str) -> None:
    table = parse_bnm_xml(holiday_xml)

    assert table.rate_date == date(2026, 1, 1)
    assert len(table.rates) == 40
    assert table.rates["EUR"].value == Decimal("19.7597")
    assert table.rates["USD"].value == Decimal("16.7925")


@pytest.mark.parametrize(
    "payload",
    [
        "",
        "   \n\t  ",
        "<ValCurs Date='27.11.2026'><Valute><CharCode>EUR</CharCode>",
        "<Rates Date='27.11.2026'><Valute><CharCode>EUR</CharCode><Nominal>1</Nominal><Name>Euro</Name><Value>20.0</Value></Valute></Rates>",
        "<ValCurs name='Official'><Valute><CharCode>EUR</CharCode><Nominal>1</Nominal><Name>Euro</Name><Value>20.0</Value></Valute></ValCurs>",
        "<ValCurs Date=''><Valute><CharCode>EUR</CharCode><Nominal>1</Nominal><Name>Euro</Name><Value>20.0</Value></Valute></ValCurs>",
        "<ValCurs Date='2026-11-27'><Valute><CharCode>EUR</CharCode><Nominal>1</Nominal><Name>Euro</Name><Value>20.0</Value></Valute></ValCurs>",
        "<ValCurs Date='1.1.2026'><Valute><CharCode>EUR</CharCode><Nominal>1</Nominal><Name>Euro</Name><Value>20.0</Value></Valute></ValCurs>",
        "<ValCurs Date='31.02.2026'><Valute><CharCode>EUR</CharCode><Nominal>1</Nominal><Name>Euro</Name><Value>20.0</Value></Valute></ValCurs>",
        "<ValCurs Date='27.11.2026'/>",
    ],
)
def test_parse_rejects_unusable_xml_structure(payload: str) -> None:
    with pytest.raises(BnmParseError):
        parse_bnm_xml(payload)


def test_parse_rejects_when_all_valute_entries_are_unusable() -> None:
    xml_text = """<?xml version="1.0" encoding="UTF-8"?>
<ValCurs Date="27.11.2026">
  <Valute><CharCode></CharCode><Nominal>1</Nominal><Name>Empty Code</Name><Value>10.0</Value></Valute>
  <Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Name></Name><Value>18.0</Value></Valute>
  <Valute><CharCode>RUB</CharCode><Nominal>0</Nominal><Name>Ruble</Name><Value>0.2</Value></Valute>
  <Valute><CharCode>RON</CharCode><Nominal>-1</Nominal><Name>Leu</Name><Value>3.7</Value></Valute>
  <Valute><CharCode>GBP</CharCode><Nominal>1</Nominal><Name>Pound</Name><Value>0</Value></Valute>
  <Valute><CharCode>CHF</CharCode><Nominal>1</Nominal><Name>Franc</Name><Value>-21.5</Value></Valute>
  <Valute><CharCode>JPY</CharCode><Nominal>abc</Nominal><Name>Yen</Name><Value>11.5</Value></Valute>
  <Valute><CharCode>CAD</CharCode><Nominal>1</Nominal><Name>Dollar</Name><Value>NaN</Value></Valute>
  <Valute><CharCode>AUD</CharCode><Nominal>1</Nominal><Name>Dollar</Name><Value>Infinity</Value></Valute>
</ValCurs>"""
    with pytest.raises(BnmParseError):
        parse_bnm_xml(xml_text)


def test_parse_excludes_unusable_entries_but_keeps_usable_ones() -> None:
    xml_text = """<?xml version="1.0" encoding="UTF-8"?>
<ValCurs Date="27.11.2026">
  <Valute><CharCode>BAD</CharCode><Nominal>0</Nominal><Name>Broken</Name><Value>1.0</Value></Valute>
  <Valute><CharCode>eur</CharCode><Nominal>1</Nominal><Name>Euro</Name><Value>20.1312</Value></Valute>
</ValCurs>"""
    table = parse_bnm_xml(xml_text)

    assert list(table.rates.keys()) == ["EUR"]
    assert table.rates["EUR"].value == Decimal("20.1312")
