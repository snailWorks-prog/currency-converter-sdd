# User Interface Contract

## Language and Form

The desktop application presents labels, validation messages, status explanations,
and other user-facing text in Russian. Required status tokens retain their specified
English wording.

The main form contains:

- an amount field accepting a positive decimal value with either `.` or `,`;
- source and target currency selectors, including MDL;
- a rate-date `ttk.Entry` in `DD.MM.YYYY` format, initially “today” as defined
  below;
- a Convert button, disabled until amount and both currency selections are present,
  and while a request is active;
- a message/result area.

“Today” is the current date in the `Europe/Chisinau` time zone when zoneinfo data for
it is available in the standard library environment; otherwise, it is the operating
system's current local date. Do not add `tzdata` or any third-party dependency.
Invalid amount/date input is explained in Russian and produces no conversion. A date
after this resolved “today” is rejected. An amount accepts neither grouping
punctuation nor a value with both decimal separator forms.

## Conversion Result

Every successful result displays:

1. converted amount rounded half-up to two decimal places;
2. effective source-to-target rate with no more than six significant decimals;
3. BNM response rate date;
4. source name `Национальный банк Молдовы (BNM)`;
5. one provenance status:
   - `live`;
   - `cached (fetched on <date>)`;
   - `fallback date used (<used date> instead of <requested date>)`.

Cached results explain in Russian that saved data was used and show its fetch date.
Fallback results explain in Russian why the requested date had no usable response. A
Saturday or Sunday request with a full BNM response also displays a Russian note that
weekend values repeat the preceding business day's rates.

## Unavailable Rates

On network failure, explain in Russian that live rates are unavailable. If a valid
cache exists, offer its rate date and use it only after the user accepts. If the user
declines or there is no cache, show that no rates are available and do not display a
conversion. If date fallback is exhausted, use the same explicit cache offer/no-rates
behavior.

Errors, unusable responses, absent cache, or invalid input never close the window.
During fetching, the interface remains responsive; worker results are applied on the
Tk main thread.

## Visual design

Non-functional desktop presentation guidance for `src/currency_converter/gui.py`
(existing behavioral requirements above remain unchanged):

- **Theme and palette**: Start from the `ttk` `"clam"` theme customized via
  `ttk.Style`. Use a light palette: window background `#F3F5F9`, card surface
  `#FFFFFF`, border `#DDE2EA`, primary text `#1B2330`, muted text `#6B7488`, primary
  accent `#3B6BFF` (`#2F58D6` hover, `#2748B5` pressed), success `#1E9E6A`, warning
  `#B7791F`, and error `#D64545`.
- **Typography**: Use `Segoe UI` with fallback to the platform sans-serif family.
  Title `18` bold, labels and detail text `10`, inputs `12`, converted result amount
  `28` bold; no UI font smaller than `10`.
- **Layout and cards**: Single centered column with `24 px` outer padding and `16 px`
  vertical spacing between blocks:
  1. Title (`Конвертер валют`) and muted subtitle (`Национальный банк Молдовы (BNM)`).
  2. Input card (`#FFFFFF` with `#DDE2EA` border): amount field with label above it;
     source and target read-only currency selectors side by side with labels above
     them (`CODE — Name` display); rate-date `ttk.Entry` with muted `ДД.ММ.ГГГГ` hint.
  3. Full-width accent Convert button (~`44 px` height, bold text, visibly muted when
     disabled).
  4. Result card (`#FFFFFF` with `#DDE2EA` border): neutral placeholder before the
     first conversion; large converted amount with target currency code, one muted
     summary line with effective rate, rate date, and source name, a colored status
     badge (`live` in success color; `cached` / `fallback` in warning color), and a
     muted weekend carry-over note underneath when applicable. Validation and
     unavailable-rate errors appear in an error-colored banner.
- **Keyboard, sizing, and startup**: Visible focus indicators on inputs and buttons,
  logical visual Tab order, and `Enter` in the amount field activating Convert when
  enabled. Set a minimum window size preventing clipping, allow horizontal resizing
  with centered content and stretching inputs, start at a fixed centered size, enable
  Windows DPI awareness when available, and bring the window to the foreground once
  at startup.

