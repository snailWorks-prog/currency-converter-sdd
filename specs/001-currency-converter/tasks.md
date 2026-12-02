# Tasks: Currency Converter

**Input**: Design documents from `specs/001-currency-converter/`

**Prerequisites**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, and `quickstart.md`

## Stage and Branch Guardrails

- **Phase 1 — Implementation stage**: branch `feat/implementation`. Implement the
  application only: no tests, no pytest configuration, and no development dependency.
- **Phase 2 — Test stage**: branch `test/unit-tests`, created only after Phase 1 is
  merged. Add pytest setup, fixtures, offline unit tests, and the test command.
- **Phase 3 — Final polish**: branch `docs/final-acceptance`, created after Phase 2
  is merged. Run and record the manual acceptance walkthroughs.
- Each phase is delivered on its named branch and merged into `main` only through a
  Pull Request. Commit specification artifacts before beginning implementation.
- **Antigravity MUST implement Phase 1 only, then stop. Do not start Phase 2 or Phase 3
  until the implementation has been merged and a later instruction authorizes the
  next stage.**
- `REPORT.md` is written by the human at the end; no task in this file generates it.

## Task Format and Paths

- Every task uses `- [ ] T### [P?] [US#?] ...`, has an exact repository-relative file
  path, a one-line acceptance check, and a reference to its specification story or
  functional requirement.
- `[P]` appears only when the task can proceed independently in a different file.
- Phase 1 intentionally contains no test code, no `pytest.ini`, and no
  `requirements-dev.txt`.
- Data-model field constraints are canonical in `data-model.md`; implementation tasks
  cite the exact entity and field instead of restating those constraints.

---

## Phase 1: Implementation Stage — `feat/implementation`

**Goal**: Deliver a runnable Russian-language desktop converter using standard-library
runtime dependencies only. Complete all P1 stories before P2 date fallback so the P1
application runs end to end.

### Setup and Shared Model

- [X] T001 Create the package entry namespace in `src/currency_converter/__init__.py`; acceptance: `currency_converter` is importable from the `src` layout without importing GUI or network modules; Spec: FR-001, FR-015.
- [X] T002 [P] Define all dataclasses in `src/currency_converter/models.py`; use the canonical `data-model.md` field definition for each of `Rate.code`, `Rate.nominal`, and `Rate.value`; `RateTable.rate_date`, `RateTable.rates`, and `RateTable.source`; `ConversionRequest.amount`, `ConversionRequest.from_code`, `ConversionRequest.to_code`, and `ConversionRequest.requested_date`; `ConversionResult.amount`, `ConversionResult.rate`, `ConversionResult.rate_date`, and `ConversionResult.status`; and `SavedRateResponse.response_xml`, `SavedRateResponse.fetched_at`, and `SavedRateResponse.rate_date`; acceptance: constructors expose these typed fields and model defaults/constants agree with the data model; Spec: US1-US4, FR-005, FR-008-FR-014.

### User Story 1 — Convert currencies (P1)

**Goal**: Convert selected currencies using the BNM response, including MDL and foreign
cross-rates, and display amount and provenance.

**Independent acceptance check**: With a usable rate table, run the app and convert in
both directions, including MDL and a currency with `Nominal != 1`; verify rounded
amount, effective rate, response date, and BNM source are displayed.

