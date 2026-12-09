# Licensed market reference input

**Current status, 9 December 2026.** The desk has a validated intake for a future authorized provider. No such provider or agreement was available for end-to-end verification. The default live run reports the market-data gap. The actual SEC filing, news and sentiment paths are described in [SOURCES.md](SOURCES.md).

## Operator configuration

The desk reads two optional server-side paths on each live collection.

| Setting | File |
|---|---|
| `PRAMAAN_MARKET_POLICY_FILE` | Operator-controlled policy describing the actual granted rights |
| `PRAMAAN_MARKET_BUNDLE_FILE` | One complete snapshot assembled from the authorized provider |

Use regular JSON files on a Linux filesystem outside the web root, repository and submission bundle. Restrict write access to the operator or provider integration. Publish each replacement with an atomic rename on the same filesystem. The application opens each file once, limits it to 128 KiB and rejects duplicate keys or a final-component symbolic link. Paths, credentials and contract documents belong in the private deployment configuration. Evidence exposes the provider name and a **public-safe agreement reference**. Provide public citation URLs without credentials, query strings or fragments.

Only the operator can establish that an agreement actually covers these uses and that the feed is genuine. The intake checks the configured grant, identifiers, schema, dates and consistency. It cannot authenticate a fabricated agreement or a price deliberately mislabeled by a trusted operator. Research participants and uploaded documents have no public route to set either path.

## Policy file

| Field | Contract |
|---|---|
| `schema` | `market-rights-v1` |
| `provider`, `agreement_ref` | Provider name and public-safe grant identifier, each up to 240 characters |
| `source_host` | Exact lowercase hostname for public citations to the feed, index and calendar |
| `valid_from`, `valid_until` | Timezone-aware ISO timestamps. The interval includes its start and excludes its end. |
| `products` | Array covering `XNSE:INFY:EQ`, `NIFTY 50:PRICE`, `XNSE:EQUITY_CALENDAR` |
| `uses` | Array covering `current_session`, `public_display`, `research_storage`, `retained_report_display`, `paper_simulation`. Add `external_model_processing` only when granted. |
| `model_recipients` | Required when external model processing is granted. List the allowed provider names (`gemini`, `openai`). The selected provider must appear in both the original and the active grant. |

`retained_report_display` means the agreement permits already-issued public reports and their stored citations to remain available for the desk's retention period. This application retains its research snapshots. An agreement requiring historical data removal needs a retention and redaction implementation before use. The optional model grant applies to the selected model provider. Review it again when changing providers. Reusing observations in a model call requires the original permission and an active current grant.

## Reference file

The root contains `schema` equal to `market-reference-v1`, `kind` equal to `observed`, `fixture` equal to JSON `false`, and the same `provider` and `agreement_ref` as the policy. Set `produced_at` to the timezone-aware publication timestamp for this entire snapshot. The producer must have published it within the preceding 24 hours. A fresh bundle may retain the last valid close during a weekend if the complete current calendar confirms it.

The three required objects are `stock`, `benchmark` and `calendar`. Each has its own `fixture: false`, HTTPS `url` at the authorized host, and precise `locator` identifying the underlying publication row, field or calendar revision.

| Stock and benchmark field | Stock | Benchmark |
|---|---|---|
| `symbol` | `INFY` | `NIFTY 50` |
| `unit` | `INR` | `points` |
| `convention` | `official unadjusted close` | `price index close` |
| `session` | Latest completed local session, YYYY-MM-DD | Same session |
| `value` | Positive decimal string in INR | Positive decimal string in index points |
| `observed_at` | Timezone-aware instant of the session close | Same close instant |
| `available_at` | Actual publication time at or after the close and no later than bundle publication | Same rule |
| Product identity | `exchange: XNSE`, `series: EQ`, `isin: INE009A01021`, `adjustment_basis: split_bonus_factors_at_resolution` | `administrator: NSE Indices Limited` |

The stock price is an unadjusted reference close. Outcome resolution still requires later, supported split/bonus factors and a valid maturity observation. This bundle provides closing references only. It cannot authorize fills or establish liquidity.

The calendar requires `exchange: XNSE`, `segment: EQ`, `timezone: Asia/Kolkata`, a nonempty `version`, source publication `available_at`, declared `latest_completed_session`, and `days`. Include one entry for **every local date**, in order, including holidays and weekends. Each entry has a `date` and `close_at`. Supply JSON `null` for a closure, or a timezone-aware instant on that local date for an open session. The desk derives the latest close from the actual run time. The sequence must cover today's date, the latest completed session and at least 20 future sessions, within the 120-day input limit. Special sessions use their published dates and times. A missing next-year calendar cannot supply that horizon.

The complete packet is validated before any reference enters research. With either file absent, unreadable, expired, stale or inconsistent, the desk reports a coverage gap and continues with other available sources.

## Verification

`python3 -m unittest -v tests.test_market` exercises the public collection entry point and actual forecast-reference parser using temporary files, a simulated provider and a fixed test clock. Its test records and policy are test doubles. They must stay out of operator configuration. The suite covers expiry, subsequent withdrawal of model permission, wrong product and unit, a future publication, missing dates, stale session, synthetic inputs, input limits and whole-bundle rejection.
