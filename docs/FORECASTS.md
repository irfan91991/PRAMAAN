# Forecast history and outcome review

Each prospective root run publishes its forecast and revision index in one transaction. The workspace forward-results panel scores the first eligible revision of each event. Open a saved run to see the event's issuance times, knowledge cutoffs, prior revision IDs and appended outcomes. Replays, hypotheticals and synthetic forecasts remain outside the forward record. The probability is a judgmental scenario estimate.

The issuer's equity and index closes must refer to the same reference session. The event resolves on the twentieth exchange session in the calendar. A pre-maturity reissue can update the expected date. The first issue retains its reference prices and committed probability for scoring. The desk withholds late revisions once the existing maturity day arrives. A new forecast then requires a fresh reference session.

## Operator outcome import

Use `python3 -m desk.outcomes RUN_ID observations.json` from the server environment. The run ID identifies an indexed live issuance. Supply independently verified final observations from an authorized source. This local operator action is unavailable to the browser, document reader and model. The importer stores the supplied records with the result. It does not independently authenticate a URL supplied by the operator.

The file has `stock` and `benchmark` members. Use JSON null for a missing observation. Otherwise each record requires `symbol`, `session`, positive numeric `close`, `id`, timezone-aware `as_of`, `fixture: false`, an HTTPS `source_url`, and a precise `locator`. The stock additionally requires `split_bonus_price_factor` and `adjustment_source_id`. For a correction, include the last resolution's `previous_id` and a nonempty `correction_reason`.

Import after the maturity day has finished in India. Both observations must match the exact maturity session and instrument, and publication time must reach the applicable close. The ordinary cash-market convention is 15:30 IST. A versioned reference can supply an explicit maturity close for a special session. A missing or incompatible observation yields an unresolved record. A corrected import appends to history. Exact retries return their existing result. [NSE equity market timings](https://www.nseindia.in/static/market-data/market-timings)

The scoreboard reports issued, pending, unresolved and resolved counts, Brier score, log loss and reliability bins. A strict tie scores zero for the outperformance event. The new desk has no measured prospective performance.
