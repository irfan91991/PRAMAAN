# Master implementation audit · updated 10 December 2026

**Current hackathon workflow.** Live research now leads with a cited annual filing outlook and a watchlist that matches later official results. All 14 companies support this path without market prices. The original V0–V1 market-reference gates and the genuine paper-fill acceptance cases still apply to the optional market track. This is a product alternative for the hackathon, with the original brief kept as the acceptance record for share-price forecasts. [Decisions](DECISIONS.md) · [Fresh verification](VALIDATION.md)

**Verdict.** PRAMAAN delivers a 14-company research desk spanning 11 sectors, a synthetic forecast and isolated paper demo for each company, and a separately persisted live Infosys execution workflow tested with controlled observations. The market intake now accepts authorized reference closes for all 14. Genuine live forecasting and execution remain blocked on actual market data. The final public build and submission verification remain open.

## Hackathon continuation · 10 December 2026

| Gate | Current evidence and remaining acceptance |
|---|---|
| V0–V1 | Real filings, news and Gemini work. Authorized same-session Infosys and NIFTY 50 closes and an official calendar through maturity are still needed for the first genuine price-backed run. The synthetic demo also covers the full workflow without credentials. |
| V2 | A normal HTTP challenge added Wipro's real quarterly disclosure to an annual baseline saved by the prior release. Gemini validated seven stages and recorded the filing as an input to its selections. Claims and synthesis changed. The parent report and live paper account were preserved. GOV.UK publisher withdrawals now retire dependent passages and tone for any covered issuer. That path has controlled tests. A genuine unfamiliar issuer retraction and broader source coverage remain open. |
| V3 | Controlled verification shows a reviewed adverse filing can change the judgmental probability without changing the price reference or event identity. All 14 synthetic demos verify forecast and fill isolation. A genuine eligible issue and later authorized Infosys execution observation are still needed to close live acceptance. |
| V4 | The PostgreSQL-backed HTTP rehearsal returned 64 dated financial records across 14 companies and tested their isolated fixture fills. A server restart preserved all 14 fixture accounts. A different session received HTTP 404. Financial sourcing with the model disabled took 1.48 s p50 and 2.57 s p95 in this local 14-run sample. Full live C01–C24 and a hosted rehearsal are pending. |

Chromium covered all three views at 320 and 390 px, dated source removal, switching to Portfolio while a comparison is in flight and the rendered PDF route. The public demo can show a real dossier beside the separately labeled simulation. [Current verification](VALIDATION.md) · [Operator market setup](MARKET.md)

The current assessment starts from committed revision `0ede346` and includes the working tree's execution corrections, verification and documentation. The master guide defines the acceptance gates. The benchmark and execution tests use controlled inputs. A browser run retrieved real filing and news data and completed the remote model debate while withholding its market forecast.

The roster expansion passed source-to-dossier verification on all 14 companies. The reports include nine FY2026 issuers and five historical FY2025 Public Enterprises Survey respondents. This validation covers cited financial research for every issuer. Live paper execution is scoped to Infosys. [Coverage and checks](COMPANY_COVERAGE.md)

## Requirement findings

