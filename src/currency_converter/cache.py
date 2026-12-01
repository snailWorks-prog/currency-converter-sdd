"""Restart-persistent local JSON cache for the last successful BNM response."""

from __future__ import annotations

from datetime import date, datetime
import json
import os
from pathlib import Path
import sys
import tempfile

from currency_converter.models import BnmParseError, SavedRateResponse
from currency_converter.parser import parse_bnm_xml


def default_cache_path() -> Path:
    """Return the platform-appropriate cache file path."""
    if sys.platform == "win32" or os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA")
        base_dir = Path(local_app_data) if local_app_data else (Path.home() / "AppData" / "Local")
        return base_dir / "CurrencyConverter" / "cache.json"
    return Path.home() / ".currency_converter" / "cache.json"


class RateCache:
    """Persists and reloads the last validated BNM XML response atomically."""

    def __init__(self, path: Path | None = None) -> None:
        self.path: Path = Path(path) if path is not None else default_cache_path()

    def load(self) -> SavedRateResponse | None:
        """Load and validate the cached response; return None if missing or corrupt."""
        if not self.path.is_file():
            return None

        try:
            raw_text = self.path.read_text(encoding="utf-8")
            payload = json.loads(raw_text)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            return None

        if not isinstance(payload, dict):
            return None

        response_xml = payload.get("response_xml")
        fetched_at_raw = payload.get("fetched_at")
        rate_date_raw = payload.get("rate_date")

        if (
            not isinstance(response_xml, str)
            or not response_xml.strip()
            or not isinstance(fetched_at_raw, str)
            or not isinstance(rate_date_raw, str)
        ):
            return None

        try:
            fetched_at = datetime.fromisoformat(fetched_at_raw)
            rate_date = date.fromisoformat(rate_date_raw)
        except ValueError:
            return None

        try:
            parsed = parse_bnm_xml(response_xml)
        except BnmParseError:
            return None

        if parsed.rate_date != rate_date:
            return None

        return SavedRateResponse(
            response_xml=response_xml,
            fetched_at=fetched_at,
            rate_date=rate_date,
        )

    def save(self, saved: SavedRateResponse) -> None:
        """Validate and atomically persist a successful BNM response."""
        parsed = parse_bnm_xml(saved.response_xml)
        if parsed.rate_date != saved.rate_date:
            raise BnmParseError("Дата кэшируемого ответа не совпадает с датой в XML.")

        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "response_xml": saved.response_xml,
            "fetched_at": saved.fetched_at.isoformat(),
            "rate_date": saved.rate_date.isoformat(),
        }

        fd, tmp_name = tempfile.mkstemp(
            dir=str(self.path.parent),
            prefix=f".{self.path.stem}.",
            suffix=".tmp",
        )
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, self.path)
        except BaseException:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise
