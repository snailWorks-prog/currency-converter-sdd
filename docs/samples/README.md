# Sample BNM responses

Captured on 2026-12-01 from https://www.bnm.md/en/official_exchange_rates?get_xml=1&date=DD.MM.YYYY

- bnm-weekday.xml: Friday 27.11.2026, regular business day.
- bnm-weekend.xml: Sunday 29.11.2026. BNM returns a full set of rates (same EUR/USD values as Friday), Date attribute echoes the requested date.
- bnm-holiday.xml: 01.01.2026 (public holiday). Full set of rates returned.
- Future date (15.06.2027): HTTP 404, no body. No sample file.

Empty, malformed and error responses are synthesized in unit tests.