| Requirement | What works | Remaining evidence or implementation |
|---|---|---|
| REQ-01 · Company inputs | Infosys annual financials with source and cell locators, GOV.UK bulletin intake, derived sentiment, market reference importer | No verified authorized real stock/benchmark pair. Business-driver and comparable valuation fields have coverage gaps. |
| REQ-02 · Analyst debate | Three independent analyst calls, three cross-examination calls and a separate judge. Seven actual Gemini stages previously recorded. | Arguments and return alternatives are constrained selections. No general analyst-directed investigation or full accepted/rejected argument record. |
| REQ-03 · Forecast | Judgmental weights, strict outperformance probability, event/revision identity, 20-session calendar, append-only corrections and first-vintage scoring | Live run withheld for missing references. No genuine forward score or demonstrated live shock revision. |
| REQ-04 · Citations | Source links, visible passages, filing accessions and metric locators, reproducible financial calculations. Previous review checked 10/10 statement figures and 5/5 calculations. | Selected financial records and synthetic holdout claims were reviewed. Coverage across unfamiliar live documents remains unmeasured. |
| REQ-05 · Manipulation resistance | Independent corroboration, unsupported-input reuse, visible-text PDF checks, frozen scenarios and actual fixture ledger isolation | Verification is narrow. Broad contradictions, paraphrases and common-origin repetitions lack comprehensive coverage. PDF review covers the first three pages and English OCR. |
| REQ-06 · Paper risk | Fixture whole-share accounting, costs, portfolio and sector caps, cash, liquidity, expiry, remediation, stress, drawdown and corporate actions | The live workspace writer and observation worker are implemented. Genuine licensed order-to-fill acceptance remains open. Broader fixture instruments are synthetic and do not expand research coverage. |
| REQ-07 · Explanation | Thesis, objections, evidence, probability explanation, coverage, change report and paper consequences | Present for supported flows. Current judge-build accessibility score and first-time investor usability remain unverified. |
| REQ-08 · Guardrails | Paper-only accounts, educational disclosure, uncertainty labels, no brokerage execution path found | Current external judge experience awaits deployment verification. |
| REQ-09 · Challenge | Editable text, URL and PDF, controlled comparison, source removal, explicit hypothetical branch, progress and cancellation | URLs require supported independent verification. A general live ingestion path for unfamiliar actual shocks and its effect on a live forecast remains incomplete. |
| REQ-10 · Delivery | README, clean source packaging, Docker/Render configuration, runbook, disclosures, demo videos and screenshots | No verified public build, outside rerun, source/media freeze or receipts for either round. |

## Feature coverage by master section

