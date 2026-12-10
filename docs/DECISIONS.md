# Implementation decisions

## 1. Single-process coordinator and one database file

The original repository contained the PRAMAAN README and the owner’s master guide. Retain the existing name. Start with Infosys (NSE INFY) to verify one workflow before expanding coverage.

Use Python for ingestion, research, orchestration and paper accounting. A browser client uses HTML, CSS and JavaScript. The first deployment targets one coordinator on one persistent Linux volume. SQLite transactions serialize ledger mutations, and foreign keys scope records. This avoids distributing the initial contracts across Go, Python, PostgreSQL and a separate frontend build. Moving to multiple coordinator replicas will require distributed worker leases and a database migration. The implementation uses versioned additive SQL migrations. Python 3.14.10 is the development runtime.

## 2. Frozen comparisons and input authority

Compare against a saved research snapshot. Reuse the prior result when a submission supplies no independently supported change. Save the submission decision and field differences separately. A scenario operates on its own branch. Public links never grant permission to fetch arbitrary hosts. The approved connector determines which independent documents it can retrieve.

## 3. Isolated single-instrument paper rehearsal

The fixture creates an account only for its root run. It targets eight percent of virtual starting cash on a favorable judgmental screen. Prices use integer paise, quantities use whole shares, simulated settlement is immediate. Slippage is 10 basis points and costs are 5 basis points rounded upward. The fixture models a subsequent session using explicit synthetic observations. It caps each order at one percent of observed volume and permits only one pending commitment at a time. Live fills remain disabled until authorized timestamped prices, liquidity, exchange sessions and corporate-action handling can support them.

## 4. Groq as the primary model

Groq’s GPT-OSS 120B is the default after all seven model stages validated on synthetic evidence and a live TCS filing run. Groq publishes the same free-tier limits for GPT-OSS 120B and 20B, and both completed the synthetic debate. The adapter uses JSON mode and checks each selection against its evidence and allowed choices. Set `PRAMAAN_MODEL_PROVIDER` and `PRAMAAN_MODEL` to use another provider and model. With no filing, a permitted bulletin can support the market analyst's coverage discussion. Missing financial evidence still withholds the forecast and paper proposal. [Groq rate limits](https://console.groq.com/docs/rate-limits)

## 5. Persistent free-tier deployment

Render's free web service uses ephemeral storage. Use one free PostgreSQL database in the same region for the hackathon and keep SQLite as the default local store. The same research, ledger and session code runs on both. PostgreSQL advisory transaction locks serialize quota admission and compound account mutations. Its schema has corresponding triggers for fixture-account isolation, terminal order cancellation and prospective issuance. PostgreSQL deployment tests exercised the fixture API across process restarts and independently repeated forecast and accounting checks. Render's database expires after 30 days. [Deployment runbook](DEPLOY.md)

## 6. Working financial inputs and current coverage

The runtime retrieves two annual revenue values from a reviewed, openly licensed SEC data distribution when primary EDGAR access fails. It retains the accession, statement locator, archive locator and raw response digest. A current-session market bundle requires separate, explicit rights and validation. Live research can explain a filing and discuss attributed bulletins while withholding the market forecast. One company remains the verified scope pending a complete permitted live cycle.

## 7. Multi-company forecasts and the hackathon demo

Open the existing reference intake to every catalog symbol. A shared index close and exchange calendar accompany a validated stock close selected by symbol and ISIN. Accept the original single-stock bundle and an optional symbol-keyed stock map. The existing run and fixture portfolio schemas already store symbols, so the change requires no migration.

Give each company an explicitly synthetic demo using the same financial and market assumptions. This keeps the workflow available without market credentials, preserves the existing Infosys fixture, and isolates paper fills by run. Keep the genuine execution workflow scoped to Infosys until later market observations can be verified. Exercise both reference formats, all 14 demo fills, amendments, and account persistence after a PostgreSQL server restart. [Market contract](MARKET.md) · [Verification](VALIDATION.md)

## 8. Use the next annual filing as the primary live target

Making the market event the only lead result left otherwise useful research with a withheld status. Lead with a filing outlook from two comparable reported annual values. Repeat the observed annual rate to the next future fiscal year-end and show the formula, target, input vintage and assumptions. Match later results by issuer, metric, basis, currency, unit and period. Show a retrospective check when there are three comparable actuals. This gives the reader a question the next official report can answer.

Store the filing outlook in the saved run and compare subsequent published figures from recent live root runs in the same workspace. Financial evidence, branch isolation and live paper policy retain their existing authority boundaries. The original market event continues as an optional track with its separate prerequisites. No database migration is needed. [Current verification](VALIDATION.md)
