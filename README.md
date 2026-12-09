# PRAMAAN

PRAMAAN researches 14 NSE-listed companies across 11 sectors using published financial records and government news, calculates changes from reported figures, and runs three analysts plus a synthesis judge. Challenge a saved report with text, a permitted URL, a PDF, a hypothetical premise, or a source removal. The comparison records which claims, forecast assumptions and paper decisions changed.

**Try the desk.** Open Research, choose a company by sector, and select **Refresh live research**. Click a financial citation, then open **Published claims → Reproduce calculation**. Use **Challenge this thesis** to add evidence or run a hypothetical. The change report links back to the saved baseline. [Captioned walkthrough](docs/media/desk-demo.mp4) · [Screenshots and demo script](docs/DEMO.md)

**Release status.** All 14 companies passed local source-to-dossier verification through HTTP. Annual financial sources include SEC filings, issuer releases and a government survey. The owner has no authorized provider for current NSE and NIFTY 50 closes and the calendar through maturity. Live forecasts therefore show **Withheld**. The fixture demonstrates a probability and a simulated fill. Public Render deployment and competition submission are pending. [Implementation audit and open gates](docs/MASTER_AUDIT.md)

## Run locally

Use Python 3.11 or newer and Make. Node is required for the JavaScript syntax check. On Linux, PDF verification also needs pip, compatible binary wheels and `libseccomp.so.2`. From the repository root:

```sh
make bootstrap
make migrate
make dev
```

