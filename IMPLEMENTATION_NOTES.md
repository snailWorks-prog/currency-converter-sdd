# Implementation Notes

Decisions made during Phase 1 implementation (`feat/implementation`) where specification artifacts left room for interpretation or platform behavior required a documented choice:

1. **T002 — `Rate.name` field on `models.Rate`**
   - *Unclear*: `specs/001-currency-converter/data-model.md` lists `code`, `nominal`, and `value` on `Rate`, whereas `spec.md` (FR-004, Key Entities, Assumptions) requires `Name` on usable `Valute` entries and uses BNM currency names for selection.
   - *Choice*: Added `name: str = field(default="", compare=False)` to `Rate`. This preserves 3-argument construction and equality comparisons matching `data-model.md`, while keeping the parsed currency name available for Russian UI dropdowns (`CODE — Name`).

2. **T004 — Effective rate formatting (`six significant decimal digits`)**
   - *Unclear*: Whether "no more than six significant decimal digits" meant 6 significant digits overall or 6 decimal places after the decimal point.
   - *Choice*: Formatted `ConversionResult.rate` for display using `Decimal` context precision `prec=6` with `ROUND_HALF_UP`, rendered in fixed-point notation without scientific notation and without trailing fractional zeros (`1`, `20.1312`, `1.09685`, `0.0110773`). Display formatting never affects the converted amount calculation.

3. **T010 — Decimal amount input syntax (`validation.parse_amount`)**
   - *Unclear*: Whether Python `Decimal` syntactic extras such as underscores (`1_000`), scientific notation (`1e2`), leading `+`, or trailing bare separators (`10.`) should be accepted.
   - *Choice*: Restricted input to `^(?:\d+(?:[.,]\d+)?|[.,]\d+)$` after explicitly checking for empty input, `NaN`/`Infinity`, negative numbers, mixed `.` and `,`, and repeated separators. Thus `10`, `10.5`, `10,5`, `.5`, and `,5` are accepted, while grouping separators, underscores, scientific notation, and trailing bare separators are rejected with Russian error messages.

4. **T013 / T016 — Date format in `ConversionResult.status`**
   - *Unclear*: `spec.md` FR-009 and `data-model.md` define `cached (fetched on <date>)` and `fallback date used (<used date> instead of <requested date>)` without specifying `DD.MM.YYYY` vs ISO `YYYY-MM-DD` inside the status string.
   - *Choice*: Used `DD.MM.YYYY` inside user-facing status strings (`cached (fetched on 01.12.2026)`, `fallback date used (27.11.2026 instead of 28.11.2026)`) to match `FR-004` and `contracts/user-interface.md`, while keeping ISO-8601 inside `cache.json` as required by `data-model.md`.

5. **T014 — Explicit cache acceptance UI**
   - *Unclear*: `spec.md` and `contracts/user-interface.md` require explicit user confirmation before using cached rates without prescribing a dialog vs inline controls.
   - *Choice*: Added an inline Russian confirmation bar (`Использовать сохранённые курсы` / `Отмена`) in `gui.py` instead of `tkinter.messagebox.askyesno`, because native Windows message box buttons follow the OS locale (e.g., English `Yes`/`No`) rather than FR-001's Russian-language UI requirement.

6. **T015 — `Europe/Chisinau` timezone on Windows without `tzdata`**
   - *Environment observation*: Python 3.12 on Windows without third-party `tzdata` raises `ZoneInfoNotFoundError` for `ZoneInfo("Europe/Chisinau")`.
   - *Choice*: `validation.get_now()` / `validation.get_today()` attempts `ZoneInfo("Europe/Chisinau")` and falls back to the OS local timezone/date on `ZoneInfoNotFoundError`, following `spec.md` Assumptions without adding any dependency.

7. **T016 — Weekend carry-over note during date fallback**
   - *Unclear*: Whether the weekend carry-over note should be shown if a weekend requested date failed with an error and fell back to an earlier weekday (e.g., Friday).
   - *Choice*: Shown whenever the applied response `rate_table.rate_date` is Saturday or Sunday (including direct weekend requests where BNM echoes the weekend date), whereas falling back from a failed weekend date to Friday displays the fallback explanation for Friday's rates.