| Sections | Implementation and limits | Primary evidence |
|---|---|---|
| 1–5 · Product, authority, resume, architecture, commands | PRAMAAN retains its existing name. Python and a plain browser UI are documented alternatives to Go and React. SQLite and PostgreSQL, migrations, fixture, live smoke, verify, evaluate and build commands exist. Bootstrap checks Python/SQLite. PDF and PostgreSQL installs are separate. Earlier checkpoint prose is historical. | Makefile, README.md, docs/DECISIONS.md |
| 6.1–6.3 · Records, scope and clocks | Runs retain workspace, mode, origin, cutoff, items, parent and snapshot identity. Comparisons use a frozen base plus declared delta. Fixture market time and record creation time are distinct. The database and challenge branches retain one selected instrument per run across the 14-company roster. | desk/storage.py, desk/workflow.py, migrations/, tests/test_challenges.py |
| 6.4–6.5 · Recovery and identity | Persisted stages, cancellation and unchanged decision reuse exist. Recovery finalizes validated research and fails runs interrupted before that checkpoint. Runs retain a separate fingerprint for material inputs and compare it on challenge branches. | desk/service.py, desk/workflow.py, desk/paper.py |
| 7.1–7.5 · Data | SEC/archive adapters, vetted source URLs, timestamp checks, annual period/unit/basis validation, bounded bulletin selection and lexical sentiment exist. Source rights and import contract are documented. Validated test inputs do not establish genuine feed rights, live liquidity or action completeness. | sources/provider.py, sources/, docs/SOURCES.md, docs/MARKET.md, docs/FINANCIAL_REVIEW.md |
| 8.1–8.7 · Evidence | Claims, inferences, premises, source locators and derived values are separated in supported flows. Bounded fetch/parsing, OCR comparison, lineage, removal, amendment handling, timeouts and quotas exist. Corpus and parser bounds limit semantic support checks, retraction discovery and duplicate-origin handling. | desk/filing_challenge.py, desk/pdf_reader.py, desk/workflow.py, sources/_extract.py, docs/CHALLENGES.md |
| 9.1–9.4 · Research | Dossier flags missing topics. Actual model calls and bounded structured selections support a seven-stage debate. The judge selects bounded return assumptions. Live valuation coverage and broad evidence-backed evaluation of new causal channels remain open. | research/engine.py, research/model.py, research/debate.py |
| 10.1–10.7 · Forecasts | Strict ties, matching reference sessions, finite scenarios, downside, calendar revisions, exact-session outcome imports, corrections, first-vintage scores, half-probability comparator and reliability counts are implemented. Judgmental weights are disclosed. No validated empirical model or observed live score. Complete live shock transmission remains unproven. | research/forecast.py, research/evaluation.py, desk/outcomes.py, tests/test_outcomes.py |
| 11.1–11.9 · Accounting | Fixture checks cover approval and execution, dated observations, costs, holdings, sector/position caps, stress, active policy version, turnover, drawdown/reset, partial exits, duplicate processing, splits and dividend entitlements. Separate live books, orders and fills are persisted. The worker and operator CLI can advance an eligible paper decision using a later completed bar. Genuine feed validation and broader live policy coverage remain open. | desk/paper.py, desk/live_paper.py, desk/paper_worker.py, tests/test_live_paper.py, docs/PAPER.md |
| 12.1–12.7 · Judge experience | Research, Portfolio and Challenge, saved runs, citation navigation, frozen diffs, labels, keyboard controls and session separation exist. The selector groups 14 companies by sector. Current Chromium and DOM accessibility checks ran locally. Color contrast needs manual review where the browser checker returns incomplete. Submission accessibility score remains unmeasured. English is available. Hindi and voice are optional. | ui/, docs/DEMO.md |
| 13.1–13.6 · Engineering | Worker deadlines, usage records, cancellation, DB persistence, health/readiness routes, recovery docs, Dockerfile and Render blueprint exist. Readiness probes the database. Live dependency readiness is explicitly unverified. Validated analysis can resume finalization after an interrupted worker. Hosted restart and public live acceptance remain open. | desk/service.py, desk/config.py, .env.example, docs/DEPLOY.md, render.yaml |
| 14.1–14.5 · Validation | Unit, integration, evaluation, browser and historical independent reviews exist. No complete live C01–C24 acceptance run, private continuing holdout, whole-product factual accuracy estimate, or deployed performance measurement. | tests/, sources/test_provider.py, scripts/evaluate*.py, docs/REVIEW.md, docs/HOLDOUT.md |
| 15–16 · Gates and review | Earlier versions have useful delivered pieces. External evidence and live implementation gaps prevent final sign-off. Historical reviews and this audit cover selected work. | Gate table below, docs/REVIEW.md |
| 17.1–17.6 · Delivery | Source, account instructions, demo script, actual MP4s and PNGs, disclosure and freeze procedure exist. Publication, account-specific eligibility and both receipts require owner evidence. Git timestamps alone cannot establish code provenance. | docs/media/, docs/DEMO.md, docs/SUBMISSION.md |
| 18–19 · Defaults and extensions | Judgmental forecast and conservative paper approach follow the brief. Go, React, learned forecasting, voice and optional infrastructure are design choices. The expanded roster validates the coverage objective with annual evidence. Source register and prior review of the specification exist. | PROJECT_MASTER.md, docs/DECISIONS.md, docs/SOURCES.md |

## Invariants and acceptance cases

| Invariants | Evidence and limits |
|---|---|
| INV-01–03 | Locators, calculations, capability boundaries and lineage have local and selected independent evidence. General semantic support and provenance across unfamiliar live inputs are incomplete. |
| INV-04–06 | Branch isolation, forecast history and fixture transaction retries have regression coverage. Local live-writer tests cover retry, branch isolation and a conflicting duplicate revision. |
| INV-07–08 | Fixture tests cover atomic policy and time checks, basket constraints and stale quotes. Controlled tests check both backends. Genuine execution verification remains open. |
| INV-09–10 | Coverage, mode, times and degraded/withheld outputs are visible in supported flows. Historical live runs demonstrate partial-data behavior. |
| INV-11–12 | Supported controlled adverse inputs change research. Worker, upload and model bounds exist. Unfamiliar live coverage and deployed multi-session reliability remain open. |

