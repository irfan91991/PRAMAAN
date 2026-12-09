# Current handoff

[Full master implementation audit](MASTER_AUDIT.md) maps REQ-01–10, INV-01–12, C01–24 and V0–V5 to code, tests and remaining gates.

**Start with the hackathon continuation in [MASTER_AUDIT.md](MASTER_AUDIT.md).** All 14 synthetic demos, the three website fixes, the multi-company market intake and a genuine Wipro challenge have been verified locally. The owner needs an authorized closing snapshot and calendar only for real price-backed forecasting, plus a later execution feed for a genuine Infosys fill. [Operator setup](MARKET.md)

## Historical checkpoint — 9 December 2026, 21:46 IST

The Infosys desk now runs a real Gemini debate. V0 is blocked on live financial inputs. HEAD is still 966c25c on main and the work is local. The working tree includes the implementation and owner-supplied master. Preserve it when switching machines.

The three review fixes are integrated. Branch forecasts retain the revision identity and expose branch-specific eligibility and scoreboard counts. Migration 003 closes outstanding fixture orders atomically, including on restart, and repairs previously stranded orders. Anonymous session admission serializes the final quota check with both inserts.

## Actions recorded at the historical checkpoint

1. Test the SEC adapter from the intended deployment runtime. If it still returns HTTP 403, investigate an independently retrievable issuer filing with reviewable usage terms, exact period, unit, locator and revision lineage.
2. Establish an equity, benchmark and trading-calendar source whose usage terms cover the actual application. The NSE policy and vendor exclusion in SOURCES.md are material blockers. Keep synthetic execution available for demonstrations while the live scope is unresolved.
3. Continue V2 with PDF visual agreement and unfamiliar evidence tests. The parser now corroborates complete page excerpts using independent records. The test suite covers a genuine text-bearing fixture PDF and an unsupported one. OCR and rendered-page validation remain open.

## Historical milestone snapshot

| Milestone | Status | Work in this checkout and remaining gate |
|---|---|---|
| V0 | BLOCKED | Local API, migrations, evidence contracts, fixture, packaged build and bounded source adapters work. Real structured model call verified. A permitted, usable market/reference and filing path is outstanding. |
| V1 | BLOCKED | Infosys end-to-end fixture, analysts, judge, comparison and isolated nonzero paper fill work. A complete real-data/model run remains outstanding. |
| V2 | IN_PROGRESS | Text, URL, PDF intake, provenance, fixture amendment/retraction-by-comparison and branch isolation. PDF visible-content tests, legitimate unfamiliar material uptake, deadline/resource and restart coverage remain. Source removal is sensitivity analysis; actual issuer retractions need separate handling. |
| V3 | IN_PROGRESS | Finite judgmental forecast, reference/maturity fields, resolution/scoring functions, single-instrument fixture account, stress checks, slippage/costs and idempotent fills. Open work includes lifecycle persistence for forecast corrections, live execution, corporate actions and the full risk suite. |
| V4 | NOT_STARTED | One company only. Authored development cases have results, wider coverage, independent holdout and deployed reliability are outstanding. |
| V5 | BLOCKED | Partial software and fixture assets. SOFTWARE_READY, DEPLOYMENT_READY, ASSETS_READY and SUBMISSION_READY all remain incomplete for the full brief. No deployed link, submission receipt or frozen build. |

## Code and evidence map

- REQ-01 and REQ-04 — sources/provider.py, sources/_extract.py, fixtures/, research/engine.py. Real bulletin and sentiment. The official SEC filing passage was verified independently, but runtime retrieval failed. The end-to-end demo uses synthetic filings, prices and benchmark. License details in SOURCES.md.
- REQ-02, REQ-03 and REQ-07 — research/debate.py, model.py, engine.py, forecast.py and evaluation.py; ui/ displays arguments, limitations, forecast and evidence. Gemini 3.1 Flash-Lite completed all seven stages over synthetic evidence and a partial live-news snapshot. Major stack choices in DECISIONS.md.
- REQ-05 and REQ-09 — desk/workflow.py and desk/pdf_reader.py. Unverified claims reuse the baseline decision. A synthetic issuer amendment sources a changed forecast. Frozen scenario branches retain the parent snapshot. No completed independent manipulation-resistance evaluation.
- REQ-06 and REQ-08 — desk/paper.py, migrations/, desk/storage.py; session-scoped cash, ledger and fixtures. Live execution disabled pending inputs. UI identifies research/education and paper scope.
- REQ-10 — docs/media/ contains screenshots and a short captioned fixture walkthrough. Packaging works. Public deployment, real-data demo capture, independent final review and both platform submissions remain.
- Normal API/UI entry points are desk/service.py, desk/__main__.py and ui/index.html. Runtime state lives in ignored .state/. Do not delete it to recover a run. For clean checks set DESK_DB to a fresh temporary path.
- Reproduction and evidence are in VALIDATION.md, evaluation.json, tests/, sources/test_provider.py and ui/verify_browser.py. No UI/API claim should treat synthetic or model-double output as live evidence.

## External owners and event timing

The owner controls the rotated model credential, provider rights/account decisions and any external publication or submission. Technical source alternatives and local fixes remain agent work. The prior session confirmed the official schedule starts 9 December at 18:00 IST and ends 10 December at 20:00 IST. The handbook gives additional round-specific deadlines. Recheck current timing before any submission. Treat publishing or submitting under the owner's account as a separate authorized action.


## Latest checkpoint · 9 December 2026, 22:25 IST

Resume from the **first two sections of [HANDOFF.md](HANDOFF.md)**. The current working tree is ahead of commit `29d44e4` in uncommitted changes. The latest run passed 55 Python tests, JavaScript syntax and 62/62 authored comparisons. Financial citations and calculator checks were independently verified, and the updated README, video and screenshots are in this checkout. The owner confirmed no licensed market feed. Live paper execution, broader coverage, final artifact retests, public deployment and submission are still open.
