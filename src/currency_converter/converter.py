"""Decimal currency conversion arithmetic and display formatting."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP, localcontext

from currency_converter.models import (
    BASE_CURRENCY,
    ConversionError,
    ConversionRequest,
    ConversionResult,
    RateTable,
)

_TWO_PLACES = Decimal("0.01")


def get_unit_rate(rate_table: RateTable, code: str) -> Decimal:
    """Return the MDL rate for one unit of the given currency code."""
    normalized = code.strip().upper()
    if normalized == BASE_CURRENCY:
        return Decimal("1")
    entry = rate_table.rates.get(normalized)
    if entry is None:
        raise ConversionError(
            f"Валюта {normalized} отсутствует в курсе БНМ на {rate_table.rate_date.strftime('%d.%m.%Y')}."
        )
    return entry.value / entry.nominal


def convert(
    request: ConversionRequest,
    rate_table: RateTable,
    status: str = "live",
) -> ConversionResult:
    """Convert request.amount from source currency to target currency using Decimal arithmetic."""
    from_code = request.from_code.strip().upper()
    to_code = request.to_code.strip().upper()

    r_from = get_unit_rate(rate_table, from_code)
    r_to = get_unit_rate(rate_table, to_code)

    if from_code == to_code:
        effective_rate = Decimal("1")
        raw_amount = request.amount
    else:
        effective_rate = r_from / r_to
        raw_amount = request.amount * r_from / r_to

    converted_amount = raw_amount.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)
    return ConversionResult(
        amount=converted_amount,
        rate=effective_rate,
        rate_date=rate_table.rate_date,
        status=status,
    )


def format_amount(amount: Decimal) -> str:
    """Format a quantized Decimal monetary amount to two decimal places."""
    return f"{amount.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP):.2f}"


def format_effective_rate(rate: Decimal) -> str:
    """Format an effective rate with no more than six significant decimal digits."""
    if rate == Decimal("1"):
        return "1"
    with localcontext() as ctx:
        ctx.prec = 6
        ctx.rounding = ROUND_HALF_UP
        rounded = +rate
    text = format(rounded.normalize(), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text
