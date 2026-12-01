# BNM Source Contract

## Request

- **Source**: Official National Bank of Moldova exchange rates.
- **Method**: HTTP GET.
- **URL**: `https://www.bnm.md/en/official_exchange_rates?get_xml=1&date=DD.MM.YYYY`
- **Date parameter**: Requested calendar date formatted `DD.MM.YYYY`.
- **User-Agent**: `Mozilla/5.0`.
- **Per-request timeout**: 5 seconds.

## Successful Response

The response body is XML. The document root is `ValCurs` and has a `Date` attribute
formatted `DD.MM.YYYY`. Each usable `Valute` entry has `CharCode`, `Nominal`, `Name`,
and `Value` child elements. `Value` is quoted in Moldovan leu for `Nominal` units;
one-unit rate is `Value / Nominal`. Parse numeric values as decimal numbers.

The `Date` attribute is authoritative for result provenance. Weekend and holiday
requests can return a full set and echo the requested date even when values carry over
from an earlier business day. Do not treat this as a failure or replace its response
date with an inferred business date.

## Unusable Responses and Failures

- HTTP errors, including 404, are unusable responses and cause the service to try
  earlier calendar dates.
- Empty body, malformed XML, incorrect root, absent or invalid `Date`, no `Valute`
  entries, and no usable currency entries are unusable responses.
- A usable rate table has a valid root/date and at least one usable entry. An entry
  requires code, name, positive numeric nominal, and positive numeric value; invalid
  entries are excluded.
- Transport/network failures are distinct from HTTP errors. They cause the service to
  offer the last successful cache immediately rather than starting date fallback.
- No request is made for a date later than “today,” resolved as the current date in
  the `Europe/Chisinau` time zone when zoneinfo data for it is available in the
  standard library environment; otherwise, use the operating system's current local
  date. Do not add `tzdata` or any third-party dependency.

## Fallback and Cache Effects

On an unusable response, try each of the 10 preceding calendar dates in descending
order. Use the first usable response and report its response date plus the requested
date. If no usable response is found, offer saved data only with explicit user
acceptance. Save a newly fetched response only after successful parse and validation;
unusable responses do not replace the cache.

## Test Boundary

Automated tests MUST use a fake provider or synthetic response. They MUST NOT issue a
request to the live BNM source. Existing captured samples under `docs/samples/` are the
source fixtures to copy into `tests/fixtures/` on the test-stage branch.
