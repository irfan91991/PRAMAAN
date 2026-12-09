# Implementation decisions

## 1. Single-process coordinator and one database file

The original repository contained the PRAMAAN README and the owner’s master guide. Retain the existing name. Start with Infosys (NSE INFY) to verify one workflow before expanding coverage.

Use Python for ingestion, research, orchestration and paper accounting. A browser client uses HTML, CSS and JavaScript. The first deployment targets one coordinator on one persistent Linux volume. SQLite transactions serialize ledger mutations, and foreign keys scope records. This avoids distributing the initial contracts across Go, Python, PostgreSQL and a separate frontend build. Moving to multiple coordinator replicas will require distributed worker leases and a database migration. The implementation uses versioned additive SQL migrations. Python 3.14.10 is the development runtime.

## 2. Frozen comparisons and input authority

Compare against a saved research snapshot. Reuse the prior result when a submission supplies no independently supported change. Save the submission decision and field differences separately. A scenario operates on its own branch. Public links never grant permission to fetch arbitrary hosts. The approved connector determines which independent documents it can retrieve.

## 3. Isolated single-instrument paper rehearsal

The fixture creates an account only for its root run. It targets eight percent of virtual starting cash on a favorable judgmental screen. Prices use integer paise, quantities use whole shares, simulated settlement is immediate. Slippage is 10 basis points and costs are 5 basis points rounded upward. The fixture models a subsequent session using explicit synthetic observations. It caps each order at one percent of observed volume and permits only one pending commitment at a time. Live fills remain disabled until authorized timestamped prices, liquidity, exchange sessions and corporate-action handling can support them.

## 4. Verified Gemini model and partial research

The originally configured Gemini 3.8 Flash returned service errors during verification. Select Gemini 3.1 Flash-Lite by default after its structured connectivity check and complete seven-call debate passed. Operators can still set PRAMAAN_MODEL. With no filing, a permitted bulletin can support the market analyst's coverage discussion. Missing financial evidence still withholds the forecast and paper proposal.

## 5. Persistent free-tier deployment

Render's free web service uses ephemeral storage. Use one free PostgreSQL database in the same region for the hackathon and keep SQLite as the default local store. The same research, ledger and session code runs on both. PostgreSQL advisory transaction locks serialize quota admission and compound account mutations. Its schema has corresponding triggers for fixture-account isolation, terminal order cancellation and prospective issuance. PostgreSQL deployment tests exercised the fixture API across process restarts and independently repeated forecast and accounting checks. Render's database expires after 30 days. [Deployment runbook](DEPLOY.md)

## 6. Working financial inputs and current coverage

The runtime retrieves two annual revenue values from a reviewed, openly licensed SEC data distribution when primary EDGAR access fails. It retains the accession, statement locator, archive locator and raw response digest. A current-session market bundle requires separate, explicit rights and validation. Live research can explain a filing and discuss attributed bulletins while withholding the market forecast. One company remains the verified scope pending a complete permitted live cycle.