- [X] T003 [P] [US1] Parse valid `ValCurs` XML into `RateTable` in `src/currency_converter/parser.py`; acceptance: valid BNM fields and response date produce a usable rate table, while empty body, malformed XML, invalid/missing date, missing root, and no usable `Valute` entries produce a typed parse error; Spec: US1, FR-004-FR-005.
- [X] T004 [P] [US1] Implement decimal conversion in `src/currency_converter/converter.py`; acceptance: MDL rate 1, same-currency rate 1, foreign cross-rate through MDL, `Value / Nominal`, and two-place `ROUND_HALF_UP` amount rounding follow `data-model.md`; Spec: US1, FR-005, FR-007-FR-008.
- [X] T005 [P] [US1] Implement the `RateProvider` interface and `BnmHttpProvider` in `src/currency_converter/provider.py`; acceptance: the provider requests the specified BNM XML URL with `Mozilla/5.0` and a 5-second timeout and distinguishes HTTP errors from network failures; Spec: US1, FR-004.
- [X] T006 [US1] Implement requested-date live fetch and conversion orchestration in `src/currency_converter/service.py`; acceptance: a valid requested-date response is parsed, converted, and returned with `live` status and the response `Date`; Spec: US1, FR-005, FR-008-FR-009.
- [X] T007 [US1] Build the initial Russian Tkinter interface and asynchronous rate loading in `src/currency_converter/gui.py`; acceptance: amount, source/target selectors, Convert action, and result area support a live conversion without blocking Tk, Convert is disabled while fetching, and the result shows amount, effective rate, rate date, source, and `live`; Spec: US1, FR-001-FR-003, FR-009.
- [X] T008 [US1] Add the application entry point in `src/currency_converter/__main__.py`; acceptance: `PYTHONPATH=src python -m currency_converter` opens the Tk window; Spec: US1, FR-001.
- [X] T009 [US1] Document Python setup and application launch in `README.md`; acceptance: README gives Python 3.11+ prerequisites, Tk check, and a working launch command without installing a runtime package; Spec: US1, FR-001, FR-015.

### User Story 2 — Validate amounts and explain errors (P1)

**Goal**: Reject invalid amounts before conversion and keep the form actionable only
when required inputs are present.

**Independent acceptance check**: Enter dot- and comma-decimal positive values and
each invalid amount from `spec.md`; verify valid values convert and invalid values
produce a Russian error with no result.

- [X] T010 [US2] Implement amount parsing and validation in `src/currency_converter/validation.py`; acceptance: finite positive decimal input with one `.` or `,` is accepted, invalid and over-limit input is rejected, and canonical constraints are taken from `data-model.md` `ConversionRequest.amount`; Spec: US2, FR-006.
- [X] T011 [US2] Connect validation and form-state rules in `src/currency_converter/gui.py`; acceptance: empty/non-numeric/negative/zero/NaN/infinity/over-limit values show a Russian error with no conversion, and Convert is disabled until amount and both currencies are selected; Spec: US2, FR-003, FR-006-FR-008.

### User Story 3 — Continue safely with saved rates (P1)

**Goal**: Preserve the last successful BNM response across restarts and offer explicit
cache use after network failure.

**Independent acceptance check**: Fetch usable rates, restart offline, accept saved
rates, and verify conversion and original rate/fetch dates; separately verify that
network failure without cache leaves the app open and shows no conversion.

- [X] T012 [US3] Implement the local JSON cache in `src/currency_converter/cache.py`; acceptance: cache location follows `plan.md`, writes use a same-directory temporary file and atomic replace, corrupt/unreadable content loads as absent, and canonical field definitions are used for `SavedRateResponse.response_xml`, `SavedRateResponse.fetched_at`, and `SavedRateResponse.rate_date` in `data-model.md`; Spec: US3, FR-014.
- [X] T013 [US3] Integrate startup cache loading, successful-response persistence, and typed network-failure outcomes in `src/currency_converter/service.py`; acceptance: only parsed successful responses replace the cache and a network failure returns an explicit cache-offer or no-rates outcome without terminating the application; Spec: US3, FR-012-FR-014.
- [X] T014 [US3] Add cache acceptance and no-rates handling in `src/currency_converter/gui.py`; acceptance: the Russian UI identifies saved rate date and fetch date, uses cache only after acceptance with `cached (fetched on <date>)` status, and otherwise shows no result while staying open; Spec: US3, FR-009, FR-012-FR-014.

### User Story 4 — Choose a date and understand fallbacks (P2)

**Goal**: Allow a valid non-future date, search backward after unusable BNM data, and
explain fallback and weekend carry-over.

**Independent acceptance check**: Select a weekend date with a full response and an
unusable date followed by a usable earlier response; verify the response date, weekend
note, fallback status, and no-rates/cache behavior after the search window.

- [X] T015 [US4] Implement `DD.MM.YYYY` date parsing and future-date validation in `src/currency_converter/validation.py`; acceptance: real dates no later than “today” resolved by the rule in `spec.md` Assumptions are accepted and malformed or later dates are rejected, using canonical `data-model.md` `ConversionRequest.requested_date`; Spec: US4, FR-002, FR-011.
- [X] T016 [US4] Add earlier-date search and weekend provenance to `src/currency_converter/service.py`; acceptance: HTTP/unusable XML responses search earlier calendar days in descending order through the ten-day limit, use the first usable response with fallback status, and expose a weekend note for a selected Saturday/Sunday; Spec: US4, FR-009-FR-013.
- [X] T017 [US4] Add the date `ttk.Entry`, fallback explanation, and weekend note to `src/currency_converter/gui.py`; acceptance: the `DD.MM.YYYY` field defaults to “today” resolved by the rule in `spec.md` Assumptions, validates edits on input, rejects later dates, and the Russian UI shows the required fallback status/reason and weekend note; Spec: US4, FR-002, FR-009-FR-011.

**Phase 1 stop condition**: Finish and deliver this implementation branch through a
Pull Request. Antigravity stops here; Phase 2 is not part of this execution.

---

## Phase 2: Test Stage — `test/unit-tests` (after Phase 1 merge)

**Goal**: Add offline automated coverage only after the implementation branch has
merged. Do not change the stage order or use the real BNM network in tests.

### Test Infrastructure

- [X] T018 [P] Configure the `src` import path in `pytest.ini`; acceptance: `pytest.ini` configures imports from `src`; after T022 creates test modules, `python -m pytest --collect-only` discovers tests and imports `currency_converter` from `src`; Spec: FR-015.
- [X] T019 [P] Declare pytest as the only development dependency in `requirements-dev.txt`; acceptance: installing this file provides pytest and does not add a runtime dependency; Spec: FR-015.
- [X] T020 [P] Add shared offline fixtures/helpers in `tests/conftest.py`; acceptance: tests can construct isolated temporary cache paths and fake providers without making live network calls; Spec: FR-015.
- [X] T021 [P] Copy `docs/samples/bnm-weekday.xml`, `docs/samples/bnm-weekend.xml`, and `docs/samples/bnm-holiday.xml` to `tests/fixtures/bnm-weekday.xml`, `tests/fixtures/bnm-weekend.xml`, and `tests/fixtures/bnm-holiday.xml`; acceptance: all three local fixtures match their source samples and are available without network access; Spec: US1, US4, FR-004-FR-005, FR-010.

### User Story 1 — Conversion and BNM parsing tests (P1)

**Independent test criteria**: Offline tests parse valid samples and verify forward,
reverse, same-currency, MDL, cross-rate, nominal, date, and rounding behavior.

- [X] T022 [P] [US1] Cover valid and unusable XML in `tests/test_parser.py`; acceptance: weekday, weekend, and holiday fixtures parse, while synthetic empty, malformed, missing-date, no-root, no-Valute, and unusable-entry XML raise the specified typed errors; Spec: US1, FR-004-FR-005, FR-010.
- [X] T023 [P] [US1] Cover conversion arithmetic in `tests/test_converter.py`; acceptance: offline cases verify round trips in both starting directions using the first conversion's displayed two-decimal result for 10.00, 123.45, and 10,000.00 across MDL↔EUR and EUR↔USD within 0.005 × (1 + r), where r is the return rate in units of A per one unit of B (within 0.01 when r <= 1), plus same currency, MDL as source and target, foreign cross-rates, `Nominal != 1`, and half-up rounding; Spec: US1, FR-005, FR-007-FR-008, SC-003.

### User Story 2 — Amount validation tests (P1)

**Independent test criteria**: Offline unit cases exercise every accepted/rejected
amount form and the upper boundary.

- [X] T024 [P] [US2] Cover amount validation in `tests/test_validation.py`; acceptance: dot/comma decimals and the maximum pass while empty, text, mixed/grouping separators, negative, zero, NaN, infinity, and above-maximum amounts fail; Spec: US2, FR-006.

### User Story 3 — Cache and network-failure tests (P1)

**Independent test criteria**: Offline tests prove restart persistence, explicit cache
offer behavior, network failure handling, and preservation of the last good cache.

