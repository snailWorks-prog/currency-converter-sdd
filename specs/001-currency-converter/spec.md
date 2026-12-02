# Feature Specification: Currency Converter

**Feature Branch**: `Not created (no before_specify hook is configured)`

**Created**: 2026-12-01

**Status**: Draft

**Input**: Russian-language graphical currency converter using official National Bank of Moldova exchange rates.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Convert currencies (Priority: P1)

As a user, I want to enter an amount, select source and target currencies, and convert
the amount so I can see the converted value together with the rate date and source.

**Why this priority**: Conversion is the application's primary purpose and delivers
immediate value.

**Independent Test**: With a controlled valid BNM rate response, convert an amount
between two currencies and verify the displayed amount, effective rate, rate date, and
source.

**Acceptance Scenarios**:

1. **Given** a usable rate set and a positive amount, **When** I select two different
   currencies and choose Convert, **Then** I see the converted amount rounded
   half-up to two decimal places, the effective rate to no more than six significant
   decimals, the response rate date, and Национальный банк Молдовы (BNM) as the source.
2. **Given** a usable rate set, **When** I convert from currency A to B and then use
   the displayed result to convert from B to A, **Then** for typical amounts the
   returned value differs from the original by no more than 0.005 × (1 + r) due to
   rounding, where r is the number of units of A obtained for one unit of B at the
   rate used (within 0.01 when r <= 1).
3. **Given** the same source and target currency, **When** I convert a valid amount,
   **Then** the result equals the entered amount rounded half-up to two decimal places,
   the effective rate is 1, and no error is shown.
4. **Given** MDL is selected as the source or target, **When** I convert, **Then** the
   result uses MDL at rate 1 and the selected currency's BNM rate.
5. **Given** a source currency whose BNM Nominal is greater than 1, **When** I convert,
   **Then** its rate per one currency unit is calculated as Value divided by Nominal.

---

### User Story 2 - Enter valid amounts and understand errors (Priority: P1)

As a user, I want invalid amounts to be rejected with a clear Russian-language message
so that an invalid value is never presented as a conversion.

**Why this priority**: Reliable input validation prevents misleading monetary results.

**Independent Test**: Submit each invalid input class and verify that no result appears
and a clear error is shown; then submit valid dot- and comma-decimal inputs.

**Acceptance Scenarios**:

1. **Given** an empty, non-numeric, negative, zero, NaN, infinity, or over-limit amount,
   **When** I choose Convert, **Then** no conversion is produced and a Russian-language
   validation error identifies that the amount is invalid.
2. **Given** an amount using a decimal point or a single decimal comma, **When** I
   convert, **Then** it is interpreted as the same positive decimal value.
3. **Given** either currency has not been selected or the amount field is empty,
   **When** I view the form, **Then** Convert is disabled until the amount is non-empty
   and both currencies are selected.
4. **Given** a valid positive amount so small that its converted value rounds below
   0.01, **When** I convert, **Then** the conversion succeeds and displays the
   half-up-rounded result, including 0.00 when appropriate.
5. **Given** the maximum permitted amount, **When** I convert, **Then** it is accepted;
   an amount above the maximum is rejected without producing a result.

---

### User Story 3 - Continue safely when live rates are unavailable (Priority: P1)

As a user, I want a clear explanation when live rates cannot be obtained and the option
to continue with the last successfully saved rate set so the application remains useful
without a network connection.

**Why this priority**: Rate availability and application stability are essential for
trustworthy use.

**Independent Test**: Start with and without a saved successful response, disable
network access, and verify the message, cache choice, displayed provenance, and that
the application remains open.

**Acceptance Scenarios**:

1. **Given** a saved successful response and a network failure, **When** I request a
   conversion, **Then** the application remains open, explains in Russian that live
   rates are unavailable, offers the saved rates with their rate date, and converts
   only if I choose to use them.
2. **Given** no saved successful response and a network failure, **When** I request a
   conversion, **Then** the application remains open and explains that no rates are
   available; no conversion is shown.
3. **Given** I accept the saved rates, **When** a conversion is shown, **Then** the
   result includes the saved response's rate date, the source name, and the status
   `cached (fetched on <date>)`, where `<date>` is the saved fetch date.
4. **Given** the application is restarted without network access after a successful
   rate retrieval, **When** I accept the saved rates, **Then** the same saved response
   remains usable with its original rate date and fetch date.
5. **Given** the source returns an unusable response, **When** it is processed,
   **Then** it does not replace the last successful saved response.

---

### User Story 4 - Choose a rate date and understand fallbacks (Priority: P2)

As a user, I want to choose a rate date and be told when an earlier date is used so I
can understand which official rates were applied.

**Why this priority**: Historical date choice and transparent fallbacks improve
confidence while remaining secondary to a current conversion.

