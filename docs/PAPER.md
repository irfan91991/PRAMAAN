# Fixture paper accounting

The ordinary Infosys fixture makes one isolated purchase when its research screen passes. To exercise the same pipeline with corporate actions, run `python3 -m desk.paper`. It creates a separate fixture run, applies a simulated two-for-one split and an immediate INR 1 per-share dividend, and prints the portfolio with its audit trail. A smoke run produced one fill, 132 post-split shares and INR 999,880.49 closing NAV. Live execution still requires a permitted market-data feed, trading-session data and corporate-action observations.

## Policy and execution

The account starts with INR 1,000,000. All cash and marks use integer paise. Orders use whole shares. Purchases target 8% of the starting deposit when eligible. The standard fixture policy caps position exposure at 10% of NAV, sector exposure at 25%, session turnover at 25%, participation at 1% of observed volume and single-scenario loss at 6% of NAV. It retains a 10% cash floor. Slippage rounds 10 basis points of the mark up to a whole paise per share. The fee rounds 5 basis points of executed consideration up to a whole paise.

An account accepts one pending proposal at a time. Proposal retries must match side, quantity, mark, volume, creation and expiry. Legacy orders created before migration 004 retain the original comparison fields. An eligible fill requires a session timestamp inside the order window and receipt within three minutes. A delivery more than three minutes after expiry finalizes the order as expired. Terminal run transitions cancel outstanding orders.

The transaction repeats the checks using the execution mark, volume, existing holdings and current policy. The approval and execution policy versions are visible on each new order. The trusted fixture operator can simulate tightening the position cap to 5% with the named cautious policy. A valid partial sale may reduce an existing exposure or defensive breach while remaining above the entry cap. Ownership, cash, session, liquidity and cost checks still apply.

## Valuation and corporate actions

Each valuation and fill updates the account high-water mark. Reaching 8% drawdown latches defensive mode. A recovery requires a logged operator reset, a valuation at most three simulated minutes old and a drawdown below the trigger. The peak survives liquidation and recovery.

Inventory uses weighted-average acquisition cost including purchase fees. A sale removes a pro-rata share of the total book cost in paise, keeping rounding remainders with the remaining shares. An exact whole-share split or bonus preserves aggregate book cost and scales quantity and mark inversely. For example, a one-for-two bonus is entered as a post-action ratio of three to two. Cash dividends use an immediate settlement convention. The model credits cash to current holders and reduces the simulated mark by the same amount per share on the effective tick. These action conventions preserve NAV at the event.

A split requiring fractional shares or a sub-paise mark, or an unsupported action, records an exception, freezes the affected instrument and withholds NAV. The existing holding is preserved pending reconciliation. Corporate actions cancel pending pre-action orders. The event key, effective time, supplied terms, outcome and version persist together. Duplicate delivery returns the recorded result.

## Stress assumptions

The five synthetic stresses apply equity haircuts of 15% for a broad decline, 25% for technology, 40% for a company gap, 20% for a demand slowdown and 30% for illiquidity. Cash keeps its face value. The resulting loss is shares times the mark times the haircut. New order approval records retain the before and proposed after amounts in INR. Forecast returns exclude ordinary dividends, while settled cash dividends flow into paper NAV.

Run `python3 -m unittest -v tests.test_paper tests.test_desk` for the SQLite integration checks. Corporate-action and policy operations are available to the trusted fixture driver. The challenge API cannot supply accounting events.
