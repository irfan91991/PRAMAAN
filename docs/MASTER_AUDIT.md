# Master implementation audit · 9 December 2026

**Verdict.** PRAMAAN delivers a usable one-company research desk and a working fixture portfolio. It does not yet deliver the complete live research-to-execution workflow or the final judged deployment. The first blocked dependency is an authorized source of matching INFY and NIFTY 50 closes and the exchange calendar. Even with that source, the live order writer and execution consumer still need implementation.

Scope was the working tree based on `4b55274`, including the uncommitted accessibility and reader fixes. Three separate read-only reviews covered data/research, forecasting/accounting and product/release. This was a source and evidence audit. Historical network, browser, database and model results are identified separately from today's local rerun.

## Requirement findings

| Requirement | What works | Remaining evidence or implementation |
|---|---|---|
| REQ-01 · Company inputs | Infosys annual financials with source and cell locators, GOV.UK bulletin intake, derived sentiment, market reference importer | No verified authorized real stock/benchmark pair. Business-driver and comparable valuation fields have coverage gaps. |
| REQ-02 · Analyst debate | Three independent analyst calls, three cross-examination calls and a separate judge. Seven actual Gemini stages previously recorded. | Arguments and return alternatives are constrained selections. No general analyst-directed investigation or full accepted/rejected argument record. |
| REQ-03 · Forecast | Judgmental weights, strict outperformance probability, event/revision identity, 20-session calendar, append-only corrections and first-vintage scoring | Live run withheld for missing references. No genuine forward score or demonstrated live shock revision. |
| REQ-04 · Citations | Source links, visible passages, filing accessions and metric locators, reproducible financial calculations. Previous review checked 10/10 statement figures and 5/5 calculations. | Selected financial records and synthetic holdout claims were reviewed. Coverage across unfamiliar live documents remains unmeasured. |
| REQ-05 · Manipulation resistance | Independent corroboration, unsupported-input reuse, visible-text PDF checks, frozen scenarios and actual fixture ledger isolation | Verification is narrow. Broad contradictions, paraphrases and common-origin repetitions lack comprehensive coverage. PDF review covers the first three pages and English OCR. |
| REQ-06 · Paper risk | Fixture whole-share accounting, costs, portfolio and sector caps, cash, liquidity, expiry, remediation, stress, drawdown and corporate actions | Live workspace has a deposit but no implemented live order-to-fill path. Broader fixture instruments are synthetic and do not expand research coverage. |
| REQ-07 · Explanation | Thesis, objections, evidence, probability explanation, coverage, change report and paper consequences | Present for supported flows. Current judge-build accessibility score and first-time investor usability remain unverified. |
| REQ-08 · Guardrails | Paper-only accounts, educational disclosure, uncertainty labels, no brokerage execution path found | Current external judge experience awaits deployment verification. |
| REQ-09 · Challenge | Editable text, URL and PDF, controlled comparison, source removal, explicit hypothetical branch, progress and cancellation | URLs require supported independent verification. A general live ingestion path for unfamiliar actual shocks and its effect on a live forecast remains incomplete. |
| REQ-10 · Delivery | README, clean source packaging, Docker/Render configuration, runbook, disclosures, demo videos and screenshots | No verified public build, outside rerun, source/media freeze or receipts for either round. |

## Feature coverage by master section

