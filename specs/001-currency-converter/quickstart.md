# Quickstart: Currency Converter

## Prerequisites

- Python 3.12 (Python 3.11 is the minimum supported version).
- A Python installation with Tk support. Check with `python -m tkinter`; a test
  window should open.
- Network access to the official BNM source for live-rate scenarios.

## Install Development Dependency

From the repository root in PowerShell:

```powershell
python -m pip install -r requirements-dev.txt
```

The file contains pytest only; the application runtime uses the Python standard
library.

## Run Offline Tests

From the repository root:

```powershell
python -m pytest
```

All tests use local fixtures, fakes, or synthesized responses and must complete
without calling BNM.

## Run the Application

From the repository root in PowerShell:

```powershell
$env:PYTHONPATH = (Join-Path (Get-Location) 'src')
python -m currency_converter
```

The window opens in Russian. The amount and currency selections enable Convert when
complete. Enter a date in `DD.MM.YYYY` format or keep today's default, then convert.

## Acceptance Walkthroughs

1. **Live conversion**: With a normal network connection, convert between two
   currencies. Verify the amount, effective rate, BNM response date, source, and `live`
   status; target the specified 3-second outcome for a usable requested date.
2. **Decimal and same-currency behavior**: Try `1,25`, convert a currency to itself,
   and confirm the accepted amount and rate 1.
3. **Invalid input**: Try empty, text, zero, negative, NaN, infinity, a value above
   `999999999999.99`, and a date after today. Each must show a Russian error and no
   result.
4. **Offline persistence**: Fetch usable rates once, close and restart the app with
   network disabled, accept the offered cache, and confirm the original rate date and
   fetch date are shown.
5. **Fallback and weekend**: Use controlled fixtures/fakes in tests to verify
   descending earlier-date search, weekend note, HTTP 404, empty and malformed XML,
   and preservation of the last successful cache. No acceptance test needs live
   requests for error fixtures.

## Related Design

- Data and validation rules: [data-model.md](data-model.md)
- External source behavior: [contracts/bnm-source.md](contracts/bnm-source.md)
- User-visible behavior: [contracts/user-interface.md](contracts/user-interface.md)
