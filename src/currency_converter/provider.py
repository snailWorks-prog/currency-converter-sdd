"""Official BNM XML rate provider and transport abstraction."""

from __future__ import annotations

from datetime import date
import http.client
from typing import Protocol
import urllib.error
import urllib.request

from currency_converter.models import NetworkError, UnusableSourceError

BNM_URL_TEMPLATE = "https://www.bnm.md/en/official_exchange_rates?get_xml=1&date={date_str}"
USER_AGENT = "Mozilla/5.0"
DEFAULT_TIMEOUT_SECONDS = 5.0


class RateProvider(Protocol):
    """Interface for fetching raw BNM XML text for a calendar date."""

    def fetch(self, rate_date: date) -> str:
        """Fetch raw rate XML for rate_date."""
        ...


class BnmHttpProvider:
    """HTTP provider for official National Bank of Moldova XML exchange rates."""

    def __init__(
        self,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        user_agent: str = USER_AGENT,
        url_template: str = BNM_URL_TEMPLATE,
    ) -> None:
        self.timeout = timeout
        self.user_agent = user_agent
        self.url_template = url_template

    def fetch(self, rate_date: date) -> str:
        """Fetch raw BNM XML for rate_date.

        HTTP errors produce UnusableSourceError (eligible for date fallback),
        while transport/network failures produce NetworkError.
        """
        date_str = rate_date.strftime("%d.%m.%Y")
        url = self.url_template.format(date_str=date_str)
        request = urllib.request.Request(
            url,
            headers={"User-Agent": self.user_agent},
            method="GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw_bytes = response.read()
                charset = response.headers.get_content_charset() or "utf-8"
        except urllib.error.HTTPError as exc:
            raise UnusableSourceError(
                f"Источник БНМ вернул ошибку HTTP {exc.code} для даты {date_str}."
            ) from exc
        except (
            urllib.error.URLError,
            TimeoutError,
            OSError,
            http.client.HTTPException,
        ) as exc:
            raise NetworkError(f"Ошибка сети при обращении к БНМ: {exc}") from exc

        try:
            return raw_bytes.decode(charset)
        except (UnicodeDecodeError, LookupError) as exc:
            raise UnusableSourceError(
                f"Не удалось декодировать ответ БНМ для даты {date_str}."
            ) from exc
