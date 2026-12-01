"""Application orchestration service for currency conversion."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Callable, Union
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from currency_converter.cache import RateCache
from currency_converter.converter import convert as convert_decimal
from currency_converter.models import (
    BnmParseError,
    ConversionError,
    ConversionRequest,
    ConversionResult,
    NetworkError,
    RateTable,
    SavedRateResponse,
    UnusableSourceError,
)
from currency_converter.parser import parse_bnm_xml
from currency_converter.provider import BnmHttpProvider, RateProvider


def _default_now() -> datetime:
    """Return current timezone-aware datetime in Europe/Chisinau or OS local zone."""
    try:
        tz = ZoneInfo("Europe/Chisinau")
        return datetime.now(tz)
    except ZoneInfoNotFoundError:
        return datetime.now().astimezone()


def get_today() -> date:
    """Resolve 'today' in Europe/Chisinau if zoneinfo data exists, else OS local date."""
    return _default_now().date()


@dataclass(frozen=True)
class SuccessOutcome:
    """Successful conversion outcome with provenance details."""

    result: ConversionResult
    rate_table: RateTable
    source: str
    explanation: str | None = None
    weekend_note: str | None = None


@dataclass(frozen=True)
class CacheOfferOutcome:
    """Live rates could not be used, but a valid saved response can be offered."""

    saved: SavedRateResponse
    message: str
    reason: str


@dataclass(frozen=True)
class NoRatesOutcome:
    """No live or cached rates are available to perform conversion."""

    message: str
    reason: str


@dataclass(frozen=True)
class ErrorOutcome:
    """Typed failure outcome carrying a user-facing Russian explanation."""

    message: str


ServiceOutcome = Union[SuccessOutcome, CacheOfferOutcome, NoRatesOutcome, ErrorOutcome]


class CurrencyConverterService:
    """Coordinates rate retrieval, parsing, durable caching, and conversion."""

    def __init__(
        self,
        provider: RateProvider | None = None,
        cache: RateCache | None = None,
        today_fn: Callable[[], date] | None = None,
        now_fn: Callable[[], datetime] | None = None,
    ) -> None:
        self._provider: RateProvider = provider or BnmHttpProvider()
        self._cache: RateCache = cache if cache is not None else RateCache()
        self._today_fn: Callable[[], date] = today_fn or get_today
        self._now_fn: Callable[[], datetime] = now_fn or _default_now

    def today(self) -> date:
        """Return the resolved current calendar date."""
        return self._today_fn()

    def load_cached_rate_table(self) -> tuple[SavedRateResponse, RateTable] | None:
        """Load and parse the saved response if a valid cache exists."""
        saved = self._cache.load()
        if saved is None:
            return None
        try:
            rate_table = parse_bnm_xml(saved.response_xml)
        except BnmParseError:
            return None
        return saved, rate_table

    def fetch_rates(self, rate_date: date | None = None) -> RateTable:
        """Fetch, parse, and cache a usable RateTable for rate_date (defaults to today)."""
        target_date = rate_date or self.today()
        xml_text = self._provider.fetch(target_date)
        rate_table = parse_bnm_xml(xml_text)
        self._save_cache(xml_text, rate_table.rate_date)
        return rate_table

    def _save_cache(self, xml_text: str, rate_date: date) -> None:
        saved = SavedRateResponse(
            response_xml=xml_text,
            fetched_at=self._now_fn(),
            rate_date=rate_date,
        )
        self._cache.save(saved)

    def _unavailable_outcome(self, reason: str, detail: str) -> ServiceOutcome:
        saved = self._cache.load()
        if saved is not None:
            rate_date_str = saved.rate_date.strftime("%d.%m.%Y")
            fetched_str = saved.fetched_at.strftime("%d.%m.%Y")
            return CacheOfferOutcome(
                saved=saved,
                reason=reason,
                message=(
                    f"{detail} Доступны сохранённые курсы на дату {rate_date_str} "
                    f"(загружены {fetched_str}). Использовать сохранённые курсы?"
                ),
            )
        return NoRatesOutcome(
            reason=reason,
            message=f"{detail} Сохранённые курсы отсутствуют, конвертация невозможна.",
        )

    def convert(self, request: ConversionRequest) -> ServiceOutcome:
        """Fetch live rates for request.requested_date, cache on success, or offer cache."""
        try:
            xml_text = self._provider.fetch(request.requested_date)
            rate_table = parse_bnm_xml(xml_text)
        except NetworkError:
            return self._unavailable_outcome(
                reason="network_error",
                detail="Актуальные курсы БНМ недоступны: отсутствует подключение к сети или превышено время ожидания.",
            )
        except (UnusableSourceError, BnmParseError) as exc:
            return self._unavailable_outcome(
                reason="unusable_response",
                detail=f"Не удалось получить пригодные курсы БНМ ({exc}).",
            )

        self._save_cache(xml_text, rate_table.rate_date)

        try:
            result = convert_decimal(request, rate_table, status="live")
        except ConversionError as exc:
            return ErrorOutcome(message=str(exc))

        return SuccessOutcome(
            result=result,
            rate_table=rate_table,
            source=rate_table.source,
        )

    def convert_with_cache(
        self,
        request: ConversionRequest,
        saved: SavedRateResponse | None = None,
    ) -> ServiceOutcome:
        """Perform conversion using an explicitly accepted saved rate response."""
        record = saved or self._cache.load()
        if record is None:
            return NoRatesOutcome(
                reason="no_cache",
                message="Сохранённые курсы отсутствуют.",
            )

        try:
            rate_table = parse_bnm_xml(record.response_xml)
        except BnmParseError:
            return NoRatesOutcome(
                reason="corrupt_cache",
                message="Сохранённые курсы повреждены и не могут быть использованы.",
            )

        fetched_str = record.fetched_at.strftime("%d.%m.%Y")
        rate_date_str = rate_table.rate_date.strftime("%d.%m.%Y")
        status = f"cached (fetched on {fetched_str})"

        try:
            result = convert_decimal(request, rate_table, status=status)
        except ConversionError as exc:
            return ErrorOutcome(message=str(exc))

        return SuccessOutcome(
            result=result,
            rate_table=rate_table,
            source=rate_table.source,
            explanation=(
                f"Использованы сохранённые курсы БНМ на {rate_date_str} "
                f"(загружены {fetched_str}) по вашему подтверждению."
            ),
        )