**Independent Test**: Request controlled dates with usable, unusable, weekend, and
holiday responses; verify selected-date limits, fallback order, response date, and
messages.

**Acceptance Scenarios**:

1. **Given** the date control, **When** I open it, **Then** it defaults to “today”
   as defined in Assumptions and does not allow dates after today.
2. **Given** the selected date returns usable BNM data, including a weekend or
   holiday response, **When** I convert, **Then** the displayed rate date is the
   response's `Date` value, not a date inferred from when rates apply.
3. **Given** the source returns an HTTP error, empty body, malformed XML, missing or
   invalid `Date`, no `Valute` entries, or no usable currency entries for the selected
   date, **When** earlier dates are checked, **Then** the most recent earlier date with
   usable data is used, checking dates in descending order for up to 10 calendar days
   before the selected date.
4. **Given** a live earlier date is used, **When** I view the conversion, **Then** the
   status is `fallback date used (<used date> instead of <requested date>)`, the rate
   date is the response's `Date` value, and the result explains in Russian why the
   requested date could not be used.
5. **Given** the selected date is a Saturday or Sunday and BNM returns its full rate
   set, **When** I view the result, **Then** a Russian-language note explains that
   weekend values repeat those of the preceding business day.
6. **Given** no usable live data is found within the fallback window, **When** a saved
   successful response exists, **Then** I am offered that response as cached data; if
   no saved response exists, **Then** I see that no rates are available and no
   conversion is shown.

### Edge Cases

- BNM returns full rates for a weekend or holiday and echoes the requested date in
  `ValCurs`'s `Date` attribute; preserve that response date and disclose weekend
  carry-over as stated above.
- BNM returns HTTP 404 or another HTTP error, an empty body, XML with no `Valute`
  elements, malformed XML, or a missing `Date` attribute.
- A network failure occurs with a saved response, or with no saved response.
- Amounts are extremely small, at the permitted maximum, or greater than the maximum.
- An amount uses a comma decimal separator.
- Source and target currencies are the same.
- MDL is selected as either currency.
- A foreign currency has a `Nominal` other than 1.
- No usable source data exists for the selected date or any of the 10 preceding
  calendar dates.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The application MUST provide a graphical user interface, not a
  console-only interface, and MUST present all interface labels, instructions, and
  user-facing messages in Russian.
- **FR-002**: The form MUST provide an amount input, source and target currency
  selectors, and a Convert action. The requested rate date MUST default to “today” as
  defined in Assumptions. In P1, the application uses that date implicitly; in P2, the
  form MUST provide a rate-date selector and dates after “today” MUST NOT be selectable.
- **FR-003**: Convert MUST remain disabled until the amount is non-empty and both
  currencies are selected.
- **FR-004**: The application MUST obtain official rates from the National Bank of
  Moldova using its XML source for the requested date:
  `https://www.bnm.md/en/official_exchange_rates?get_xml=1&date=DD.MM.YYYY`.
  The response contract is a `ValCurs` root with a `Date` attribute and `Valute`
  entries containing `CharCode`, `Nominal`, `Name`, and `Value`. No JSON source is
  available for this requirement. A response date MUST be present, parse as a real
  date in `DD.MM.YYYY` format, and be retained as the response rate date. A usable
  currency entry MUST contain a code and name, a positive numeric `Nominal`, and a
  positive numeric `Value`; unusable entries MUST NOT be offered for conversion.
- **FR-005**: The application MUST use the response's `Date` as the rate date shown to
  the user. It MUST treat `Value / Nominal` as the MDL rate per one unit of the
  currency. MDL MUST be selectable with a rate of 1, and conversions between two
  foreign currencies MUST be calculated through MDL.
- **FR-006**: The application MUST validate an amount on conversion, accepting a
  positive finite decimal value and either `.` or `,` as its decimal separator.
  It MUST reject empty, non-numeric, negative, zero, NaN, infinity, and values greater
  than 999,999,999,999.99. It MUST show a clear Russian-language error and produce no
  result for rejected values. A single decimal separator is allowed; grouping
  separators and values containing both `.` and `,` are not accepted.
- **FR-007**: Same-currency conversion MUST be valid and return the input amount, with
  effective rate 1 and no error.
- **FR-008**: All monetary calculations MUST use decimal arithmetic. The converted
  amount MUST be rounded half-up to two decimal places. The effective source-to-target
  rate MUST be shown with no more than six significant decimal digits.
- **FR-009**: Every conversion result MUST show the converted amount, effective rate,
  rate date, source name (`Национальный банк Молдовы (BNM)`), and a status line. For
  current live data the status MUST be `live`; for saved data it MUST be
  `cached (fetched on <date>)`; for a live earlier-date response it MUST be
  `fallback date used (<used date> instead of <requested date>)`. Russian explanations
  MUST clarify cached use and why a fallback date was used. The required status
  formats remain as specified.