Open [the local desk](http://127.0.0.1:8787). A new browser session starts with a labeled fixture. No external credential is needed for this path. The service uses SQLite at `.state/desk.sqlite` by default and applies migrations on startup. Set `DESK_DB` to a fresh path for an isolated rehearsal.

For live research, configure the server using the names in [.env.example](.env.example) and restart it. The verified provider is Gemini with `GEMINI_API_KEY` and `PRAMAAN_MODEL=gemini-3.1-flash-lite`. The optional OpenAI adapter uses `PRAMAAN_MODEL_PROVIDER=openai`, a selected model and `OPENAI_API_KEY`. For PDF intake, run `make pdf-reader` before starting the service. [PDF setup and input limits](docs/PDF.md)

| Command | What it verifies or produces |
|---|---|
| `make fixture` | A synthetic dossier, probability and isolated paper account |
| `make verify` | Python tests and JavaScript syntax. Install the optional PDF reader for full coverage. |
| `npm ci --prefix ui && make verify-accessibility` | Run the pinned DOM accessibility checks on Node 22.12 or newer. |
| `python3 -m scripts.evaluate_holdout` | Rerun the 15 preregistered HTTP comparisons in an isolated checkout. |
| `make evaluate` | Named development cases and timings in `docs/evaluation.json` |
| `python3 -m research.model` | One structured call to the configured provider |
| `python3 -m research.verify_debate` | Real model calls over synthetic evidence |
| `python3 -m desk live-smoke --symbol TCS` | Source and model checks for a selected company. A degraded result exits nonzero and lists the missing inputs. |
| `python3 -m desk.paper --basket` | Multi-instrument fixture rehearsal, sector limits and corporate actions |
| `make build` | Source, migrations, Render configuration and demo media in `dist/pramaan.tar.gz` |

## Research and evidence

| Source | Companies | Latest reviewed annual period |
|---|---|---|
| Reviewed SEC filings | Infosys, Wipro, Dr. Reddy’s Laboratories, HDFC Bank | FY2026 |
| Reviewed issuer disclosures | TCS, Reliance Industries, Maruti Suzuki, Hindustan Unilever, Sun Pharma | FY2026 |
| Government Public Enterprises Survey | Coal India, SAIL, Indian Oil, NTPC, Bharat Electronics | FY2025 |

Each company has a dated source, locator and comparative calculation. HDFC Bank uses net interest revenue. The public-enterprise reports disclose net profit for the named entity with the report’s consolidation scope shown. News and sentiment are available where the bounded GOV.UK source has qualifying coverage. The selector labels FY2025 survey evidence separately from FY2026 financials. [Company evidence and verification](docs/COMPANY_COVERAGE.md)

The reviewed FY2026 Infosys Form 20-F supplies two years of consolidated revenue, net profit, operating cash flow, current assets and current liabilities. Each observation has a statement locator, reporting period, unit and source record. The desk calculates year-on-year revenue change, cash flow as a percentage of net profit and the current ratio. The two sides of a financial ratio must belong to the same issuer, filing, reporting period, currency and basis. Quarterly results and comparable-company valuation remain open.

The news connector looks for English GOV.UK announcements naming the selected issuer from the preceding 30 days. The sentiment measure counts vocabulary in the retained passages and exposes its corpus. Filing retrieval falls back to a reviewed CC0 distribution of SEC data when direct EDGAR access fails. Publication, observation and retrieval times are recorded separately. [Sources, freshness and terms](docs/SOURCES.md)

Three analysts take independent first passes, each selects a peer objection, and a separate judge synthesizes the result. The model selects from bounded arguments and cites admitted evidence IDs. Application code validates selections, calculates financial values, checks source eligibility and writes the paper ledger. Source documents, judge submissions and model responses have no accounting authority. The run audit exposes model attempts, latency and available token usage. OpenAI Codex assisted with development. [Architecture decisions](docs/DECISIONS.md)

## Challenge a saved thesis

1. Open a completed research run and select **Challenge this thesis**. Text, a supported public URL or a PDF enters the evidence check. A submitted document retains its channel and provenance. The PDF reader compares visible English text with extraction on up to three pages of a document within its size and page limits.
2. Select **Run a hypothetical scenario** to change an assumption. For the fixture, try `stock return -5 percentage points`. Select **Compare without a source** to examine a dependency.
3. Inspect the decision, the before/after claims, the forecast and the paper consequence. An uncorroborated item reuses the previous decision. The saved baseline remains available in history. The browser shows progress during analysis and can cancel active research.

Each browser session owns its runs and portfolio. Live refresh acquires a new snapshot. A comparison freezes the parent and records newly corroborated evidence separately. [Supported challenge sources and examples](docs/CHALLENGES.md)

## Forecast and paper accounting

The target is whether the stock's split/bonus-adjusted price return strictly exceeds the NIFTY 50 price-index return from a shared closing session to the twentieth subsequent exchange session. Ordinary dividends are excluded on both sides. The probability sums the judgmental weights of outcomes in which the stock wins. Both instruments can lose value in a winning relative outcome. Event revisions and maturity corrections are retained. The scoreboard uses the first eligible issue and shows Brier score, log loss and reliability-bin counts when events resolve. No forward accuracy has been established. [Market input contract](docs/MARKET.md) · [Outcome import and scoring](docs/FORECASTS.md)

The fixture begins with INR 1,000,000 in virtual cash. Orders use whole shares, a 1% volume participation cap, 10 basis points of slippage and a 5 basis point fee. Position, sector, cash, stress, turnover and drawdown checks govern the account. A fill commits cash, holdings, fees and ledger entries in one transaction. The basket rehearsal uses synthetic instruments and joint stresses. Splits and dividends have explicit accounting rules. This is an educational paper simulation with no brokerage connection or promised returns. [Paper policy and settlement](docs/PAPER.md)

The live paper writer consumes a separate operator-authorized minute-bar feed and records orders and fills against canonical root forecast publications. Its controlled tests ran on SQLite and PostgreSQL. Verification with genuine licensed reference and execution data is still pending. [Operator setup](docs/PAPER.md#live-paper-execution)

## Deploy and recover

Build locally with `docker build -t pramaan-desk:local .`. The Render Blueprint supplies a Docker service and PostgreSQL. Set the provider secret privately. For PostgreSQL use `DESK_DATABASE_URL` and leave `DESK_DB` empty. Use `COOKIE_SECURE=1` with HTTPS. Check `/health` for the process and `/ready` for storage, then run a fixture and a live refresh to check the dependencies themselves.

If a provider fails, inspect **Source coverage** and **Run details and limitations**, or use the dated walkthrough for a demonstration. A fresh live refresh creates a separate attempt. The runbook covers migrations, restart recovery, free-tier database expiry and backups. [Render deployment](docs/DEPLOY.md) · [Submission checklist](docs/SUBMISSION.md)

## Requirement coverage

| Requirement | Implemented behavior and verification |
|---|---|
| REQ-01 Company research | 14 companies with cited annual observations. News and sentiment where available. Licensed equity and benchmark coverage is outstanding. [Sources](docs/SOURCES.md) |
| REQ-02 Analyst debate | Three analyst roles, peer challenges and separate synthesis. The walkthrough uses an actual seven-stage Gemini execution. [Demo](docs/DEMO.md) |
| REQ-03 Defined forecasts | Reproducible finite scenarios, fixed horizon, revision history, exact-session outcome imports and corrections. [Forecasts](docs/FORECASTS.md) |
| REQ-04 Citations | Inspect the filing accession, statement row, archive locator and the operands of the year-on-year calculation. [Source register](docs/SOURCES.md) |
| REQ-05 Evidence checks | Corroboration, issuer withdrawal, time/basis checks and independently tested unfamiliar inputs. [Review](docs/REVIEW.md) |
| REQ-06 Paper risk | Fixture ledger and separate live paper writer. Controlled verification covers costs, policy, expiry, drawdown and corporate actions. Licensed live acceptance is pending. [Policy](docs/PAPER.md) |
| REQ-07 Explanations | Evidence notebook, objections, change conditions, paper effects and paired baseline/challenge results. [Walkthrough](docs/DEMO.md) |
| REQ-08 Guardrails | Research/education labeling, distinct live and synthetic modes, and paper-only accounts. |
| REQ-09 Judge input | Text, official URLs and bounded visually checked PDF excerpts enter the normal comparison pipeline. [Challenges](docs/CHALLENGES.md) · [PDF scope](docs/PDF.md) |
| REQ-10 Delivery | Local source archive, screenshots, captioned video and Render Free Blueprint. Public deployment and platform submission are owner actions. [Deployment](docs/DEPLOY.md) · [Submission](docs/SUBMISSION.md) |

The current build passed 83 Python tests, 62 authored comparisons and 15 preregistered HTTP workflow checks. The Chromium demo and accessibility checks cover local research and challenge workflows. The audit distinguishes these results from genuine market acceptance, prospective accuracy and deployment. [Validation](docs/VALIDATION.md) · [Master audit](docs/MASTER_AUDIT.md)
