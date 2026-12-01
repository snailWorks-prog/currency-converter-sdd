"""Input parsing and validation for amounts and requested dates."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re

from currency_converter.models import MAX_AMOUNT, ValidationError

_AMOUNT_PATTERN = re.compile(r"^(?:\d+(?:[.,]\d+)?|[.,]\d+)$")
_SPECIAL_NONFINITE = {
    "nan",
    "+nan",
    "-nan",
    "snan",
    "+snan",
    "-snan",
    "inf",
    "+inf",
    "-inf",
    "infinity",
    "+infinity",
    "-infinity",
}


def parse_amount(raw_text: str) -> Decimal:
    """Parse and validate a user-entered monetary amount.

    Accepts a positive finite decimal value with at most one '.' or ','
    separator, no grouping separators, and value <= MAX_AMOUNT.
    """
    if not isinstance(raw_text, str):
        raise ValidationError("Введите сумму.")

    text = raw_text.strip()
    if not text:
        raise ValidationError("Введите сумму.")

    lowered = text.lower()
    if lowered in _SPECIAL_NONFINITE:
        raise ValidationError("Введите корректное конечное положительное число.")

    if "." in text and "," in text:
        raise ValidationError(
            "Нельзя использовать одновременно точку и запятую. Укажите один десятичный разделитель."
        )

    if text.count(".") > 1 or text.count(",") > 1:
        raise ValidationError(
            "Допустим только один десятичный разделитель без разделителей разрядов."
        )

    if text.startswith("-"):
        raise ValidationError("Сумма должна быть больше нуля.")

    if not _AMOUNT_PATTERN.fullmatch(text):
        raise ValidationError(
            "Некорректный формат суммы. Используйте только цифры и одну точку или запятую."
        )

    normalized = text.replace(",", ".")
    try:
        amount = Decimal(normalized)
    except InvalidOperation as exc:
        raise ValidationError("Некорректное числовое значение суммы.") from exc

    if not amount.is_finite():
        raise ValidationError("Введите корректное конечное число.")
    if amount <= 0:
        raise ValidationError("Сумма должна быть больше нуля.")
    if amount > MAX_AMOUNT:
        raise ValidationError("Сумма не должна превышать 999 999 999 999,99.")

    return amount