- **FR-010**: A usable response with no earlier-date retry condition, including a full
  weekend or holiday response, MUST be used as returned. If the selected date is a
  Saturday or Sunday, the result MUST also explain in Russian that the values repeat
  the preceding business day's rates.
- **FR-011**: On an HTTP error, empty body, malformed XML, missing or invalid response
  date, response with no `Valute` entries, or response with no usable currency
  entries, the application MUST try earlier calendar dates in descending order, up to
  10 days before the selected date. An XML response is usable when its root and date
  are valid and it contains at least one usable currency entry. The application MUST
  use the first usable response and disclose both the used response date and requested
  date.
- **FR-012**: A network failure MUST leave the application running. If a saved
  successful response exists, the application MUST explain in Russian that live rates
  are unavailable and offer the saved response, identified by its rate date; it MUST
  use it only after the user accepts. If no saved response exists, it MUST explain in
  Russian that no rates are available and MUST NOT show a conversion.
- **FR-013**: If no usable live response is found within the fallback window, the
  application MUST offer a saved successful response if one exists, and MUST otherwise
  explain in Russian that no rates are available. A saved response MUST NOT be used
  without the user's acceptance.
- **FR-014**: After each successful source response, the application MUST save that
  response locally together with its fetch timestamp and rate date. It MUST load the
  saved response on startup and MUST preserve the last successful saved response when
  a later response is unusable.
- **FR-015**: Parsing, conversion, validation, cache, and date-fallback logic MUST be
  separated from the graphical interface and network access so they can be unit tested
  offline. Automated tests MUST NOT call the real network, and the project MUST
  document one command to run all tests.

### Key Entities

- **Conversion request**: The amount, source currency, target currency, and requested
  rate date chosen for one conversion.
- **Rate response**: A BNM rate set, its response date, and the currency entries
  required to calculate rates relative to MDL.
- **Currency rate**: A currency code, source-provided name, nominal quantity, quoted
  value, and derived rate per one unit in MDL; MDL has rate 1.
- **Conversion result**: The rounded converted amount, effective rate, rate date,
  named source, and live, cached, or fallback status.
- **Saved rate response**: The last successfully received rate response, together
  with its fetch timestamp and response rate date, retained across application restarts.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Measured from the Convert action to the rendered result, users see a valid
  conversion and its provenance within 3 seconds when the BNM request round-trip is at
  most 1 second and the requested date returns usable data on the first request.
- **SC-002**: Disabling the network does not close or crash the application; users with
  a saved response can accept and use it after restarting the application offline.
- **SC-003**: For each amount (10.00, 123.45, and 10,000.00) and currency pair
  (MDL↔EUR and EUR↔USD), in both starting directions, converting from A to B and then
  converting the displayed two-decimal result from B back to A returns an amount whose
  absolute difference from the original does not exceed 0.005 × (1 + r), where r is
  the number of units of A obtained for one unit of B at the rate used (for r <= 1 this
  is within 0.01). Rounding of the intermediate amount to two decimal places is
  amplified by the return rate when converting back to A.
- **SC-004**: Every specified invalid input yields a clear Russian-language error and
  no conversion result.
- **SC-005**: Every displayed conversion identifies its amount, rate date, source, and
  live, cached, or fallback status; fallback and weekend explanations identify the
  reason for using or carrying over rates.
- **SC-006**: In offline acceptance tests, the saved response's rate date and fetch
  timestamp remain available after an application restart, and an unusable response
  does not replace that saved response.
- **SC-007**: In date-fallback acceptance tests, the first usable response in the
  descending 10-day search window is selected, or the user is told no rates are
  available / offered saved data if none is found.

## Assumptions

- “Today” is the current date in the `Europe/Chisinau` time zone when zoneinfo data
  for it is available in the standard library environment; otherwise, it is the
  operating system's current local date. Do not add `tzdata` or any third-party
  dependency. Future-date limits use this resolved “today”.
- The maximum accepted amount is 999,999,999,999.99 in the selected source currency;
  this makes “absurdly large” testable while permitting large ordinary conversions.
- A positive amount remains valid when the converted result rounds to 0.00.
- Amount entry accepts one decimal separator and does not accept grouping separators.
- Historical fallback is attempted when the source responds with unusable date data;
  a network/transport failure instead offers the saved response immediately, if any.
  This avoids treating an unavailable connection as ten independent date-data errors.
- The specified BNM response's `Date` is authoritative for display, including when
  weekend or holiday rates carry over the preceding business day's values.
- The exact status tokens requested (`live`, `cached`, and `fallback date used`) are
  retained; surrounding labels, explanations, and messages are in Russian.
- BNM-provided currency codes and names identify the available currencies; MDL is
  added as a selectable currency even if it is not present as a `Valute` entry.
- Charts, rate history, accounts, additional rate sources, and authentication are out
  of scope.
