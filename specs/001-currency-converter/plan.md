# Implementation Plan: Currency Converter

**Branch**: `spec/plan-and-tasks` | **Date**: 2026-12-01 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-currency-converter/spec.md`

## Summary

Deliver a Russian-language desktop currency converter using official BNM XML rates.
Use Python 3.12 (minimum 3.11) and standard-library `tkinter`/`ttk` for the GUI,
with independently testable parsing, conversion, validation, cache, source access,
and orchestration modules. Keep all runtime code dependency-free; use `pytest` only
for development and keep tests offline. Resolve unavailable source data with the
specified earlier-date search or explicit user acceptance of the last successful
cache. Implementation and test code are delivered on separate branches and merged
through Pull Requests in that order.

## Technical Context

**Language/Version**: Python 3.12; Python 3.11 is the minimum supported version.

**Primary Dependencies**: Runtime uses only the Python standard library:
`tkinter`/`ttk`, `urllib.request`, `xml.etree.ElementTree`, `decimal`, `json`,
`pathlib`, `datetime`, and `threading`. Development dependency: `pytest`, declared
in `requirements-dev.txt`.

**Storage**: One JSON cache at `%LOCALAPPDATA%\CurrencyConverter\cache.json` on
Windows; use the user's home directory on other platforms. Store the last validated
source response and its fetch timestamp and rate date. Replace atomically using a
temporary file in the same directory.

**Testing**: `python -m pytest` from the repository root. Tests use faked providers
and controlled XML fixtures; no automated test may access the real network.

**Target Platform**: Desktop systems with Python 3.11+ and a working Tk installation.
Windows is the primary target; cache-path behavior also supports other platforms.

**Project Type**: Single Python desktop application with a `src/` package.

**Performance Goals**: On a normal connection, show a live conversion and its
provenance within the specified 3-second target. A single HTTP operation has a
5-second timeout. Network work runs outside Tk's event loop so the window remains
responsive during slow or repeated fallback requests.

**Constraints**: Russian-language UI; no runtime third-party packages, API keys, or
additional rate sources. Use Decimal throughout money calculations and
`ROUND_HALF_UP` for the two-place result. Keep the requested User-Agent
`Mozilla/5.0`. HTTP errors and unusable XML trigger the bounded date fallback;
transport/network failures offer the cache immediately. Future dates are rejected
using the “today” resolution rule in `spec.md` Assumptions.
The tests stage must remain separate from and follow the merged implementation stage.

**Scale/Scope**: One local user, one window, one last-successful-response cache, and
one official source. No accounts, charts, rate history, authentication, or multiple
providers.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle / constraint | Gate result | Plan evidence |
|---|---|---|
| Specification is the source of truth | PASS | This plan and its design artifacts reference `spec.md`; behavior remains specified there. |
| Resilient user-facing operation | PASS | Typed source/parser errors and service outcomes are handled by GUI messages; no failure path exits the app. |
| Transparent rate provenance | PASS | `ConversionResult` and UI contract carry response date, BNM source, and live/cached/fallback status. |
| Correct money arithmetic | PASS | Decimal inputs/rates/results; result quantized with `ROUND_HALF_UP` to two places. |
| Testable separation | PASS | Pure validation/conversion/parsing/cache/service modules are independent of Tk and network transport; fakes and fixtures keep tests offline. |
| Minimal dependencies and scope | PASS | Standard library at runtime; pytest alone for development; specified features only. |
| Durable local cache | PASS | Validated XML is saved with fetch timestamp and rate date using temp-file plus atomic replace. Failed parses do not replace it. |
| Git workflow | PASS | Specification artifacts precede implementation. Implementation and test work use separate stage branches and Pull Requests. |
| GUI and official BNM data constraints | PASS | Tkinter desktop GUI consumes only the specified BNM XML source. |

No pre-design gate violations.

## Project Structure

### Documentation (this feature)

```text
specs/001-currency-converter/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── bnm-source.md
│   └── user-interface.md
└── tasks.md                 # Created by /speckit-tasks; not part of this plan command
```

### Source Code (repository root)

```text
src/
└── currency_converter/
    ├── __init__.py
    ├── __main__.py
    ├── models.py
    ├── parser.py
    ├── converter.py
    ├── validation.py
    ├── cache.py
    ├── provider.py
    ├── service.py
    └── gui.py

tests/                       # Added on the separate tests-stage branch
├── conftest.py
├── fixtures/
│   ├── bnm-weekday.xml
│   ├── bnm-weekend.xml
│   └── bnm-holiday.xml
├── test_parser.py
├── test_converter.py
├── test_validation.py
├── test_cache.py
├── test_provider.py
└── test_service.py

docs/
└── samples/                 # Existing recorded BNM samples; retained unchanged

requirements-dev.txt         # pytest only; added for the tests stage
pytest.ini                   # Configure pytest's import path as src
README.md                    # Setup, run, and single test command
REPORT.md                    # Written by the human at the end
```

**Structure Decision**: Use the user-selected single-project `src/currency_converter/`
layout. Keep business logic in small standard-library modules, with Tkinter confined
to `gui.py`; `provider.py` owns HTTP transport and `service.py` coordinates provider,
parser, cache, fallback, and conversion. Unit tests and copied fixtures are added only
on the test-stage branch after implementation is merged. `pytest.ini` enables the
required root-level test command to import the `src/` package without adding a runtime
dependency.

## Delivery Stages

1. **Specification stage**: Commit the specification and this design before starting
   implementation.
2. **Implementation stage**: On a separate implementation branch, add the runtime
   package and GUI using only the standard library. Do not add test code in this stage.
   Validate manually against the acceptance scenarios and merge through a Pull Request.
3. **Test stage**: Branch from the merged implementation, add pytest configuration,
   dev dependency, fixtures, and offline tests. Document and run `python -m pytest`;
   merge through a separate Pull Request.
4. **Final acceptance stage**: After the test stage is merged, use the separate
   `docs/final-acceptance` branch for the manual acceptance walkthrough and record its
   results in `quickstart.md`; merge through a Pull Request.
5. **Human report**: The human author writes `REPORT.md` at the end; it is not generated
   by implementation or test work.

## Post-Design Constitution Check

All gates still PASS. Design artifacts preserve standard-library-only runtime,
explicit data provenance, persistent cache, offline testability, and stage separation.
No additional dependency or out-of-scope feature was introduced.

## Complexity Tracking

No constitution violations or additional projects require justification.