| Sections | Implementation and limits | Primary evidence |
|---|---|---|
| 1–5 · Product, authority, resume, architecture, commands | PRAMAAN retains its existing name. Python and a plain browser UI are documented alternatives to Go and React. SQLite and PostgreSQL, migrations, fixture, live smoke, verify, evaluate and build commands exist. Bootstrap checks Python/SQLite. PDF and PostgreSQL installs are separate. Earlier checkpoint prose is historical. | Makefile, README.md, docs/DECISIONS.md, docs/HANDOFF.md |
| 6.1–6.3 · Records, scope and clocks | Runs retain workspace, mode, origin, cutoff, items, parent and snapshot identity. Comparisons use a frozen base plus declared delta. Fixture market time and record creation time are distinct. Only one research instrument is supported. | desk/storage.py, desk/workflow.py, migrations/, tests/test_challenges.py |
| 6.4–6.5 · Recovery and identity | Persisted stages, terminal status, cancellation, duplicate fixture action protection and explicit unchanged-decision reuse exist. Restart marks interrupted jobs failed. General resume from a validated stage is missing. The full snapshot fingerprint includes retrieval metadata and item order. No separate canonical material-input fingerprint was found. | desk/service.py, desk/workflow.py, desk/paper.py |
| 7.1–7.5 · Data | SEC/archive adapters, vetted source URLs, timestamp checks, annual period/unit/basis validation, bounded bulletin selection and lexical sentiment exist. Source rights and import contract are documented. Validated test inputs do not establish genuine feed rights, live liquidity or action completeness. | sources/provider.py, sources/, docs/SOURCES.md, docs/MARKET.md, docs/FINANCIAL_REVIEW.md |
| 8.1–8.7 · Evidence | Claims, inferences, premises, source locators and derived values are separated in supported flows. Bounded fetch/parsing, OCR comparison, lineage, removal, amendment handling, timeouts and quotas exist. Corpus and parser bounds limit semantic support checks, retraction discovery and duplicate-origin handling. | desk/filing_challenge.py, desk/pdf_reader.py, desk/workflow.py, sources/_extract.py, docs/CHALLENGES.md |
| 9.1–9.4 · Research | Dossier flags missing topics. Actual model calls and bounded structured selections support a seven-stage debate. No comprehensive live valuation pipeline, open-ended source investigation or general evidence-backed treatment of novel causal channels was found. | research/engine.py, research/model.py, research/debate.py |
| 10.1–10.7 · Forecasts | Strict ties, matching reference sessions, finite scenarios, downside, calendar revisions, exact-session outcome imports, corrections, first-vintage scores, half-probability comparator and reliability counts are implemented. Judgmental weights are disclosed. No validated empirical model or observed live score. Complete live shock transmission remains unproven. | research/forecast.py, research/evaluation.py, desk/outcomes.py, tests/test_outcomes.py |
| 11.1–11.9 · Accounting | Fixture checks cover approval and execution, dated observations, costs, holdings, sector/position caps, stress, active policy version, turnover, drawdown/reset, partial exits, duplicate processing, splits and dividend entitlements. No production live writer or execution observation consumer. General live stress, corporate-action reconciliation and concurrency acceptance remain open. | desk/paper.py, desk/storage.py, tests/test_paper.py, docs/PAPER.md |
| 12.1–12.7 · Judge experience | Research, Portfolio and Challenge, saved runs, citation navigation, frozen diffs, labels, keyboard controls and session separation exist. Infosys is fixed. The recent focus, contrast and table changes have no new measured submission score. English is available. Hindi and voice are optional. | ui/, docs/DEMO.md |
| 13.1–13.6 · Engineering | Worker deadlines, usage records, cancellation, DB persistence, health/readiness routes, recovery docs, Dockerfile and Render blueprint exist. Readiness probes the database. Live dependency readiness is explicitly unverified. Durable continuation after worker interruption, external restart and public live acceptance remain open. | desk/service.py, desk/config.py, .env.example, docs/DEPLOY.md, render.yaml |
| 14.1–14.5 · Validation | Unit, integration, evaluation, browser and historical independent reviews exist. No complete live C01–C24 acceptance run, private continuing holdout, whole-product factual accuracy estimate, or deployed performance measurement. | tests/, sources/test_provider.py, scripts/evaluate*.py, docs/REVIEW.md, docs/HOLDOUT.md |
| 15–16 · Gates and review | Earlier versions have useful delivered pieces. External evidence and live implementation gaps prevent final sign-off. Historical reviews and this audit cover selected work. | Gate table below, docs/REVIEW.md |
| 17.1–17.6 · Delivery | Source, account instructions, demo script, actual MP4s and PNGs, disclosure and freeze procedure exist. Publication, account-specific eligibility and both receipts require owner evidence. Git timestamps alone cannot establish code provenance. | docs/media/, docs/DEMO.md, docs/SUBMISSION.md |
| 18–19 · Defaults and extensions | Judgmental forecast and conservative paper approach follow the brief. Go, React, learned forecasting, voice and optional infrastructure are design choices. Broader validated coverage remains a V4 objective. Source register and prior review of the specification exist. | PROJECT_MASTER.md, docs/DECISIONS.md, docs/SOURCES.md |

## Invariants and acceptance cases

