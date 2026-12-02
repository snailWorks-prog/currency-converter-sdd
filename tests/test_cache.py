"""Offline unit tests for durable local JSON cache (T025)."""

from __future__ import annotations

from datetime import date, datetime, timezone
import json
from pathlib import Path

import pytest

from currency_converter.cache import RateCache, default_cache_path
from currency_converter.models import BnmParseError, SavedRateResponse


def test_default_cache_path_uses_localappdata_on_windows(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("currency_converter.cache.sys.platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))

    assert default_cache_path() == tmp_path / "CurrencyConverter" / "cache.json"


def test_save_and_reload_persists_xml_and_dates(
    tmp_path: Path, weekday_xml: str
) -> None:
    cache_path = tmp_path / "nested" / "cache.json"
    writer = RateCache(cache_path)
    fetched_at = datetime(2026, 11, 27, 14, 15, 30, tzinfo=timezone.utc)
    record = SavedRateResponse(
        response_xml=weekday_xml,
        fetched_at=fetched_at,
        rate_date=date(2026, 11, 27),
    )

    writer.save(record)

    # Simulate application restart with a new RateCache instance
    reader = RateCache(cache_path)
    loaded = reader.load()
    assert loaded == record


def test_atomic_replacement_updates_cache_without_leaving_temp_files(
    temp_cache: RateCache, holiday_xml: str, weekday_xml: str
) -> None:
    first = SavedRateResponse(
        response_xml=holiday_xml,
        fetched_at=datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc),
        rate_date=date(2026, 1, 1),
    )
    second = SavedRateResponse(
        response_xml=weekday_xml,
        fetched_at=datetime(2026, 11, 27, 10, 0, tzinfo=timezone.utc),
        rate_date=date(2026, 11, 27),
    )

    temp_cache.save(first)
    temp_cache.save(second)

    loaded = temp_cache.load()
    assert loaded == second
    leftover_tmp = [p for p in temp_cache.path.parent.iterdir() if p.suffix == ".tmp"]
    assert leftover_tmp == []


def test_invalid_save_does_not_overwrite_existing_cache(
    temp_cache: RateCache, weekday_xml: str
) -> None:
    valid = SavedRateResponse(
        response_xml=weekday_xml,
        fetched_at=datetime(2026, 11, 27, 10, 0, tzinfo=timezone.utc),
        rate_date=date(2026, 11, 27),
    )
    temp_cache.save(valid)

    bad = SavedRateResponse(
        response_xml="<ValCurs Date='27.11.2026'/>",
        fetched_at=datetime(2026, 11, 28, 10, 0, tzinfo=timezone.utc),
        rate_date=date(2026, 11, 27),
    )
    with pytest.raises(BnmParseError):
        temp_cache.save(bad)

    assert temp_cache.load() == valid


def test_replace_failure_preserves_existing_cache_and_cleans_tmp(
    monkeypatch: pytest.MonkeyPatch,
    temp_cache: RateCache,
    holiday_xml: str,
    weekday_xml: str,
) -> None:
    initial = SavedRateResponse(
        response_xml=holiday_xml,
        fetched_at=datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc),
        rate_date=date(2026, 1, 1),
    )
    temp_cache.save(initial)

    def fail_replace(src: object, dst: object) -> None:
        raise OSError("disk error")

    monkeypatch.setattr("currency_converter.cache.os.replace", fail_replace)

    with pytest.raises(OSError):
        temp_cache.save(
            SavedRateResponse(
                response_xml=weekday_xml,
                fetched_at=datetime(2026, 11, 27, 10, 0, tzinfo=timezone.utc),
                rate_date=date(2026, 11, 27),
            )
        )

    assert temp_cache.load() == initial
    leftover_tmp = [p for p in temp_cache.path.parent.iterdir() if p.suffix == ".tmp"]
    assert leftover_tmp == []


def test_missing_or_corrupt_cache_loads_as_absent(
    temp_cache: RateCache, weekday_xml: str
) -> None:
    assert temp_cache.load() is None

    bad_payloads = [
        "",
        "{not json",
        json.dumps(["not", "a", "dict"]),
        json.dumps({"response_xml": "", "fetched_at": "2026-11-27T10:00:00", "rate_date": "2026-11-27"}),
        json.dumps({"response_xml": weekday_xml, "fetched_at": "not-a-dt", "rate_date": "2026-11-27"}),
        json.dumps({"response_xml": weekday_xml, "fetched_at": "2026-11-27T10:00:00", "rate_date": "2026-11-28"}),
        json.dumps({"response_xml": "<ValCurs Date='27.11.2026'/>", "fetched_at": "2026-11-27T10:00:00", "rate_date": "2026-11-27"}),
    ]
    for raw in bad_payloads:
        temp_cache.path.write_text(raw, encoding="utf-8")
        assert temp_cache.load() is None


def test_unreadable_cache_treated_as_absent(
    monkeypatch: pytest.MonkeyPatch, temp_cache: RateCache, weekday_xml: str
) -> None:
    temp_cache.save(
        SavedRateResponse(
            response_xml=weekday_xml,
            fetched_at=datetime(2026, 11, 27, 10, 0, tzinfo=timezone.utc),
            rate_date=date(2026, 11, 27),
        )
    )

    def fail_read(self: Path, *args: object, **kwargs: object) -> str:
        raise PermissionError("access denied")

    monkeypatch.setattr(Path, "read_text", fail_read)
    assert temp_cache.load() is None
