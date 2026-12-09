# Fixture paper accounting

The ordinary Infosys fixture makes one isolated purchase when its research screen passes. To exercise the same pipeline with corporate actions, run `python3 -m desk.paper`. It creates a separate fixture run, applies a simulated two-for-one split and an immediate INR 1 per-share dividend, and prints the portfolio with its audit trail. A smoke run produced one fill, 132 post-split shares and INR 999,880.49 closing NAV. Live execution still requires a permitted market-data feed, trading-session data and corporate-action observations.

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

## Live execution dependency and acceptance

Live research can publish a research proposal after its filing, model and market reference checks pass. A workspace has a separate live virtual-cash account. The application currently has no live order writer or live fill source. Existing transactional order, fill, mark and action tables are attached to a root fixture run. Both databases enforce that boundary. The current provider contract supports historical closing references for forecasting. Its schema has no executable quote, eligible intraday interval, volume window or corporate-action event stream. The local configuration check on 9 December found neither market input path configured. [Market input contract](MARKET.md) · [Source register](SOURCES.md)

A provider integration requires an actual rights grant for storing and displaying the intended quote, volume, calendar and action data and using them in the public paper simulator. Its source documentation and genuine sample deliveries must establish the following semantics.

| Input | Fields and behavior to verify |
|---|---|
| Session | Exchange, segment, local session date, versioned tradable intervals and exceptions including suspensions or a shortened session. These determine whether the market is open and the first eligible session expiry. |
| Quote and liquidity | Exchange instrument identity, INR/paise conversion, observation, source-availability and receipt times, provider sequence or revision ID, volume units and the exact observed volume interval. An accumulating daily volume cannot be reused as fresh incremental liquidity for every order. |
| Corporate actions | Instrument, stable event/revision identity, publication and effective times, ratio or cash entitlement and a completeness boundary through the proposed execution time. An empty action list needs a provider statement of coverage. |
| Operator authority | Authenticated provider origin or a controlled provider ingestion service, active product-specific grant, bounded retrieval, and a dated source locator retained with the order and fill. An uploaded document, model result or participant claim has no execution authority. |

The live coordinator needs durable workspace-scoped holdings, orders, fills, corporate actions and policy state. A successful root live run can submit a canonical proposal to that writer. An operator-controlled consumer must process later observations, account for intervening actions and recheck active rights, execution costs, liquidity, cash, marks, policy version and deadlines in the same transaction as a fill. Replay, comparison and scenario runs retain their current proposal-only behavior. Fill observation time must follow the live order's actual submission time. The account's state and audit records must survive service restarts.

Release verification requires a genuine licensed market session with a published root live forecast, a paper order, a subsequent eligible observation and one committed fill. Replay the original delivery after a process restart and verify one cash/position effect. Independently test quote/volume unit mismatches, closed or suspended sessions, stale data, revoked permissions, intervening policy and action changes, concurrent orders, per-observation liquidity and workspace isolation. A source outage or incomplete action coverage must leave the order pending, expired or explicitly halted with its reason. The multi-instrument fixture exercises accounting and risk while this live gate remains open.

### Agent handoff

The multi-instrument fixture is implemented in `desk/paper.py`, SQLite migration 006 and PostgreSQL migration 002. Its focused lifecycle suite passed on SQLite and the basket rehearsal produced the reported result on both backends.

A paused private prototype is preserved in the local ignored directory `.state/live-paper-draft/`. It contains an initial private bar/action input parser, a partial operator processing function and draft migrations for separate live books, orders, fills and actions. It is excluded from the runtime and source distribution. Resume by reviewing the input and holdings contracts, completing public-safe portfolio reads, explicit no-action and remediation semantics, policy reset, CLI and expiry handling, then adding unit, cross-backend workflow, migration and restart tests. Verify corporate-action entitlement, stale and corrected observations, overlapping liquidity windows, durable no-action/retry behavior, cancellation, any required active grant checks and elapsed time at commit. A genuine licensed provider session and operator agreement are still required for live acceptance.
