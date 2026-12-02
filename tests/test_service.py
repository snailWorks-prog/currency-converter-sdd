"""Offline unit tests for CurrencyConverterService (T027, T030)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from currency_converter.cache import RateCache
from currency_converter.models import (
    BNM_SOURCE,
    ConversionRequest,
    NetworkError,
    SavedRateResponse,
    UnusableSourceError,
)
from currency_converter.service import (
    CacheOfferOutcome,
    CurrencyConverterService,
    NoRatesOutcome,
    SuccessOutcome,
)
from tests.conftest import FIXED_NOW, FIXED_TODAY, FakeProvider


def test_network_failure_without_cache_returns_no_rates(temp_cache: RateCache) -> None:
    provider = FakeProvider({FIXED_TODAY: NetworkError("offline")})
    service = CurrencyConverterService(
        provider=provider,
        cache=temp_cache,
        today_fn=lambda: FIXED_TODAY,
        now_fn=lambda: FIXED_NOW,
    )

    outcome = service.convert(ConversionRequest(Decimal("100"), "EUR", "MDL", FIXED_TODAY))

    assert isinstance(outcome, NoRatesOutcome)
    assert outcome.reason == "network_error"
    assert provider.calls == [FIXED_TODAY]


def test_network_failure_with_cache_offers_saved_rates_and_requires_acceptance(
    temp_cache: RateCache, weekday_xml: str
) -> None:
    saved_time = datetime(2026, 11, 27, 15, 0, tzinfo=timezone.utc)
    temp_cache.save(
        SavedRateResponse(
            response_xml=weekday_xml,
            fetched_at=saved_time,
            rate_date=date(2026, 11, 27),
        )
    )
    provider = FakeProvider({FIXED_TODAY: NetworkError("offline")})
    service = CurrencyConverterService(
        provider=provider,
        cache=temp_cache,
        today_fn=lambda: FIXED_TODAY,
        now_fn=lambda: FIXED_NOW,
    )
    request = ConversionRequest(Decimal("10.00"), "EUR", "MDL", FIXED_TODAY)

    outcome = service.convert(request)

    assert isinstance(outcome, CacheOfferOutcome)
    assert outcome.saved.rate_date == date(2026, 11, 27)
    assert "27.11.2026" in outcome.message
    assert provider.calls == [FIXED_TODAY]

    accepted = service.convert_with_cache(request, outcome.saved)
    assert isinstance(accepted, SuccessOutcome)
    assert accepted.result.amount == Decimal("201.31")
    assert accepted.result.rate_date == date(2026, 11, 27)
    assert accepted.result.status == "cached (fetched on 27.11.2026)"
    assert accepted.source == BNM_SOURCE
    assert accepted.explanation and "27.11.2026" in accepted.explanation


def test_live_success_persists_cache_across_service_restart(
    temp_cache: RateCache, weekday_xml: str
) -> None:
    fetch_time = datetime(2026, 11, 27, 11, 45, tzinfo=timezone.utc)
    online_service = CurrencyConverterService(
        provider=FakeProvider({date(2026, 11, 27): weekday_xml}),
        cache=temp_cache,
        today_fn=lambda: date(2026, 11, 27),
        now_fn=lambda: fetch_time,
    )
    live_outcome = online_service.convert(
        ConversionRequest(Decimal("100.00"), "EUR", "MDL", date(2026, 11, 27))
    )
    assert isinstance(live_outcome, SuccessOutcome)
    assert live_outcome.result.status == "live"

    # Restart offline using the same cache path
    restarted_cache = RateCache(temp_cache.path)
    offline_service = CurrencyConverterService(
        provider=FakeProvider({FIXED_TODAY: NetworkError("offline")}),
        cache=restarted_cache,
        today_fn=lambda: FIXED_TODAY,
        now_fn=lambda: FIXED_NOW,
    )
    req = ConversionRequest(Decimal("100.00"), "EUR", "MDL", FIXED_TODAY)
    offer = offline_service.convert(req)
    assert isinstance(offer, CacheOfferOutcome)

    cached_outcome = offline_service.convert_with_cache(req, offer.saved)
    assert isinstance(cached_outcome, SuccessOutcome)
    assert cached_outcome.result.rate_date == date(2026, 11, 27)
    assert cached_outcome.result.status == "cached (fetched on 27.11.2026)"


def test_unusable_response_does_not_overwrite_last_successful_cache(
    temp_cache: RateCache, weekday_xml: str
) -> None:
    initial = SavedRateResponse(
        response_xml=weekday_xml,
        fetched_at=datetime(2026, 11, 27, 9, 0, tzinfo=timezone.utc),
        rate_date=date(2026, 11, 27),
    )
    temp_cache.save(initial)

    bad_provider = FakeProvider({FIXED_TODAY: "<ValCurs Date='01.12.2026'/>"})
    service = CurrencyConverterService(
        provider=bad_provider,
        cache=temp_cache,
        today_fn=lambda: FIXED_TODAY,
        now_fn=lambda: FIXED_NOW,
    )

    outcome = service.convert(ConversionRequest(Decimal("50"), "EUR", "MDL", FIXED_TODAY))

    assert isinstance(outcome, CacheOfferOutcome)
    assert temp_cache.load() == initial


@pytest.mark.parametrize(
    "bad_response",
    [
        UnusableSourceError("HTTP 404"),
        "",
        "<ValCurs Date='28.11.2026'><Valute>",
        "<ValCurs><Valute><CharCode>EUR</CharCode><Nominal>1</Nominal><Name>Euro</Name><Value>20.0</Value></Valute></ValCurs>",
        "<ValCurs Date='31.02.2026'><Valute><CharCode>EUR</CharCode><Nominal>1</Nominal><Name>Euro</Name><Value>20.0</Value></Valute></ValCurs>",
        "<ValCurs Date='28.11.2026'/>",
        "<ValCurs Date='28.11.2026'><Valute><CharCode>EUR</CharCode><Nominal>0</Nominal><Name>Euro</Name><Value>20.0</Value></Valute></ValCurs>",
    ],
)
def test_fallback_searches_descending_for_unusable_responses(
    temp_cache: RateCache,
    weekday_xml: str,
    bad_response: str | Exception,
) -> None:
    requested = date(2026, 11, 28)
    used_date = date(2026, 11, 27)
    provider = FakeProvider({requested: bad_response, used_date: weekday_xml})
    service = CurrencyConverterService(
        provider=provider,
        cache=temp_cache,
        today_fn=lambda: FIXED_TODAY,
        now_fn=lambda: FIXED_NOW,
    )

    outcome = service.convert(ConversionRequest(Decimal("100.00"), "EUR", "MDL", requested))

    assert isinstance(outcome, SuccessOutcome)
    assert provider.calls == [requested, used_date]
    assert outcome.result.rate_date == used_date
    assert outcome.result.status == "fallback date used (27.11.2026 instead of 28.11.2026)"
    assert outcome.explanation is not None
    assert "28.11.2026" in outcome.explanation and "27.11.2026" in outcome.explanation
    assert outcome.weekend_note is None
    saved = temp_cache.load()
    assert saved is not None and saved.rate_date == used_date


def test_fallback_succeeds_at_tenth_earlier_day_in_descending_order(
    temp_cache: RateCache, holiday_xml: str
) -> None:
    requested = date(2026, 1, 11)
    tenth_earlier = date(2026, 1, 1)
    responses: dict[date, str | Exception] = {
        requested - timedelta(days=offset): UnusableSourceError("HTTP 404")
        for offset in range(0, 10)
    }
    responses[tenth_earlier] = holiday_xml

    provider = FakeProvider(responses)
    service = CurrencyConverterService(
        provider=provider,
        cache=temp_cache,
        today_fn=lambda: FIXED_TODAY,
        now_fn=lambda: FIXED_NOW,
    )

    outcome = service.convert(ConversionRequest(Decimal("10.00"), "EUR", "MDL", requested))

    expected_calls = [requested - timedelta(days=offset) for offset in range(0, 11)]
    assert provider.calls == expected_calls
    assert isinstance(outcome, SuccessOutcome)
    assert outcome.result.rate_date == tenth_earlier
    assert outcome.result.status == "fallback date used (01.01.2026 instead of 11.01.2026)"


def test_fallback_stops_after_ten_earlier_days_and_offers_cache_or_no_rates(
    temp_cache: RateCache, weekday_xml: str
) -> None:
    requested = date(2026, 11, 28)
    eleventh_earlier = requested - timedelta(days=11)
    provider = FakeProvider({eleventh_earlier: weekday_xml})

    service_no_cache = CurrencyConverterService(
        provider=provider,
        cache=temp_cache,
        today_fn=lambda: FIXED_TODAY,
        now_fn=lambda: FIXED_NOW,
    )
    no_rates = service_no_cache.convert(ConversionRequest(Decimal("10"), "EUR", "MDL", requested))

    expected_calls = [requested - timedelta(days=offset) for offset in range(0, 11)]
    assert provider.calls == expected_calls
    assert isinstance(no_rates, NoRatesOutcome)
    assert no_rates.reason == "fallback_exhausted"

    # Now with an existing cache: exhausted fallback offers saved rates and preserves cache
    saved_record = SavedRateResponse(
        response_xml=weekday_xml,
        fetched_at=FIXED_NOW,
        rate_date=date(2026, 11, 27),
    )
    temp_cache.save(saved_record)
    provider_with_cache = FakeProvider({eleventh_earlier: weekday_xml})
    service_with_cache = CurrencyConverterService(
        provider=provider_with_cache,
        cache=temp_cache,
        today_fn=lambda: FIXED_TODAY,
        now_fn=lambda: FIXED_NOW,
    )

    offer = service_with_cache.convert(ConversionRequest(Decimal("10"), "EUR", "MDL", requested))
    assert isinstance(offer, CacheOfferOutcome)
    assert offer.reason == "fallback_exhausted"
    assert offer.saved == saved_record
    assert temp_cache.load() == saved_record


def test_weekend_and_holiday_responses_preserve_date_and_disclose_weekend_carryover(
    temp_cache: RateCache, weekend_xml: str, holiday_xml: str
) -> None:
    weekend_date = date(2026, 11, 29)  # Sunday
    holiday_date = date(2026, 1, 1)    # Thursday public holiday
    provider = FakeProvider({weekend_date: weekend_xml, holiday_date: holiday_xml})
    service = CurrencyConverterService(
        provider=provider,
        cache=temp_cache,
        today_fn=lambda: FIXED_TODAY,
        now_fn=lambda: FIXED_NOW,
    )

    weekend_outcome = service.convert(ConversionRequest(Decimal("100"), "EUR", "MDL", weekend_date))
    assert isinstance(weekend_outcome, SuccessOutcome)
    assert weekend_outcome.result.rate_date == weekend_date
    assert weekend_outcome.result.status == "live"
    assert weekend_outcome.weekend_note is not None
    assert "выходного" in weekend_outcome.weekend_note.lower()

    holiday_outcome = service.convert(ConversionRequest(Decimal("100"), "EUR", "MDL", holiday_date))
    assert isinstance(holiday_outcome, SuccessOutcome)
    assert holiday_outcome.result.rate_date == holiday_date
    assert holiday_outcome.result.status == "live"
    assert holiday_outcome.weekend_note is None
