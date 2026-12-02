"""Shared offline fixtures and fake providers for unit tests."""

from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path
from typing import Mapping, Union

import pytest

from currency_converter.cache import RateCache
from currency_converter.models import RateTable, UnusableSourceError
from currency_converter.parser import parse_bnm_xml

FIXTURES_DIR = Path(__file__).parent / "fixtures"
FIXED_TODAY = date(2026, 12, 1)
FIXED_NOW = datetime(2026, 12, 1, 12, 30, 0, tzinfo=timezone.utc)


class FakeProvider:
    """Offline fake RateProvider returning mapped XML payloads or raising mapped errors."""

    def __init__(
        self,
        responses: Mapping[date, Union[str, Exception]],
        default_error: Exception | None = None,
    ) -> None:
        self._responses = dict(responses)
        self._default_error = default_error
        self.calls: list[date] = []

    def fetch(self, rate_date: date) -> str:
        self.calls.append(rate_date)
        if rate_date not in self._responses:
            if self._default_error is not None:
                raise self._default_error
            raise UnusableSourceError(f"HTTP 404 for {rate_date.strftime('%d.%m.%Y')}")
        outcome = self._responses[rate_date]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


@pytest.fixture
def weekday_xml() -> str:
    return (FIXTURES_DIR / "bnm-weekday.xml").read_text(encoding="utf-8")


@pytest.fixture
def weekend_xml() -> str:
    return (FIXTURES_DIR / "bnm-weekend.xml").read_text(encoding="utf-8")


@pytest.fixture
def holiday_xml() -> str:
    return (FIXTURES_DIR / "bnm-holiday.xml").read_text(encoding="utf-8")


@pytest.fixture
def weekday_table(weekday_xml: str) -> RateTable:
    return parse_bnm_xml(weekday_xml)


@pytest.fixture
def temp_cache(tmp_path: Path) -> RateCache:
    return RateCache(tmp_path / "cache.json")