- [X] T025 [P] [US3] Cover persistence and atomicity in `tests/test_cache.py`; acceptance: tests verify atomic replacement, cache reload with dates, and corrupt/unreadable cache treated as absent; Spec: US3, FR-014, SC-006.
- [X] T026 [P] [US3] Cover provider network failures in `tests/test_provider.py`; acceptance: mocked transport/network failures become the typed network outcome without opening a real connection; Spec: US3, FR-012.
- [X] T027 [P] [US3] Cover service cache decisions in `tests/test_service.py`; acceptance: faked network failure with and without cache yields an offer or no-rates outcome, cached conversion requires explicit acceptance with original provenance, and failed parsing leaves the last successful cache unchanged; Spec: US3, FR-009, FR-012-FR-014, SC-002, SC-006.

### User Story 4 — Date fallback tests (P2)

**Independent test criteria**: Fake-provider tests prove exact request order, first
usable response selection, valid date bounds, weekend handling, and exhausted-window
behavior.

- [X] T028 [US4] Cover date validation in `tests/test_validation.py`; acceptance: valid real dates no later than “today” resolved by the rule in `spec.md` Assumptions pass and malformed, impossible, and later dates fail; Spec: US4, FR-002.
- [X] T029 [US4] Cover provider HTTP errors in `tests/test_provider.py`; acceptance: mocked HTTP 404 and other HTTP errors become typed unusable-response outcomes without opening a real connection; Spec: US4, FR-004, FR-011.
- [X] T030 [US4] Cover fallback sequencing in `tests/test_service.py`; acceptance: fake responses verify descending search up to 10 earlier calendar days for 404, empty, malformed, missing or invalid Date, no-Valute, and Valute-with-no-usable-entry cases, weekend/holiday response date and note, fallback status, and cache/no-rates outcome when exhausted; Spec: US4, FR-009-FR-013, SC-005, SC-007.

### Test-Stage Documentation

- [ ] T031 [P] Extend `README.md` with the single test command `python -m pytest`; acceptance: setup, run, and test instructions are distinct and the documented command runs the complete offline suite from the repository root; Spec: FR-015.

**Phase 2 gate**: Run `python -m pytest` with network access unnecessary, resolve failures,
then deliver the test branch through its own Pull Request.

---

## Phase 3: Final Polish — `docs/final-acceptance` (after Phase 2 merge)

**Goal**: Manually verify the full acceptance surface and record outcomes in the
quickstart walkthrough. This phase is not part of Phase 1 execution.

### Manual Acceptance

- [ ] T032 Run the live conversion walkthrough and record results in `specs/001-currency-converter/quickstart.md`; acceptance: SC-001 and SC-003-SC-005 pass for round trips using the displayed two-decimal result with 10.00, 123.45, and 10,000.00 across MDL↔EUR and EUR↔USD, plus same currency, MDL source/target, cross-rates, comma decimals, non-unit Nominal, very small and maximum amounts, and every invalid input in `spec.md`; Spec: US1-US2, SC-001, SC-003-SC-005.
- [ ] T033 Run offline/cache walkthroughs and record results in `specs/001-currency-converter/quickstart.md`; acceptance: SC-002 and SC-006 pass with and without cache after restart, and network loss never closes the application; Spec: US3, SC-002, SC-006.
- [ ] T034 Run date/source edge-case walkthroughs and record results in `specs/001-currency-converter/quickstart.md`; acceptance: SC-007 passes and weekend, holiday, HTTP 404, empty, malformed, missing-date, invalid-date, no-Valute, Valute-with-no-usable-entry, and exhausted-fallback scenarios match `spec.md`; Spec: US4, SC-005, SC-007.

---

## Dependencies and Execution Order

### Phase Dependencies

- **Phase 1 — `feat/implementation`**: Begin only after specification artifacts are
  committed. Complete T001-T002, then follow the story dependencies and same-file
  ordering below. Finish all P1 stories before P2 User Story 4. Deliver via Pull
  Request.
- **Phase 2 — `test/unit-tests`**: Blocked until Phase 1 is merged. Complete test
  infrastructure and fixture tasks before running tests; execute tests offline and
  merge this stage through a separate Pull Request.
- **Phase 3 — Final polish**: Blocked until Phase 2 is merged; perform the full manual
  walkthrough and record outcomes. `REPORT.md` remains human-authored.