| Invariants | Evidence and limits |
|---|---|
| INV-01–03 | Locators, calculations, capability boundaries and lineage have local and selected independent evidence. General semantic support and provenance across unfamiliar live inputs are incomplete. |
| INV-04–06 | Branch isolation, forecast history and fixture transaction retries have regression coverage. Live fill retry cannot be exercised until its writer exists. |
| INV-07–08 | Fixture tests cover atomic policy and time checks, basket constraints and stale quotes. No live execution validation. |
| INV-09–10 | Coverage, mode, times and degraded/withheld outputs are visible in supported flows. Historical live runs demonstrate partial-data behavior. |
| INV-11–12 | Supported controlled adverse inputs change research. Worker, upload and model bounds exist. Unfamiliar live coverage and deployed multi-session reliability remain open. |

| Master cases | Acceptance evidence available |
|---|---|
| C01, C07 | Partial real filing/news/model run documented. A full live price-backed report and a verified actual-event forecast revision remain open. |
| C02–C06 | Controlled amendments, allegations, unchanged proposal reuse, hypothetical branches and frozen-clock comparisons covered by challenge/research/desk tests and historical holdout. Genuine unfamiliar live adverse filing acceptance remains narrower. |
| C08–C12 | Historical PDF/visible-text tests, financial-context checks, controlled withdrawal and bulletin-time tests exist. PDF suite skipped here. Broad common-origin hype and live retraction behavior are only partially evidenced. |
| C13–C18 | Fixture cases exercise policy/quote rechecks, concurrent orders, retries, partial reductions, persistent drawdown/reset and corporate actions. No equivalent genuine live order lifecycle. |
| C19–C21 | Forecast/calendar tests, actual documented degraded runs, outage tests and judgmental fallback. No realized prospective accuracy estimate. |
| C22–C24 | Scoped access and capacity tests, previous HTTP/browser checks and closed-session fixture expiry. Hosted isolation/load and live closed-market order behavior remain unverified. |

## Gate status and next dependencies

| Gate | Status | Missing acceptance evidence |
|---|---|---|
| V0 | BLOCKED | Authorized actual market references and deployed dependency check when hosting is available |
| V1 | BLOCKED | One complete real price-backed research path and corresponding live operational coverage |
| V2 | IN_PROGRESS | Broader unfamiliar source admission, contradiction/retraction and actual live challenge evidence |
| V3 | IN_PROGRESS | Live orders, authorized later observation, active-policy recheck, durable fill and restart/retry |
| V4 | IN_PROGRESS | Wider validated universe, comprehensive acceptance cases and deployed reliability |
| V5 | BLOCKED | SOFTWARE_READY remains incomplete. DEPLOYMENT_READY lacks a tested public build. ASSETS_READY has existing media but lacks final revision matching. SUBMISSION_READY lacks the verified package. No platform receipt recorded. |

1. **Owner/provider** — establish authorized reference data, calendar and permitted execution observations. Verify freshness, action coverage and display rights.
2. **Engineering** — implement and test the separate live paper order lifecycle with controlled inputs. Exercise restart, duplicate delivery, policy changes and stale observations before processing a genuine licensed session.
3. **Engineering and owner** — run the full PDF/browser and accessibility checks on the release candidate, validate it from the hosted URL, match media to the frozen revision and record each platform receipt.

## Verification evidence

At approximately 23:40 IST, 9 December 2026, `make verify` ran 55 Python tests. **50 passed, five skipped** for optional PDF dependencies. JavaScript syntax passed. `make build` succeeded. A fresh extraction passed `make bootstrap`, `make fixture` and `make evaluate` with **62/62 authored development cases**. The current runtime reported Python 3.14.5 and SQLite 3.53.4. These cases measure controlled behavior. They cannot establish predictive skill or a submission accessibility score.

Earlier evidence includes 15/15 preregistered synthetic comparisons, real filing and bulletin retrieval, seven real model stages, browser checks and selected PostgreSQL/container restart checks. These came from prior runs. No new hosted run, PDF OCR result, platform score or platform receipt was obtained in this audit. The previous local HTTP retest was blocked by the environment's listening-socket restriction.

The public schedule lists 18:00 IST on 9 December through 20:00 IST on 10 December. The separate handbook submission times and owner-specific actions are recorded in the submission handoff. [Official schedule](https://promptwaves.devfolio.co/schedule) · [Submission handoff](SUBMISSION.md)
