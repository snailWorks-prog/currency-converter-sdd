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
