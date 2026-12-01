# Research: Currency Converter

## Decisions

### Python and Tkinter

- **Decision**: Use Python 3.12, support Python 3.11 as the minimum, and build the
  desktop interface with standard-library `tkinter` and `ttk`.
- **Rationale**: This follows the requested runtime and avoids adding a GUI dependency.
  Keep the code compatible with 3.11 APIs and verify Tk is available in the selected
  Python installation.
- **Alternatives considered**: A third-party desktop GUI toolkit would add a runtime
  dependency without a requirement that needs it.
- **References**: [Python version status](https://devguide.python.org/versions/);
  [tkinter documentation](https://docs.python.org/3.12/library/tkinter.html).

### BNM HTTP access

- **Decision**: Use `urllib.request` with the specified `Mozilla/5.0` User-Agent and
  a 5-second timeout for each HTTP operation. Keep transport errors distinct from
  HTTP responses so the service can immediately offer cache on network failure while
  treating HTTP errors as unusable date responses eligible for fallback.
- **Rationale**: It is in the standard library and provides request headers, timeout,
  and typed HTTP/URL errors. The service can catch `HTTPError` before its `URLError`
  base class to preserve the distinction.
- **Alternatives considered**: A third-party HTTP client is unnecessary. A longer
  timeout conflicts with the user's explicit value.
- **References**: [urllib.request documentation](https://docs.python.org/3.12/library/urllib.request.html).

### BNM XML parsing

- **Decision**: Parse the documented `ValCurs` XML with `xml.etree.ElementTree`.
  Validate the root, real `DD.MM.YYYY` response date, and individual usable entries;
  raise typed parse errors for empty, malformed, missing-date, or no-usable-entry
  responses.
- **Rationale**: The response is a known public XML shape and the standard-library
  parser meets the minimal-dependency requirement.
- **Alternatives considered**: JSON parsing is not an option because BNM provides no
  JSON endpoint. A third-party hardened XML parser is not justified for the specified
  official source and input contract.
- **References**: [ElementTree documentation](https://docs.python.org/3.12/library/xml.etree.elementtree.html);
  existing samples in `docs/samples/`.

### Monetary arithmetic and validation

- **Decision**: Parse user values and BNM numeric text directly as `Decimal`; calculate
  per-unit MDL rates as `Value / Nominal`, and use `ROUND_HALF_UP` to quantize the
  displayed converted amount to two decimal places. Keep calculations at Decimal
  precision and format the effective rate to at most six significant decimal digits
  for display.
- **Rationale**: Decimal arithmetic is required by the constitution and avoids
  introducing binary floating-point error. It also supports the two accepted decimal
  separators without locale-dependent float parsing.
- **Alternatives considered**: Binary floats and locale-dependent implicit parsing are
  disallowed. `ROUND_HALF_EVEN` is inconsistent with the specified half-up rule.
- **References**: [decimal documentation](https://docs.python.org/3.12/library/decimal.html);
  `spec.md`, FR-005 through FR-008.

### Local cache

- **Decision**: Store a JSON record containing the last validated raw XML response,
  fetch timestamp, and rate date. Resolve the Windows location from `%LOCALAPPDATA%`;
  use a per-user home-directory application folder on other platforms. Write a
  temporary file beside the cache and replace the old file atomically only after
  successful parse and validation. Treat unreadable or corrupt cache as absent.
- **Rationale**: Keeping raw XML preserves the successful source response, while
  metadata supports accurate cached provenance and restart behavior. A same-directory
  replace avoids exposing a partially written cache.
- **Alternatives considered**: In-memory-only cache fails restart persistence.
  Writing directly over the cache risks corrupting the last successful copy.
- **References**: [os.replace documentation](https://docs.python.org/3.12/library/os.html#os.replace);
  user-selected cache and persistence requirements.

### Provider and service boundaries

- **Decision**: Define a provider method `fetch(date) -> raw XML text` and a BNM
  implementation. Translate HTTP errors into a typed unusable-response error and
  transport failures into a typed network error. The service owns parse, date
  fallback (selected date then each of the 10 preceding calendar dates), cache
  offering, status, and conversion orchestration. Inject provider and clock.
- **Rationale**: The distinction makes retry behavior deterministic and allows service
  tests to use fakes without reaching the real network.
- **Alternatives considered**: Putting HTTP calls in conversion or GUI code would
  couple business logic to the network and prevent the required offline testing.

### Tkinter concurrency

- **Decision**: Run blocking requests in a worker thread and return outcomes to the
  Tk main thread with `after`; only the main thread touches widgets. Disable Convert
  while inputs are incomplete or a request is active.
- **Rationale**: Network waits must not block Tk's event loop. Main-thread widget
  updates follow Tkinter's threading model and simplify state handling.
- **Alternatives considered**: Synchronous requests would freeze the window;
  adding an asynchronous framework would add a dependency and complexity.
- **References**: [Tkinter threading model](https://docs.python.org/3.12/library/tkinter.html#threading-model).

### Tests and launch

- **Decision**: Use pytest as the only development dependency, with
  `python -m pytest` from the repository root. Configure the `src` import path with
  pytest's built-in `pythonpath` setting. Launch with `python -m currency_converter`
  while `src` is on `PYTHONPATH`.
- **Rationale**: This satisfies the requested command and src-layout imports without
  runtime packaging dependencies. Provider fakes and local XML fixtures keep tests
  offline.
- **Alternatives considered**: Installing an additional runtime package or adding a
  build backend is unnecessary for the requested entry point.
- **References**: [pytest getting started](https://docs.pytest.org/en/stable/getting-started.html);
  [pytest configuration](https://docs.pytest.org/en/stable/reference/reference.html#confval-pythonpath).

## Resolved Design Details

- A weekend response with a valid full rate set is accepted as-is; do not infer an
  earlier rate date from equal values. Display the response `Date` and weekend note.
- The fallback window counts calendar days strictly earlier than the requested date,
  up to and including requested date minus 10 days. Try dates in descending order.
- Network/transport failure immediately offers cache, if present; it does not initiate
  a series of fallback requests. HTTP errors and unusable parsed responses do initiate
  fallback.
- Cache use is a user-confirmed choice, never an implicit success-shaped fallback.
- The 3-second success criterion applies to a normal connection with a usable requested
  date. The 5-second per-request timeout bounds a single stalled operation; a sequence
  of HTTP date fallbacks can take longer. The UI remains responsive throughout.
- The date default follows the Chisinau calendar date in the feature specification.
  Runtime remains standard-library-only; deployment must provide a local clock/time
  zone suitable for the intended Moldova audience.
- No open technical clarifications remain for planning. Effective-rate rounding is a
  display-only formatting decision and MUST NOT affect the amount calculation.