### User Story Dependencies

- **US1 (P1)**: Builds the minimum live conversion path; depends on shared models.
- **US2 (P1)**: Adds amount validation to the US1 form; depends on the US1 form and
  conversion path.
- **US3 (P1)**: Adds durable cache and explicit offline continuation; depends on the
  US1 provider/service/result path.
- **US4 (P2)**: Adds selected-date fallback and weekend explanations; depends on the
  US1 service and US2 date validation.
- The stages are intentionally sequential at the branch/merge boundary even where
  isolated tasks within a stage can run in parallel.

### Dependency Graph

```text
Specification PR merged
  └─> Phase 1 / feat/implementation
       ├─> T001 + T002
       ├─> US1: T003 + T004 + T005 -> T006 -> T007 -> T008 -> T009
       ├─> US2: T010 -> T011                         (after US1)
       ├─> US3: T012 -> T013 -> T014                 (after US2)
       └─> US4: T015 -> T016 -> T017                 (after P1 stories)
            └─> implementation PR merged
                 └─> Phase 2 / test/unit-tests
                      ├─> T018 + T019 + T020 + T021
                      ├─> T022-T026 + T027 (after test setup/fixtures)
                      ├─> T028 after T024; T029 after T026; T030 after T027
                      └─> T031 after all tests
                           └─> test PR merged
                                └─> Phase 3 / T032 -> T033 -> T034
```

### Parallel Opportunities

- **Implementation**: After T001-T002, T003, T004, and T005 touch separate modules
  and can proceed in parallel. In Phase 2, T018-T021 are independent setup files;
  after that, parser, converter, validation, cache, and provider test files can be
  implemented in parallel. Service test work follows service fixtures/helpers.
- The two `tests/test_validation.py` tasks T024 and T028 modify the same file and MUST
  run sequentially.
- The two `tests/test_provider.py` tasks T026 and T029 modify the same file and MUST
  run sequentially.
- The two `tests/test_service.py` tasks T027 and T030 modify the same file and MUST
  run sequentially.
- GUI tasks T007, T011, T014, and T017 modify the same file and MUST run in ID order.
- Service tasks T006, T013, and T016 modify the same file and MUST run in ID order.
- Manual walkthroughs share `quickstart.md` and the running application; execute them
  sequentially.

### Per-Story Parallel Examples

- **US1 implementation**: Run T003, T004, and T005 together after T001-T002; they
  write separate parser, converter, and provider modules. T006-T009 follow their
  required integration order.
- **US1 tests**: Run T022 and T023 together after test setup and fixtures; they write
  separate parser and converter test modules.
- **US2**: T010 precedes T011 because the GUI consumes validation; T024 is a single
  validation-test file task.
- **US3**: Run T025-T027 together after shared test setup; the cache, provider, and
  service tests use separate files. The implementation cache, service, and GUI tasks
  stay sequential because service and GUI integrate the preceding module.
- **US4**: Date validation, service fallback, and GUI changes stay sequential because
  they extend modules already used by earlier stories. T028 follows T024 in the shared
  validation test file, T029 follows T026 in the provider test file, and T030 follows
  T027 in the service test file.

## Implementation Strategy

### MVP First

1. On `feat/implementation`, complete T001-T009 to demonstrate a live P1 conversion.
2. Complete T010-T011 to enforce invalid-input rejection.
3. Complete T012-T014 to deliver cache-backed offline operation.
4. Confirm the whole P1 app runs end to end, then complete T015-T017 for P2 fallback.
5. Stop after Phase 1 and submit its Pull Request; do not begin test-stage work.

### Incremental Stage Delivery

1. Merge the specification stage before implementation.
2. Merge the complete implementation stage before creating `test/unit-tests`.
3. Merge offline tests before final manual polish.
4. Record manual results in the quickstart guide; the human writes `REPORT.md`.

## Notes

- `[P]` means different files can be worked on concurrently with no incomplete task
  dependency; it does not override same-file sequencing rules.
- Every implementation task cites a user story or functional requirement. Every
  constrained data-model field is tied to its canonical `data-model.md` entity field.
- Phase 1 is the only authorized Antigravity execution scope for this task list.
