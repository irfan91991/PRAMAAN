# Fixture paper accounting

Each company's synthetic demo makes an isolated purchase when its research screen passes. The demos use shared invented data with distinct instrument and order identities. To exercise the Infosys fixture with corporate actions, run `python3 -m desk.paper`. It creates a separate run, applies a simulated two-for-one split and an immediate INR 1 per-share dividend, and prints the portfolio with its audit trail. A smoke run produced one fill, 132 post-split shares and INR 999,880.49 closing NAV. Live Infosys execution requires a permitted market-data feed, trading-session data and corporate-action observations.

## Multi-instrument rehearsal

Run `python3 -m desk.paper --basket` to exercise a single fixture account with four order proposals. INFY uses the standard fixture research decision. FIX-IT-B, FIX-IT-C and FIX-BANK are invented instruments with operator-supplied test prices. Their proposals exercise risk limits in Technology and Financials. These symbols have no live market or research coverage.

The rehearsal buys INFY, FIX-IT-B and FIX-BANK. The individually eligible FIX-IT-C proposal fails the combined technology sector limit and joint stress budget. It creates a rejected order in the audit trail. The account applies the split and dividend to INFY. Both SQLite and PostgreSQL produced INR 999,685.42 closing NAV, including technology holdings worth INR 159,074.60 and financials holdings worth INR 50,000. The CLI prints its isolated workspace’s positions, sector totals, orders, fills, events and stress losses.

## Policy and execution

The account starts with INR 1,000,000. All cash and marks use integer paise. Orders use whole shares. Purchases target 8% of the starting deposit when eligible. The standard fixture policy caps position exposure at 10% of NAV, sector exposure at 25%, session turnover at 25%, participation at 1% of observed volume and single-scenario loss at 6% of NAV. It retains a 10% cash floor. Slippage rounds 10 basis points of the mark up to a whole paise per share. The fee rounds 5 basis points of executed consideration up to a whole paise.

An account accepts one pending proposal at a time. Proposal retries must match instrument, side, quantity, mark, volume, creation and expiry. Legacy orders created before migration 004 retain the original comparison fields. An eligible fill requires a session timestamp inside the order window and receipt within three minutes. A delivery more than three minutes after expiry finalizes the order as expired. Terminal run transitions cancel outstanding orders.

The transaction repeats the checks using the execution mark, volume, all holdings and current policy. Every held instrument needs a mark within three simulated minutes for approval and execution. An observed price carries its instrument identity. An unrefreshed holding keeps an otherwise eligible fill pending until new marks arrive or the order expires. Sector exposure sums all holdings in each controlled sector. A drift breach in any holding blocks further purchases. The approval and execution policy versions are visible on each new order. The trusted fixture operator can simulate tightening the position cap to 5% with the named cautious policy. A valid partial sale may reduce an existing exposure or defensive breach while remaining above the entry cap. Ownership, cash, session, liquidity and cost checks still apply.

## Valuation and corporate actions

Each valuation and fill updates the account high-water mark. Reaching 8% drawdown latches defensive mode. A recovery requires a logged operator reset, a valuation at most three simulated minutes old and a drawdown below the trigger. The peak survives liquidation and recovery.

Inventory uses weighted-average acquisition cost including purchase fees. A sale removes a pro-rata share of the total book cost in paise, keeping rounding remainders with the remaining shares. An exact whole-share split or bonus preserves aggregate book cost and scales quantity and mark inversely. For example, a one-for-two bonus is entered as a post-action ratio of three to two. Cash dividends use an immediate settlement convention. The model credits cash to current holders and reduces the simulated mark by the same amount per share on the effective tick. These action conventions preserve NAV at the event.

A split requiring fractional shares or a sub-paise mark, or an unsupported action, records an exception, pauses execution across the fixture account and withholds NAV. The existing holding is preserved pending reconciliation. Corporate actions cancel pending pre-action orders. The event key, effective time, supplied terms, outcome and version persist together. Duplicate delivery returns the recorded result.

## Stress assumptions

