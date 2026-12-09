# PRAMAAN handoff · 9 December 2026, 22:16 IST

**Continue from this checkout.** The owner wants to deploy on Render Free themselves and explicitly chose to keep this build local. The application, media and deployment changes span modified and untracked files. HEAD when checked was `d9fd5be` on `main`. A fresh clone of that commit will omit working-tree changes. No public Render instance, platform receipt or final judged revision was verified. Read [PROJECT_MASTER.md](../PROJECT_MASTER.md) for the full brief.

## Local verification completed at resume

The working tree passed 49 Python tests including the rendered PDF cases, the JavaScript syntax check, and 62/62 authored development comparisons. The CLI fixture succeeded with an isolated SQLite file. The local preview was restarted on port 8787 and its readiness endpoint reported database access.

The rebuilt Docker image (manifest `fc278db42632`) ran the normal CLI fixture with networking disabled on both SQLite and a dedicated local PostgreSQL database. The container used 0.1 CPU, 512 MiB, one worker and the Blueprint's PDF and cookie settings. Two live CLI attempts used disposable SQLite. Both retrieved the filing via Figurewell after EDGAR HTTP 403, plus GOV.UK news and derived sentiment. The first timed out during the business analyst stage. The second, `1bbf18e96fd5ccb28a2f2619dce203ab`, completed the Gemini debate. Both exited degraded with a withheld forecast because the stock, benchmark and calendar bundle was unavailable.

The source archive was extracted into a fresh directory and passed `make bootstrap fixture evaluate` without a local environment file. Its contents included the migrations for both databases, PostgreSQL requirements, Render configuration, screenshots, recording and handoff. Private environment and runtime state were excluded. The mixed live/fixture recording has a 63.75-second H.264 stream and 14 English captions. Rebuild and retest the archive after further source or media changes.

## Next actions

1. An operator with a suitable market-data grant can configure the equity, index and calendar bundle described in [MARKET.md](MARKET.md). Run a fresh live smoke and inspect reference times and maturity before advancing V0/V1. Execution additionally requires authorized liquidity and corporate-action observations.
2. The owner can deploy the local delivery on Render Free, then verify the public fixture, live refresh, challenge and restart as described in [DEPLOY.md](DEPLOY.md). Record the URL and revision.
3. Use [SUBMISSION.md](SUBMISSION.md) for the owner-controlled repository, media and platform handoff. The broader product gates below remain open.

## Implemented and verified

| Area | Working behavior and evidence |
|---|---|
| Actual company research | Retrieved FY2026 Infosys Form 20-F annual revenue for two periods, matched to the original filing. The application fallback uses the Figurewell CC0 SEC dataset because direct EDGAR access returned 403. It also retrieves current GOV.UK coverage and derives sentiment. The filing comparison produced +4.57%. [Source register](SOURCES.md) |
| Real model | The replacement Gemini key is configured privately in the ignored local environment. Gemini 3.1 Flash-Lite completed all seven stages on synthetic evidence and on live filing/news evidence. Live run `27c0b20ef4ec3c1b425c43ef0202072c` completed the debate and withheld its forecast on missing market references. A separate captured run is documented in DEMO.md. Intermittent timeouts and 503s occurred. The adapter has bounded retry, deadlines and usage logs. Never print or package credentials. |
| Challenges and PDF | Frozen branches handle unsupported claims, amended filings, synthetic issuer withdrawals, removal sensitivity, changed official bulletins and derived sentiment dependencies. Reused revisions cannot enter live scoring. The PDF intake compares extracted text with raster OCR before independent corroboration. Includes multipage, disagreement, admission-limit and unsupported cases. [Challenges](CHALLENGES.md) · [PDF scope](PDF.md) |
| Paper accounting | Root fixture accounts exercise a nonzero fill, integer accounting, slippage/fees, order retries, terminal cancellation, concurrent buys, policy tightening, drift reductions, persistent drawdown/reset, splits and dividends. Run `python3 -m desk.paper` for the action rehearsal. Fills remain confined to the fixture. [Accounting policy](PAPER.md) |
| Forecast history | SQLite and PostgreSQL persist prospective revisions and outcome/correction history. The workspace scoreboard deduplicates events, excludes branches and scores the first eligible issue. The operator import validates maturity and exact-session observations. No prospective prediction has matured. [Forecast lifecycle](FORECASTS.md) |
| Market intake | Server-side policy and reference bundle are validated together, including rights scope, issuer/units, actual session times, freshness, 20 future sessions and model-sharing permissions. Disabled by default. The new end-to-end restricted-data test used a model double and disposable values. It does not establish real feed access. [Market contract](MARKET.md) |
| Render Free | Blueprint, Dockerfile, readiness route, PostgreSQL backend and migrations are implemented. The blueprint passed Render's official JSON schema. Independent checks exercised PostgreSQL through the HTTP fixture path and verified records after process restart. At 0.1 CPU / 512 MiB, the local container checked a short PDF in 3.30 s and the first three pages of a 40-page document in 7.40 s with the Render settings. No hosted URL has been tested. |
| Independent review | [REVIEW.md](REVIEW.md) records expectations, failures and retests, including two forecast-time errors, OCR model file permissions, insufficient free-tier wall time, cross-workspace isolation and unfamiliar synthetic evidence. Reviewed cases are functional tests, not a predictive performance estimate. |

## Remaining gates

| Gate | Status and dependency |
|---|---|
| V0/V1 live path | Blocked on genuine authorized latest-session INFY and NIFTY 50 reference data and a calendar through maturity. The paper simulator also needs eligible execution observations and corporate-action coverage. A noncommercial hackathon does not by itself extend NSE informational access to public simulation. The source register links the applicable terms. |
| V2 | Substantial fixture and live bulletin coverage. Real issuer-withdrawal discovery and broad unfamiliar filing ingestion still have source/coverage limits. PDF review is English and bounded to the first three pages. |
| V3 | Paper and forecast lifecycle verified locally. Live execution integration, real maturity evidence and forward scores are outstanding. |
| V4 | One verified company. Independent functional cases exist. Broader multi-sector coverage, all live acceptance cases and deployed reliability remain open. |
| V5 | Local media, source, deployment and submission instructions exist. Public judged URL, final packaged/frozen revision, public rerun and both platform receipts remain pending. Render Free PostgreSQL expires after 30 days; see the export procedure in DEPLOY.md. |

## Local operational notes

- SQLite defaults to `.state/desk.sqlite`. PostgreSQL uses `DESK_DATABASE_URL` with `DESK_DB` unset or empty. SQLite is preferred whenever `DESK_DB` is nonempty, including values loaded from `.env`.
- This session created an ignored disposable PostgreSQL cluster at `.state/pg-test`, socket `.state/pg-sock`, port 15470, and a Python environment at `.state/pg-venv`. These can be reused for local verification if present. They contain test data and are excluded from delivery. PostgreSQL SQL migrations live in `migrations/postgres/`; SQLite uses `migrations/001.sql` through `005.sql`.
- `make live-smoke` deliberately exits nonzero when the report is degraded. Inspect `sources`, `source_issues`, `model`, and `forecast` separately. Missing reference prices should produce a withheld forecast; fixture values must never fill the live gap.
- The public schedule and separate handbook submission timing are in [SUBMISSION.md](SUBMISSION.md). Recheck deadlines before the owner's submission.
