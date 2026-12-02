"""Offline unit tests for CurrencyConverterService (T027, T030)."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from currency_converter.cache import RateCache
from currency_converter.models import (
    BNM_SOURCE,
    ConversionRequest,
    NetworkError,
    SavedRateResponse,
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
