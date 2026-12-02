"""Offline unit tests for BnmHttpProvider (T026, T029)."""

from __future__ import annotations

from datetime import date
import http.client
import urllib.error

import pytest

from currency_converter.models import NetworkError
from currency_converter.provider import BnmHttpProvider


class _FakeHeaders:
    def __init__(self, charset: str | None = "utf-8") -> None:
        self._charset = charset

    def get_content_charset(self) -> str | None:
        return self._charset


class _FakeResponse:
    def __init__(self, body: bytes, charset: str | None = "utf-8") -> None:
        self._body = body
        self.headers = _FakeHeaders(charset)

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None


def test_provider_builds_expected_request_and_reads_xml(
    monkeypatch: pytest.MonkeyPatch, weekday_xml: str
) -> None:
    captured: dict[str, object] = {}

    def fake_urlopen(request: object, timeout: float = 0) -> _FakeResponse:
        captured["url"] = request.full_url  # type: ignore[attr-defined]
        captured["user_agent"] = request.get_header("User-agent")  # type: ignore[attr-defined]
        captured["method"] = request.get_method()  # type: ignore[attr-defined]
        captured["timeout"] = timeout
        return _FakeResponse(weekday_xml.encode("utf-8"))

    monkeypatch.setattr("currency_converter.provider.urllib.request.urlopen", fake_urlopen)

    provider = BnmHttpProvider()
    xml = provider.fetch(date(2026, 11, 27))

    assert xml == weekday_xml
    assert captured["url"] == "https://www.bnm.md/en/official_exchange_rates?get_xml=1&date=27.11.2026"
    assert captured["user_agent"] == "Mozilla/5.0"
    assert captured["method"] == "GET"
    assert captured["timeout"] == 5.0


@pytest.mark.parametrize(
    "exc",
    [
        urllib.error.URLError("DNS resolution failed"),
        TimeoutError("timed out"),
        OSError("network unreachable"),
        http.client.IncompleteRead(b"<ValCurs"),
    ],
)
def test_provider_maps_network_failures_to_network_error(
    monkeypatch: pytest.MonkeyPatch, exc: Exception
) -> None:
    def fake_urlopen(request: object, timeout: float = 0) -> object:
        raise exc

    monkeypatch.setattr("currency_converter.provider.urllib.request.urlopen", fake_urlopen)

    provider = BnmHttpProvider()
    with pytest.raises(NetworkError):
        provider.fetch(date(2026, 11, 27))
