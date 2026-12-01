# Data Model: Currency Converter

## Rate

Represents one BNM currency entry.

| Field | Type | Constraints |
|---|---|---|
| `code` | `str` | Non-empty BNM `CharCode`; unique within a rate table. |
| `nominal` | `Decimal` | Parsed from `Nominal`; greater than zero. |
| `value` | `Decimal` | Parsed from `Value`; greater than zero, quoted in MDL for the nominal quantity. |

The per-unit MDL rate is `value / nominal`. Preserve source numeric text as decimal
values; do not route it through a binary float.

## RateTable

Represents a successfully parsed and usable BNM response.

| Field | Type | Constraints |
|---|---|---|
| `rate_date` | `date` | Required real date parsed from the root `ValCurs` `Date` attribute in `DD.MM.YYYY` format. This is the displayed rate date. |
| `rates` | `dict[str, Rate]` | Contains at least one usable entry; keyed by uppercase currency code. |
| `source` | `str` | Constant source label `Национальный банк Молдовы (BNM)`. |

MDL is synthesized as a selectable currency with an MDL rate of Decimal 1; it need
not appear among BNM's `Valute` entries. Entries with absent/invalid codes or names,
non-positive or invalid `Nominal`, or non-positive or invalid `Value` are not usable.
If the response has no usable entries, the entire response is unusable.

## ConversionRequest

Represents the user's submitted request.

| Field | Type | Constraints |
|---|---|---|
| `amount` | `Decimal` | Finite; greater than zero; no more than `999999999999.99`. |
| `from_code` | `str` | Selected source currency code, including MDL. |
| `to_code` | `str` | Selected target currency code, including MDL. |
| `requested_date` | `date` | Valid date no later than “today,” resolved as specified in `spec.md` Assumptions. |

The user-facing parser accepts exactly one decimal separator (`.` or `,`), no grouping
separator, and rejects text containing both separator forms.

## ConversionResult

Represents a computed amount and its provenance.

| Field | Type | Constraints |
|---|---|---|
| `amount` | `Decimal` | Converted amount quantized to 0.01 using `ROUND_HALF_UP`. |
| `rate` | `Decimal` | Effective source-to-target rate computed through MDL; display at no more than six significant decimal digits. |
| `rate_date` | `date` | The date of the selected response, not an inferred publication/effective date. |
| `status` | `str` | `live`, `cached (fetched on <date>)`, or `fallback date used (<used date> instead of <requested date>)`. |

For source and target rates `R_from` and `R_to` measured in MDL per currency unit,
the effective rate is `R_from / R_to`, and the unrounded target amount is
`request.amount * R_from / R_to`. If source and target codes match, the effective
rate is 1. Display rounding of the rate does not feed back into conversion.

## SavedRateResponse

Represents the single restart-persistent cache entry.

| Field | Type | Constraints |
|---|---|---|
| `response_xml` | `str` | Raw BNM XML that was parsed successfully before saving. |
| `fetched_at` | `datetime` | Timestamp recorded at successful retrieval. |
| `rate_date` | `date` | Must agree with the parsed response's `Date`. |

Persist as JSON with ISO-formatted fetch timestamp and rate date. On load, validate
the record and parse its XML again; missing, unreadable, corrupt, or inconsistent data
is treated as no cache. On write, serialize to a temporary sibling file and atomically
replace the cache only after the new response has parsed successfully.

## Service Outcome and State Transitions

The service returns a successful result with one of three provenance statuses or a
typed failure that the GUI can explain. A cached result is returned only after user
acceptance.

```text
Request
  ├─ valid response for requested date ─> live result; save response
  ├─ unusable HTTP/XML response
  │    ├─ first usable earlier response (within 10 calendar days)
  │    │      ─> fallback result; save response
  │    └─ no usable response ─> offer cache or report no rates
  ├─ network/transport failure ─> offer cache or report no rates
  └─ invalid input ─> validation error; no result and no source request

Cache offer
  ├─ accepted ─> cached result with rate date and fetched-on date
  └─ declined / no cache ─> no conversion; application remains open
```

An unusable response never overwrites the last successful cache. A successful response
replaces it atomically only after parsing and validation.
