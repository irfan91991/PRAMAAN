# PRAMAAN

PRAMAAN researches Infosys from filings and government news, calculates changes from reported figures, and runs three analysts plus a synthesis judge. Challenge a saved report with text, a permitted URL, a PDF, a hypothetical premise, or a source removal. The comparison records which claims, forecast assumptions and paper decisions changed.

**New agent:** read PROJECT_MASTER.md, then [docs/PROGRESS.md](docs/PROGRESS.md) for the handoff, blockers and first tasks. The [validation record](docs/VALIDATION.md) distinguishes local fixture evidence from live checks.

## Start locally

From the repository root, run `make bootstrap migrate dev` and open http://127.0.0.1:8787. The desk opens a labeled fixture. Inspect a filing or forecast, open the paper portfolio, then use Challenge to compare an item with the saved run. The live refresh button attempts actual sources.

| Command | Purpose |
|---|---|
| `make fixture` | Run the deterministic one-company workflow from the CLI |
| `make verify` | Run Python tests and check browser JavaScript syntax |
| `make evaluate` | Regenerate docs/evaluation.json from the labeled development cases |
| `python3 -m research.model` | Check the configured model with one structured request |
| `python3 -m research.verify_debate` | Exercise the real model over labeled synthetic evidence |
| `make live-smoke` | Exercise the live desk and exit nonzero when degraded |
| `make pdf-reader` | Install the optional pinned PDF extraction dependency on Linux |
| `python3 -m desk.paper` | Exercise a fixture fill, split and dividend with an auditable closing account |
| `make build` | Create the source and demo bundle in dist/pramaan.tar.gz |

The fixture works with Python's standard library. Use Python 3.11 or later and Node for the JavaScript syntax check. SQLite stores local state under .state/. The optional PDF reader also requires libseccomp.so.2. Set GEMINI_API_KEY privately in the ignored .env file and select the Gemini model via PRAMAAN_MODEL. The server reads configuration at startup. Environment settings are listed in .env.example.

## Research, forecasts and paper accounts

The live desk retrieves the Infosys FY2026 Form 20-F comparative revenue figures, recent official GOV.UK bulletins and a vocabulary-based sentiment measure. Each record exposes its source, timestamp and coverage. Gemini 3.1 Flash-Lite makes three independent analyst selections, three cross-examinations and a synthesis selection. Numerical calculations and source eligibility run in application code. The validation record distinguishes live executions from the deterministic fixture.

A forecast estimates the probability of split/bonus-adjusted INFY price return exceeding the NIFTY 50 price-index return over 20 exchange sessions. The method sums weights of explicit judgmental scenarios. An eligible reference requires a permitted equity close, benchmark close and versioned calendar. Current public feeds reviewed for this project do not cover the desk's simulation use. The default live run withholds the forecast; the synthetic fixture exercises the full probability and paper-account path. No prospective accuracy claim is available. [Market input contract](docs/MARKET.md) · [Forecast history and resolution](docs/FORECASTS.md)

The fixture starts with INR 1,000,000 virtual cash. Risk checks run before proposal acceptance and again on fill. One transaction updates cash, positions, fees and ledger history. A branch can propose a different action without changing the parent account. Live paper execution remains disabled. The application is for research and education and promises no returns. OpenAI Codex assisted with development. [Paper accounting](docs/PAPER.md) · [Architecture decisions](docs/DECISIONS.md)

## Requirement coverage

| Requirement | Implemented behavior and verification |
|---|---|
| REQ-01 Company research | Infosys annual filings, attributed news and derived sentiment. Optional validated market intake. Actual licensed equity and benchmark coverage is outstanding. [Sources](docs/SOURCES.md) |
| REQ-02 Analyst debate | Three analyst roles, peer challenges and separate synthesis. The walkthrough uses an actual seven-stage Gemini execution. [Demo](docs/DEMO.md) |
| REQ-03 Defined forecasts | Reproducible finite scenarios, fixed horizon, revision history, exact-session outcome imports and corrections. [Forecasts](docs/FORECASTS.md) |
| REQ-04 Citations | Inspect the filing accession, statement row, archive locator and the operands of the year-on-year calculation. [Source register](docs/SOURCES.md) |
| REQ-05 Evidence checks | Corroboration, issuer withdrawal, time/basis checks and independently tested unfamiliar inputs. [Review](docs/REVIEW.md) |
| REQ-06 Paper risk | Isolated fills, cost accounting, stress limits, partial exits, drawdown recovery and corporate actions. [Policy](docs/PAPER.md) |
| REQ-07 Explanations | Evidence notebook, objections, change conditions, paper effects and paired baseline/challenge results. [Walkthrough](docs/DEMO.md) |
| REQ-08 Guardrails | Research/education labeling, distinct live and synthetic modes, and paper-only accounts. |
| REQ-09 Judge input | Text, official URLs and bounded visually checked PDF excerpts enter the normal comparison pipeline. [Challenges](docs/CHALLENGES.md) · [PDF scope](docs/PDF.md) |
| REQ-10 Delivery | Local source archive, screenshots, captioned video and Render Free Blueprint. Public deployment and platform submission are owner actions. [Deployment](docs/DEPLOY.md) · [Submission](docs/SUBMISSION.md) |

The authored evaluation passed 62 of 62 development comparisons. The independent review records its separate cases, initial failures and retests. [Validation](docs/VALIDATION.md) · [Independent review](docs/REVIEW.md)
