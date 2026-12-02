"""Parser for official National Bank of Moldova (BNM) XML exchange rates."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import re
import xml.etree.ElementTree as ET

from currency_converter.models import BNM_SOURCE, BnmParseError, Rate, RateTable

_DATE_PATTERN = re.compile(r"^\d{2}\.\d{2}\.\d{4}$")
_DECIMAL_PATTERN = re.compile(r"^[+-]?\d+(?:\.\d+)?$")


def _parse_bnm_date(raw_date: str | None) -> date:
    if not raw_date:
        raise BnmParseError("В ответе БНМ отсутствует атрибут Date.")
    text = raw_date.strip()
    if not _DATE_PATTERN.fullmatch(text):
        raise BnmParseError(f"Некорректный формат даты в ответе БНМ: {text!r}.")
    try:
        return datetime.strptime(text, "%d.%m.%Y").date()
    except ValueError as exc:
        raise BnmParseError(f"Недействительная дата в ответе БНМ: {text!r}.") from exc


def _parse_positive_decimal(raw_value: str | None) -> Decimal | None:
    if raw_value is None:
        return None
    text = raw_value.strip()
    if not _DECIMAL_PATTERN.fullmatch(text):
        return None
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    if not value.is_finite() or value <= 0:
        return None
    return value


def _child_text(element: ET.Element, tag: str) -> str:
    child = element.find(tag)
    if child is None or child.text is None:
        return ""
    return child.text.strip()


def parse_bnm_xml(xml_text: str) -> RateTable:
    """Parse raw BNM ValCurs XML into a RateTable.

    Raises BnmParseError if the payload is empty, malformed, has an invalid
    root or Date attribute, or contains no usable Valute entries.
    """
    if not isinstance(xml_text, str) or not xml_text.strip():
        raise BnmParseError("Пустой ответ от источника БНМ.")

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise BnmParseError("Некорректный XML в ответе БНМ.") from exc

    if root.tag != "ValCurs":
        raise BnmParseError(f"Ожидался корневой элемент ValCurs, получен {root.tag!r}.")

    rate_date = _parse_bnm_date(root.attrib.get("Date"))

    rates: dict[str, Rate] = {}
    for valute in root.findall("Valute"):
        code = _child_text(valute, "CharCode").upper()
        name = _child_text(valute, "Name")
        nominal = _parse_positive_decimal(_child_text(valute, "Nominal"))
        value = _parse_positive_decimal(_child_text(valute, "Value"))

        if not code or not name or nominal is None or value is None:
            continue

        if code not in rates:
            rates[code] = Rate(code=code, nominal=nominal, value=value, name=name)

    if not rates:
        raise BnmParseError("Ответ БНМ не содержит ни одной пригодной валюты.")

    return RateTable(rate_date=rate_date, rates=rates, source=BNM_SOURCE)
