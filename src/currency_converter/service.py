"""Application orchestration service for currency conversion."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Callable, Union
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from currency_converter.converter import convert as convert_decimal
from currency_converter.models import (
    BnmParseError,
    ConversionError,
    ConversionRequest,
    ConversionResult,
    NetworkError,
    RateTable,
    UnusableSourceError,
)
from currency_converter.parser import parse_bnm_xml
from currency_converter.provider import BnmHttpProvider, RateProvider


def get_today() -> date:
    """Resolve 'today' in Europe/Chisinau if zoneinfo data exists, else OS local date."""
    try:
        tz = ZoneInfo("Europe/Chisinau")
        return datetime.now(tz).date()
    except ZoneInfoNotFoundError:
        return date.today()


@dataclass(frozen=True)
class SuccessOutcome:
    """Successful conversion outcome with provenance details."""

    result: ConversionResult
    rate_table: RateTable
    source: str
    explanation: str | None = None
    weekend_note: str | None = None


@dataclass(frozen=True)
class ErrorOutcome:
    """Typed failure outcome carrying a user-facing Russian explanation."""

    message: str


ServiceOutcome = Union[SuccessOutcome, ErrorOutcome]


class CurrencyConverterService:
    """Coordinates rate retrieval, parsing, and decimal currency conversion."""

    def __init__(
        self,
        provider: RateProvider | None = None,
        today_fn: Callable[[], date] | None = None,
    ) -> None:
        self._provider: RateProvider = provider or BnmHttpProvider()
        self._today_fn: Callable[[], date] = today_fn or get_today

    def today(self) -> date:
        """Return the resolved current calendar date."""
        return self._today_fn()

    def fetch_rates(self, rate_date: date | None = None) -> RateTable:
        """Fetch and parse a usable RateTable for rate_date (defaults to today)."""
        target_date = rate_date or self.today()
        xml_text = self._provider.fetch(target_date)
        return parse_bnm_xml(xml_text)

    def convert(self, request: ConversionRequest) -> ServiceOutcome:
        """Fetch live rates for request.requested_date and compute conversion."""
        try:
            xml_text = self._provider.fetch(request.requested_date)
            rate_table = parse_bnm_xml(xml_text)
            result = convert_decimal(request, rate_table, status="live")
        except (NetworkError, UnusableSourceError, BnmParseError, ConversionError) as exc:
            return ErrorOutcome(message=str(exc))

        return SuccessOutcome(
            result=result,
            rate_table=rate_table,
            source=rate_table.source,
        )