| Master cases | Acceptance evidence available |
|---|---|
| C01, C07 | Partial real filing/news/model run documented. A full live price-backed report and a verified actual-event forecast revision remain open. |
| C02–C06 | Controlled amendments, allegations, unchanged proposal reuse, hypothetical branches and frozen-clock comparisons covered by challenge/research/desk tests and historical holdout. Genuine unfamiliar live adverse filing acceptance remains narrower. |
| C08–C12 | Historical PDF/visible-text tests, financial-context checks, controlled withdrawal and bulletin-time tests exist. PDF suite skipped here. Broad common-origin hype and live retraction behavior are only partially evidenced. |
| C13–C18 | Fixture cases exercise policy/quote rechecks, concurrent orders, retries, partial reductions, persistent drawdown/reset and corporate actions. The live lifecycle passed controlled order, policy, action, restart and retry checks. A genuine session is required to close acceptance. |
| C19–C21 | Forecast/calendar tests, actual documented degraded runs, outage tests and judgmental fallback. No realized prospective accuracy estimate. |
| C22–C24 | Scoped access and capacity tests, previous HTTP/browser checks and closed-session fixture expiry. Hosted isolation/load and live closed-market order behavior remain unverified. |

## Gate status and next dependencies

| Gate | Status | Missing acceptance evidence |
|---|---|---|
| V0 | BLOCKED | Authorized actual market references and deployed dependency check when hosting is available |
| V1 | BLOCKED | One complete real price-backed research path and corresponding live operational coverage |
| V2 | IN_PROGRESS | Broader unfamiliar source admission, contradiction/retraction and actual live challenge evidence |
| V3 | IN_PROGRESS | Genuine licensed later observation, end-to-end fill and restart/retry on the deployed configuration |
| V4 | IN_PROGRESS | Comprehensive live acceptance cases and deployed reliability |
| V5 | BLOCKED | SOFTWARE_READY remains incomplete. DEPLOYMENT_READY lacks a tested public build. ASSETS_READY has a local recording and screenshots. Final public revision matching is pending. SUBMISSION_READY lacks the verified package. No platform receipt recorded. |

1. **Owner/provider** — establish authorized reference data, calendar and permitted execution observations. Verify freshness, action coverage and display rights.
2. **Engineering** — connect a provider-specific delivery service to the verified operator intake, then verify a genuine session. Evaluate unfamiliar live cases and consider faster quarterly source updates.
3. **Engineering and owner** — run the full PDF/browser and accessibility checks on the release candidate, validate it from the hosted URL, match media to the frozen revision and record each platform receipt.

## Verification evidence

- `make verify` passed 76 tests, including rendered PDF tests, and JavaScript syntax. `make evaluate` passed 62/62 authored cases. All 15 preregistered comparisons passed over a listening HTTP server. Its measured p50 and nearest-rank p95 were 123.8 and 216.2 ms.
- The 13 execution-contract cases passed on SQLite and PostgreSQL with disposable observations. Two regressions cover conflicting first-order delivery and grant revocation during a corporate-action transaction. The execution audit stores before/after stress, cash, holdings, marks and policy inputs. The bar's session close must match the published forecast calendar where that timestamp is recorded.
- Chromium exercised the fixture, frozen scenarios, unfamiliar unverified text, a corroborated filing amendment, a withdrawal, a clipped PDF and a 390 px viewport. Browser accessibility checks reported zero violations among evaluated rules on four states. Color contrast returned incomplete. The pinned DOM suite reported zero violations among evaluated rules on five states and independently asserted the main landmark and heading hierarchy entry points.
- Local live run `bae8a164cc7e87c63775dcdac88e2aeb` retrieved the reviewed financials and ran seven validated Gemini stages. The market forecast was withheld. A local container run retrieved the financials and ran Gemini as well. It returned degraded with a withheld forecast, as expected without the licensed bundle. The final container image (manifest `97d1780adbf9`) passed database readiness and an asynchronous fixture under local Render-tier resource limits. PostgreSQL preserved the run and portfolio across a container restart. The Render Blueprint passed the published schema. The latest local recording and screenshots are available with their source dates. [Demo](DEMO.md)

The public event schedule lists 18:00 IST on 9 December through 20:00 IST on 10 December. The separate handbook timing and platform requirements are recorded in the submission checklist. [Official schedule](https://promptwaves.devfolio.co/schedule) · [Submission checklist](SUBMISSION.md)
