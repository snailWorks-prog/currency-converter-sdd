"""Input parsing and validation for amounts and requested dates."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from currency_converter.models import MAX_AMOUNT, ValidationError

_AMOUNT_PATTERN = re.compile(r"^(?:\d+(?:[.,]\d+)?|[.,]\d+)$")
_DATE_PATTERN = re.compile(r"^\d{2}\.\d{2}\.\d{4}$")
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


def get_now() -> datetime:
    """Return current timezone-aware datetime in Europe/Chisinau or OS local zone."""
    try:
        tz = ZoneInfo("Europe/Chisinau")
        return datetime.now(tz)
    except ZoneInfoNotFoundError:
        return datetime.now().astimezone()


def get_today() -> date:
    """Resolve 'today' in Europe/Chisinau if zoneinfo data exists, else OS local date."""
    return get_now().date()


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


def parse_requested_date(raw_text: str, today: date | None = None) -> date:
    """Parse a DD.MM.YYYY date string and reject dates after resolved today."""
    if not isinstance(raw_text, str):
        raise ValidationError("Введите дату курса в формате ДД.ММ.ГГГГ.")

    text = raw_text.strip()
    if not text:
        raise ValidationError("Введите дату курса в формате ДД.ММ.ГГГГ.")

    if not _DATE_PATTERN.fullmatch(text):
        raise ValidationError("Некорректный формат даты. Используйте ДД.ММ.ГГГГ.")

    try:
        parsed_date = datetime.strptime(text, "%d.%m.%Y").date()
    except ValueError as exc:
        raise ValidationError("Указана несуществующая календарная дата.") from exc

    resolved_today = today if today is not None else get_today()
    if parsed_date > resolved_today:
        raise ValidationError(
            f"Дата не может быть позже сегодняшней ({resolved_today.strftime('%d.%m.%Y')})."
        )

    return parsed_date
