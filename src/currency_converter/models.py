"""Canonical domain models and typed exceptions for Currency Converter."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

BNM_SOURCE = "Национальный банк Молдовы (BNM)"
BASE_CURRENCY = "MDL"
BASE_CURRENCY_NAME = "Молдавский лей"
MAX_AMOUNT = Decimal("999999999999.99")
FALLBACK_MAX_DAYS = 10


class CurrencyConverterError(Exception):
    """Base exception for domain, parsing, provider, and validation errors."""


class ValidationError(CurrencyConverterError):
    """Raised when user-supplied amount or date input is invalid."""


class BnmParseError(CurrencyConverterError):
    """Raised when a BNM XML payload is empty, malformed, or lacks usable data."""


class UnusableSourceError(CurrencyConverterError):
    """Raised when the rate source returns an HTTP error or unusable payload."""


class NetworkError(CurrencyConverterError):
    """Raised on transport/network failure distinct from HTTP responses."""


class ConversionError(CurrencyConverterError):
    """Raised when a requested currency is unavailable for conversion."""


@dataclass(frozen=True)
class Rate:
    """Represents one BNM currency entry."""

    code: str
    nominal: Decimal
    value: Decimal
    name: str = field(default="", compare=False)

    @property
    def unit_rate(self) -> Decimal:
        """Return the MDL exchange rate for one unit of this currency."""
        return self.value / self.nominal


@dataclass(frozen=True)
class RateTable:
    """Represents a successfully parsed and usable BNM response."""

    rate_date: date
    rates: dict[str, Rate]
    source: str = BNM_SOURCE


@dataclass(frozen=True)
class ConversionRequest:
    """Represents the user's submitted conversion request."""

    amount: Decimal
    from_code: str
    to_code: str
    requested_date: date


@dataclass(frozen=True)
class ConversionResult:
    """Represents a computed amount and its provenance."""

    amount: Decimal
    rate: Decimal
    rate_date: date
    status: str


@dataclass(frozen=True)
class SavedRateResponse:
    """Represents the single restart-persistent cache entry."""

    response_xml: str
    fetched_at: datetime
    rate_date: date