A broad decline applies a 15% haircut to every position. Separate sector declines apply 25% to each holding in the affected sector. A demand slowdown reduces technology by 20% and financials by 10% together. The company gap and illiquidity stresses apply 40% and 30%, respectively, to the largest single holding. Each scenario sums its affected holdings using their marked values. Cash keeps its face value. The desk compares each complete scenario with the 6% loss budget. New order approval records retain the before and proposed after amounts in INR. Forecast returns exclude ordinary dividends, while settled cash dividends flow into paper NAV.

Run `python3 -m unittest -v tests.test_paper tests.test_desk` for the SQLite integration checks. Corporate-action and policy operations are available to the trusted fixture driver. The challenge API cannot supply accounting events.

## Live paper execution

The workspace live account has its own orders, fills, position, corporate actions and cash. The operator can process a published root INFY forecast with a private one-minute bar delivery. SQLite migration 007 and PostgreSQL migration 003 add the live tables. The fixture basket continues to use its own accounts.

Configure `PRAMAAN_MARKET_POLICY_FILE` and `PRAMAAN_MARKET_BUNDLE_FILE` using the market reference contract. The same active grant must include `XNSE:INFY:EQ:1M`, `XNSE:INFY:CORPORATE_ACTIONS` and the `paper_execution` use. Point `PRAMAAN_EXECUTION_FILE` at an operator-controlled JSON file and replace it atomically as new observations arrive. The grant and delivery must come from a properly licensed provider or its trusted ingestion service. [Market reference contract](MARKET.md)

| Fields | Contract |
|---|---|
| Identity | `schema: live-paper-bar-v1`, `fixture: false`, `product: XNSE:INFY:EQ`, `isin: INE009A01021`, and the grant's `provider` and `agreement_ref`. Include a public-safe `url` at the approved hostname and a precise `locator`. |
| Price and volume | Positive integer `close_paise` and `volume`, with `price_unit: INR paise` and `volume_unit: shares per minute`. Volume belongs to this single minute. |
| Session | Timezone-aware `session_open`, `session_close`, `bar_start`, `bar_end` and `available_at`, plus `trading_status: trading`. The bar is exactly one minute, within the same eligible trading interval, and available by receipt. The provider must exclude suspensions and breaks. The desk accepts a bar within three minutes of its end. For order processing the session close must agree with the published forecast calendar when recorded. |
| Corporate actions | `actions_from` and `actions_through` declare continuous provider coverage through the bar. Cover the prior mark of any holding and the full life of a pending order. The `actions` array is ordered by `effective_at` and `id`. Each event carries `id`, `published_at`, `effective_at` and `kind`. Split and bonus events supply a reduced `numerator`/`denominator` for post-action shares per prior share. Dividends supply integer `paise_per_share`. |

Use `python3 -m desk paper-step RUN_ID` to process the current delivery. The first eligible step may record an order using the current bar for risk checks. A fill requires a later completed bar whose entire interval begins at or after submission. A new order requires time left in the eligible session. A pending order expires after the session close plus three minutes. Order proposals are keyed to the prospective forecast publication. An equivalent rerun can replay the canonical decision. A conflicting payload cannot replace it. Changes to the grant are checked again before the execution or action transaction commits. The order audit shows the cash, quantity, mark, session turnover and stress amounts used by the risk checks.

`python3 -m desk paper-mark RUN_ID` refreshes the associated workspace without issuing a new forecast. `python3 -m desk paper-reset RUN_ID --reason "Operator reason"` requires a fresh valuation and a recovered drawdown. `PRAMAAN_PAPER_POLICY` selects a named immutable policy version such as `paper-infy-cautious-v1`. `PRAMAAN_PAPER_AUTOPROCESS=1` allows the server worker to process current observations every ten seconds. It defaults to off. Corrections requiring manual reconciliation halt valuation. Cash dividends use the provider's effective timestamp and immediate paper settlement. The bar close must reflect applicable actions.

The contract suite exercised 13 cases on SQLite and PostgreSQL with test observations. Genuine market acceptance remains open. The provider must establish source authority, session and action coverage, and rights for public display, retained research and paper execution. The acceptance run must publish a price-backed root forecast, submit an order, receive a later eligible observation, and show one committed fill after a restart and repeat delivery. A provider-specific ingestion service is still needed to publish these files in a deployment. [Source register](SOURCES.md) · [Validation](VALIDATION.md)
