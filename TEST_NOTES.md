# Test Notes

Notes recorded during Phase 2 (`test/unit-tests`):

1. **Test bug fixed in `tests/test_validation.py::test_get_today_uses_chisinau_when_available_and_falls_back_to_os_date`**
   - *What happened*: The initial test run failed (`1 failed, 119 passed`) because the test monkeypatched `currency_converter.validation.date` (`date.today()`), whereas `validation.get_now()` falls back to `datetime.now().astimezone()` when `ZoneInfo("Europe/Chisinau")` raises `ZoneInfoNotFoundError`.
   - *Fix*: Updated the test's `FakeDateTime.now(tz=None)` mock so `tz is None` returns a fake local datetime with `.astimezone()`, matching the actual fallback call in `src/currency_converter/validation.py` without modifying `src/`.

2. **Specification interpretations applied in tests**
   - **`SC-003` round-trip tolerance (`tests/test_converter.py`)**: Tested `10.00`, `123.45`, and `10000.00` across `MDL↔EUR` and `EUR↔USD` in both starting directions using `tests/fixtures/bnm-weekday.xml`, computing the return rate `r = unit_b / unit_a` independently from fixture values and asserting `abs(second.amount - original) <= 0.005 * (1 + r)` (plus `<= 0.01` when `r <= 1`).
   - **`Rate` constructor and `status` date format**: Tests construct `Rate(code, nominal, value)` using the three canonical fields from `data-model.md`, and verify `DD.MM.YYYY` dates inside `cached (fetched on <date>)` and `fallback date used (<used date> instead of <requested date>)` status strings consistent with `IMPLEMENTATION_NOTES.md`.
   - **Headless / offline scope**: `currency_converter.gui` is never imported in tests, and no test accesses the network (`BnmHttpProvider` tests monkeypatch `urllib.request.urlopen`; service tests use `FakeProvider`).
